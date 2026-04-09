"""
channel_wise_api.py
───────────────────
FastAPI endpoints for the Channel-Wise Analytics tab.

Design principle
────────────────
Each widget (or group of widgets) that has its OWN independent filter control
(e.g. a "DIM 1 / DIM 2" dropdown, a user selector, a per-chart toggle) gets its
own endpoint.  The page-level date range is a shared query parameter on every
endpoint, so a time-range change refreshes all charts; but changing a per-widget
filter only calls that widget's endpoint.

Endpoint map (matches dashboard left → right, top → bottom)
───────────────────────────────────────────────────────────
GET /api/channel_wise/overview            → scalar KPI cards (always refreshed with date)
GET /api/channel_wise/trends              → Product Usage Trends line chart  (interval param)
GET /api/channel_wise/user_activity       → User Activity horizontal bar     (filter: user)
GET /api/channel_wise/multi_dim           → Multi-Dimensional Analysis chart  (dim1, dim2, metric)
GET /api/channel_wise/hourly_distribution → Hourly Activity Distribution
GET /api/channel_wise/clip_duration       → Clip Duration bucket chart        (filter: channel)
GET /api/channel_wise/language_dist       → Language Distribution donut
GET /api/channel_wise/input_type_dist     → Input Type Distribution donut
"""

import os
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import RedirectResponse
from datetime import datetime, timedelta
from typing import Literal, Optional
import uvicorn

from analytics import analytics_query
from kpis import (
    # Overview scalars
    total_uploaded_count,
    total_created_count,
    total_published_count,
    total_created_duration,
    activity_rate_bycount,
    quality_ratio_bycount,
    active_channels,
    get_active_users,

    # Breakdowns
    language_share_count,
    language_share_duration,
    input_type_share_count,

    # Hourly / clip
    get_hourly_distribution,
    get_clip_count_by_duration,
)

app = FastAPI(title="Channel-Wise Tab API", version="1.0.0")

# ─────────────────────────────────────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────────────────────────────────────

def _parse_dates(start_date: Optional[str], end_date: Optional[str]):
    """Parse optional date strings; default to last 30 days."""
    try:
        end_dt = (
            datetime.strptime(end_date + " 23:59:59", "%Y-%m-%d %H:%M:%S")
            if end_date
            else datetime.now()
        )
        start_dt = (
            datetime.strptime(start_date, "%Y-%m-%d")
            if start_date
            else (end_dt - timedelta(days=30)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
        )
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Use YYYY-MM-DD.",
        )
    return start_dt, end_dt


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _created_filters(start_dt, end_dt, extra=None):
    f = [("created_timestamp", "BETWEEN", [start_dt, end_dt])]
    if extra:
        f.extend(extra)
    return f


def _published_filters(start_dt, end_dt, extra=None):
    f = [
        ("published_timestamp", "BETWEEN", [start_dt, end_dt]),
        ("published", "=", "Yes"),
    ]
    if extra:
        f.extend(extra)
    return f


# ─────────────────────────────────────────────────────────────────────────────
# Docs redirect
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def docs_redirect():
    return RedirectResponse(url="/docs")


# ═════════════════════════════════════════════════════════════════════════════
# 1. OVERVIEW  –  scalar KPI cards (top row)
#    Refreshes whenever the date range or channel filter changes.
#    channel="All Channels" (default) means no channel filter.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel_wise/overview",
    summary="Scalar KPI cards – top row of the Channel-Wise tab",
    tags=["Overview"],
)
def get_overview(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="YYYY-MM-DD (defaults to today)"),
    channel:    Optional[str] = Query(None, description="Filter to a specific channel slug; omit for all channels"),
):
    """
    Returns the five KPI cards visible at the top of the Channel-Wise tab:
      • Total Uploaded  (count + total duration)
      • Total Created   (count + total duration)
      • Total Published (count + total duration)
      • Activity Score  = created_count / uploaded_count
      • Quality Score   = published_count / created_count

    Pass `channel` to scope all cards to a single channel without reloading the
    rest of the page.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    # Build optional channel extra-filter once
    ch_filter = [("channel", "=", channel)] if channel else None

    # ── counts ────────────────────────────────────────────────────────────────
    if ch_filter:
        # When scoped to a specific channel we cannot use the top-level KPI
        # helpers directly (they don't accept an extra_filter), so we inline
        # the analytics_query calls here with the channel filter appended.
        upl_res = analytics_query(
            aggregations=[("COUNT", "video_id"), ("SUM", "uploaded_duration")],
            filters=_created_filters(s, e, [("uploaded", "=", True)] + ch_filter),
        )
        cre_res = analytics_query(
            aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
            filters=_created_filters(s, e, ch_filter),
        )
        pub_res = analytics_query(
            aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
            filters=_published_filters(s, e, ch_filter),
        )
        uploads          = int(upl_res[0][0] or 0)
        uploaded_dur     = float(upl_res[0][1] or 0)
        created          = int(cre_res[0][0] or 0)
        created_dur      = float(cre_res[0][1] or 0)
        published        = int(pub_res[0][0] or 0)
    else:
        uploads      = int(total_uploaded_count(s, e))
        uploaded_dur = float(analytics_query(
            aggregations=[("SUM", "uploaded_duration")],
            filters=_created_filters(s, e, [("uploaded", "=", True)]),
        )[0][0] or 0)
        created      = int(total_created_count(s, e))
        created_dur  = float(total_created_duration(s, e))
        published    = int(total_published_count(s, e))

    activity_score = round(created / uploads, 2)   if uploads    else 0
    quality_score  = round(published / created, 2) if created    else 0

    return {
        "channel_filter": channel or "All Channels",
        "date_range": {"start": s, "end": e},
        "kpis": {
            "total_uploaded": {
                "count":           uploads,
                "total_duration_s": uploaded_dur,
            },
            "total_created": {
                "count":            created,
                "total_duration_s": created_dur,
            },
            "total_published": {
                "count": published,
            },
            "activity_score": {
                "value":       activity_score,
                "formula":     "created_count / uploaded_count",
            },
            "quality_score": {
                "value":       quality_score,
                "formula":     "published_count / created_count",
            },
        },
    }


# ═════════════════════════════════════════════════════════════════════════════
# 2. PRODUCT USAGE TRENDS  –  Upload → Publish pipeline line chart
#    Independent param: interval  (day | week | month | quarter)
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel_wise/trends",
    summary="Product Usage Trends – Upload → Publish pipeline line chart",
    tags=["Trends"],
)
def get_trends(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    interval:   Literal["day", "week", "month", "quarter"] = Query(
        "week", description="Granularity of the trend series"
    ),
    channel:    Optional[str] = Query(None, description="Scope to one channel"),
):
    """
    Returns a time-series with one row per period containing:
      • uploads    – distinct uploaded source files
      • created    – total videos created (clips processed)
      • published  – clips published in that period
      • total_duration_s – sum of clip durations

    `interval` can be changed independently; only this endpoint is called.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)

    # quarter is not a valid DATE_TRUNC unit; collapse to month
    trunc_unit = "month" if interval == "quarter" else interval

    ch_filter = [("channel", "=", channel)] if channel else []

    rows = analytics_query(
        aggregations=[
            {"func": "count", "col": "source", "distinct": True},   # uploads proxy
            ("count", "video_id"),                                   # created
            {"func": "count", "col": "source",
             "filter": ("published", "=", "Yes")},                  # published
            ("sum", "duration"),                                     # duration
        ],
        gp_by_time=(trunc_unit, "created_timestamp", "trunc"),
        filters=[("created_timestamp", "BETWEEN", [start_dt, end_dt])] + ch_filter,
    )

    series = []
    for r in rows:
        period_col = r[4]   # DATE_TRUNC alias is the 5th column
        if period_col is None:
            continue
        period_str = (
            period_col.strftime("%Y-%m-%d")
            if isinstance(period_col, datetime) else str(period_col)
        )
        series.append({
            "period":           period_str,
            "uploads":          int(r[0] or 0),
            "created":          int(r[1] or 0),
            "published":        int(r[2] or 0),
            "total_duration_s": float(r[3] or 0),
        })

    return {
        "interval":        interval,
        "truncation_used": trunc_unit,
        "channel_filter":  channel or "All Channels",
        "series":          series,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 3. USER ACTIVITY  –  "Created vs Published per user" horizontal bar chart
#    Independent param: user  (dropdown / search box on the widget)
#    Also supports `metric` so the caller can toggle between count / duration
#    without re-fetching the full page.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel_wise/user_activity",
    summary="User Activity – Created vs Published per user bar chart",
    tags=["User Activity"],
)
def get_user_activity(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    channel:    Optional[str] = Query(None, description="Scope to one channel"),
    user:       Optional[str] = Query(
        None,
        description="Filter to a specific user. Omit for all users (top 20 by activity).",
    ),
    top_n:      int           = Query(20, ge=1, le=100, description="Max users to return"),
):
    """
    Returns per-user created and published counts (and durations).
    Used for the 'User Activity' right-side panel.

    • Changing the user search/dropdown calls only this endpoint.
    • The main date range is shared with all other endpoints.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    ch_filter   = [("channel", "=", channel)] if channel else []
    user_filter = [("uploaded_by", "=", user)] if user else []

    # Created counts per user
    cre_rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(s, e, ch_filter + user_filter),
        sort="count_video_id",
        order="DESC",
        limit=top_n if not user else None,
    )

    # Published counts per user
    pub_rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(s, e, ch_filter + user_filter),
        sort="count_video_id",
        order="DESC",
        limit=top_n if not user else None,
    )

    pub_map = {r[0]: {"count": int(r[1] or 0), "duration": float(r[2] or 0)}
               for r in pub_rows}

    users = [
        {
            "user":              r[0] or "Unknown",
            "created_count":     int(r[1] or 0),
            "created_duration_s":float(r[2] or 0),
            "published_count":   pub_map.get(r[0], {}).get("count", 0),
            "published_duration_s": pub_map.get(r[0], {}).get("duration", 0.0),
        }
        for r in cre_rows if r[0]
    ]

    return {
        "channel_filter": channel or "All Channels",
        "user_filter":    user or "All Users",
        "total_users":    len(users),
        "users":          users,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 4. MULTI-DIMENSIONAL ANALYSIS  –  "Cross-tabulate Published Count"
#    Independent params: dim1, dim2, metric
#    Changing dim dropdowns calls ONLY this endpoint.
# ═════════════════════════════════════════════════════════════════════════════

_ALLOWED_DIMS: set[str] = {
    "channel", "lang", "type", "source", "published_platform", "uploaded_by", "team_name"
}
_ALLOWED_METRICS: set[str] = {"published_count", "created_count", "uploaded_count"}


@app.get(
    "/api/channel_wise/multi_dim",
    summary="Multi-Dimensional Analysis – cross-tabulate any two dimensions",
    tags=["Multi-Dimensional"],
)
def get_multi_dim(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    dim1:       str           = Query("channel",  description=f"First dimension. Allowed: {_ALLOWED_DIMS}"),
    dim2:       str           = Query("lang",     description=f"Second dimension. Allowed: {_ALLOWED_DIMS}"),
    metric:     str           = Query("published_count", description=f"Metric. Allowed: {_ALLOWED_METRICS}"),
):
    """
    Cross-tabulates two chosen dimensions by one metric.

    Returns a flat list of rows `{dim1_value, dim2_value, value}` which the
    frontend can pivot into a grouped / stacked bar chart.

    Changing either DIM dropdown or the metric selector calls ONLY this
    endpoint – the rest of the dashboard is untouched.
    """
    if dim1 not in _ALLOWED_DIMS:
        raise HTTPException(status_code=400, detail=f"dim1 must be one of {_ALLOWED_DIMS}")
    if dim2 not in _ALLOWED_DIMS:
        raise HTTPException(status_code=400, detail=f"dim2 must be one of {_ALLOWED_DIMS}")
    if metric not in _ALLOWED_METRICS:
        raise HTTPException(status_code=400, detail=f"metric must be one of {_ALLOWED_METRICS}")
    if dim1 == dim2:
        raise HTTPException(status_code=400, detail="dim1 and dim2 must be different columns")

    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if metric == "published_count":
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_published_filters(s, e),
            sort="count_video_id",
            order="DESC",
        )
    elif metric == "created_count":
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e),
            sort="count_video_id",
            order="DESC",
        )
    else:  # uploaded_count
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("uploaded", "=", True)]),
            sort="count_video_id",
            order="DESC",
        )

    data = [
        {
            dim1:    r[0] or "Unknown",
            dim2:    r[1] or "Unknown",
            "value": int(r[2] or 0),
        }
        for r in rows
    ]

    return {
        "dim1":   dim1,
        "dim2":   dim2,
        "metric": metric,
        "rows":   data,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 5. HOURLY ACTIVITY DISTRIBUTION
#    No independent filter – refreshes only with date / channel change.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel_wise/hourly_distribution",
    summary="Hourly Activity Distribution – 24-hour bar chart",
    tags=["Distributions"],
)
def get_hourly(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    channel:    Optional[str] = Query(None),
):
    """
    Returns clip count and total duration grouped by hour-of-day (0–23).
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if channel:
        # get_hourly_distribution doesn't accept channel; inline the query
        rows = analytics_query(
            aggregations=[("count", "video_id"), ("sum", "duration")],
            gp_by_time=("hour", "created_timestamp"),
            filters=_created_filters(s, e, [("channel", "=", channel)]),
        )
        hourly = [
            {"hour": int(r[2] or 0), "count": int(r[0] or 0), "total_duration_s": float(r[1] or 0)}
            for r in rows if r[1] is not None
        ]
    else:
        raw = get_hourly_distribution(s, e)
        hourly = [
            {"hour": h["hour"], "count": h["count"], "total_duration_s": h["total_duration"]}
            for h in raw
        ]

    return {
        "channel_filter": channel or "All Channels",
        "hourly":         hourly,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 6. CLIP DURATION  –  bucket histogram
#    Independent param: channel  (the per-chart channel dropdown)
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel_wise/clip_duration",
    summary="Clip Duration – clip count by duration bucket",
    tags=["Distributions"],
)
def get_clip_duration(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    channel:    Optional[str] = Query(
        None,
        description="Scope to one channel. This dropdown is independent of the page-level filter.",
    ),
):
    """
    Returns clip counts bucketed by duration.

    The `channel` param here maps to the per-chart channel selector visible on
    the Clip Duration widget.  Changing it calls ONLY this endpoint.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    buckets = get_clip_count_by_duration(s, e, channel=channel)

    return {
        "channel_filter": channel or "All Channels",
        "buckets":        buckets,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 7. LANGUAGE DISTRIBUTION  –  donut chart
#    No independent filter; refreshes with date / channel.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel_wise/language_dist",
    summary="Language Distribution – donut chart",
    tags=["Distributions"],
)
def get_language_dist(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    channel:    Optional[str] = Query(None),
):
    """
    Returns language share by clip count and total duration.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if channel:
        count_rows = analytics_query(
            dimensions=["lang"],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("channel", "=", channel)]),
            sort="count_video_id",
            order="DESC",
        )
        dur_rows = analytics_query(
            dimensions=["lang"],
            aggregations=[("SUM", "duration")],
            filters=_created_filters(s, e, [("channel", "=", channel)]),
            sort="sum_duration",
            order="DESC",
        )
    else:
        count_rows = language_share_count(s, e)
        dur_rows   = language_share_duration(s, e)

    dur_map = {r[0]: float(r[1] or 0) for r in dur_rows}
    total_count = sum(int(r[1] or 0) for r in count_rows) or 1

    languages = [
        {
            "language":         r[0] or "Unknown",
            "count":            int(r[1] or 0),
            "percentage":       round(int(r[1] or 0) / total_count * 100, 1),
            "total_duration_s": dur_map.get(r[0], 0.0),
        }
        for r in count_rows
    ]

    return {
        "channel_filter": channel or "All Channels",
        "languages":      languages,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 8. INPUT TYPE DISTRIBUTION  –  donut chart
#    No independent filter; refreshes with date / channel.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel_wise/input_type_dist",
    summary="Input Type Distribution – donut chart",
    tags=["Distributions"],
)
def get_input_type_dist(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    channel:    Optional[str] = Query(None),
):
    """
    Returns source (input type) share by clip count.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if channel:
        rows = analytics_query(
            dimensions=["source"],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("channel", "=", channel)]),
            sort="count_video_id",
            order="DESC",
        )
    else:
        rows = input_type_share_count(s, e)

    total_count = sum(int(r[1] or 0) for r in rows) or 1

    input_types = [
        {
            "type":       r[0] or "Unknown",
            "count":      int(r[1] or 0),
            "percentage": round(int(r[1] or 0) / total_count * 100, 1),
        }
        for r in rows
    ]

    return {
        "channel_filter": channel or "All Channels",
        "input_types":    input_types,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("channel_wise_api:app", host="0.0.0.0", port=8001, reload=True)
