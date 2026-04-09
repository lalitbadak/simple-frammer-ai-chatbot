"""
user_wise_api.py
────────────────
FastAPI endpoints for the User-Wise Analytics tab.

Design principle
────────────────
Each widget (or group of widgets) that has its OWN independent filter control
(e.g. a "DIM 1 / DIM 2" dropdown, a channel selector, a per-chart toggle) gets
its own endpoint.  The page-level date range is a shared query parameter on
every endpoint, so a time-range change refreshes all charts; but changing a
per-widget filter only calls that widget's endpoint.

Endpoint map (matches dashboard left → right, top → bottom)
───────────────────────────────────────────────────────────
GET /api/user_wise/overview             → scalar KPI cards (always refreshed with date)
GET /api/user_wise/trends               → Product Usage Trends line chart  (interval param)
GET /api/user_wise/channel_activity     → Channel Activity horizontal bar  (filter: channel)
GET /api/user_wise/multi_dim            → Multi-Dimensional Analysis chart (dim1, dim2, metric)
GET /api/user_wise/hourly_distribution  → Hourly Activity Distribution
GET /api/user_wise/clip_duration        → Clip Duration bucket chart       (filter: user)
GET /api/user_wise/language_dist        → Language Distribution donut
GET /api/user_wise/input_type_dist      → Input Type Distribution donut
"""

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

app = FastAPI(title="User-Wise Tab API", version="1.0.0")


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
#    Refreshes whenever the date range or user filter changes.
#    user="All Users" (default) means no user filter.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user_wise/overview",
    summary="Scalar KPI cards – top row of the User-Wise tab",
    tags=["Overview"],
)
def get_overview(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="YYYY-MM-DD (defaults to today)"),
    user:       Optional[str] = Query(None, description="Filter to a specific user (uploaded_by); omit for all users"),
):
    """
    Returns the five KPI cards visible at the top of the User-Wise tab:
      • Total Uploaded  (count + total duration)
      • Total Created   (count + total duration)
      • Total Published (count)
      • Activity Score  = created_count / uploaded_count
      • Quality Score   = published_count / created_count

    Pass `user` to scope all cards to a single user without reloading the
    rest of the page.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    # Build optional user extra-filter once
    usr_filter = [("uploaded_by", "=", user)] if user else None

    if usr_filter:
        # When scoped to a specific user we cannot use the top-level KPI
        # helpers directly (they don't accept an extra_filter), so we inline
        # the analytics_query calls here with the user filter appended.
        upl_res = analytics_query(
            aggregations=[("COUNT", "video_id"), ("SUM", "uploaded_duration")],
            filters=_created_filters(s, e, [("uploaded", "=", True)] + usr_filter),
        )
        cre_res = analytics_query(
            aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
            filters=_created_filters(s, e, usr_filter),
        )
        pub_res = analytics_query(
            aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
            filters=_published_filters(s, e, usr_filter),
        )
        uploads      = int(upl_res[0][0] or 0)
        uploaded_dur = float(upl_res[0][1] or 0)
        created      = int(cre_res[0][0] or 0)
        created_dur  = float(cre_res[0][1] or 0)
        published    = int(pub_res[0][0] or 0)
    else:
        uploads      = int(total_uploaded_count(s, e))
        uploaded_dur = float(analytics_query(
            aggregations=[("SUM", "uploaded_duration")],
            filters=_created_filters(s, e, [("uploaded", "=", True)]),
        )[0][0] or 0)
        created      = int(total_created_count(s, e))
        created_dur  = float(total_created_duration(s, e))
        published    = int(total_published_count(s, e))

    activity_score = round(created / uploads, 2)   if uploads  else 0
    quality_score  = round(published / created, 2) if created  else 0

    return {
        "user_filter":  user or "All Users",
        "date_range":   {"start": s, "end": e},
        "kpis": {
            "total_uploaded": {
                "count":            uploads,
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
                "value":   activity_score,
                "formula": "created_count / uploaded_count",
            },
            "quality_score": {
                "value":   quality_score,
                "formula": "published_count / created_count",
            },
        },
    }


# ═════════════════════════════════════════════════════════════════════════════
# 2. PRODUCT USAGE TRENDS  –  Upload → Publish pipeline line chart
#    Independent param: interval  (day | week | month | quarter)
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user_wise/trends",
    summary="Product Usage Trends – Upload → Publish pipeline line chart",
    tags=["Trends"],
)
def get_trends(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    interval:   Literal["day", "week", "month", "quarter"] = Query(
        "week", description="Granularity of the trend series"
    ),
    user:       Optional[str] = Query(None, description="Scope to one user"),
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

    usr_filter = [("uploaded_by", "=", user)] if user else []

    rows = analytics_query(
        aggregations=[
            {"func": "count", "col": "source", "distinct": True},  # uploads proxy
            ("count", "video_id"),                                  # created
            {"func": "count", "col": "source",
             "filter": ("published", "=", "Yes")},                 # published
            ("sum", "duration"),                                    # duration
        ],
        gp_by_time=(trunc_unit, "created_timestamp", "trunc"),
        filters=[("created_timestamp", "BETWEEN", [start_dt, end_dt])] + usr_filter,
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
        "user_filter":     user or "All Users",
        "series":          series,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 3. CHANNEL ACTIVITY  –  "Created vs Published per channel" horizontal bar
#    Independent param: channel  (dropdown / search box on the widget)
#    This is the mirror of channel_wise's user_activity endpoint —
#    the breakdown dimension is now channel instead of user.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user_wise/channel_activity",
    summary="Channel Activity – Created vs Published per channel bar chart",
    tags=["Channel Activity"],
)
def get_channel_activity(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    user:       Optional[str] = Query(None, description="Scope to one user"),
    channel:    Optional[str] = Query(
        None,
        description="Filter to a specific channel. Omit for all channels (top 20 by activity).",
    ),
    top_n:      int           = Query(20, ge=1, le=100, description="Max channels to return"),
):
    """
    Returns per-channel created and published counts (and durations).
    Used for the 'Channel Activity' right-side panel on the User-Wise tab.

    • Changing the channel search/dropdown calls only this endpoint.
    • The main date range and user scope are shared with all other endpoints.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    usr_filter = [("uploaded_by", "=", user)]       if user    else []
    ch_filter  = [("channel",     "=", channel)]    if channel else []

    # Created counts per channel
    cre_rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(s, e, usr_filter + ch_filter),
        sort="count_video_id",
        order="DESC",
        limit=top_n if not channel else None,
    )

    # Published counts per channel
    pub_rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(s, e, usr_filter + ch_filter),
        sort="count_video_id",
        order="DESC",
        limit=top_n if not channel else None,
    )

    pub_map = {r[0]: {"count": int(r[1] or 0), "duration": float(r[2] or 0)}
               for r in pub_rows}

    channels = [
        {
            "channel":               r[0] or "Unknown",
            "created_count":         int(r[1] or 0),
            "created_duration_s":    float(r[2] or 0),
            "published_count":       pub_map.get(r[0], {}).get("count", 0),
            "published_duration_s":  pub_map.get(r[0], {}).get("duration", 0.0),
        }
        for r in cre_rows if r[0]
    ]

    return {
        "user_filter":     user    or "All Users",
        "channel_filter":  channel or "All Channels",
        "total_channels":  len(channels),
        "channels":        channels,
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
    "/api/user_wise/multi_dim",
    summary="Multi-Dimensional Analysis – cross-tabulate any two dimensions",
    tags=["Multi-Dimensional"],
)
def get_multi_dim(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    dim1:       str           = Query("uploaded_by", description=f"First dimension. Allowed: {_ALLOWED_DIMS}"),
    dim2:       str           = Query("lang",        description=f"Second dimension. Allowed: {_ALLOWED_DIMS}"),
    metric:     str           = Query("published_count", description=f"Metric. Allowed: {_ALLOWED_METRICS}"),
    user:       Optional[str] = Query(None, description="Scope to one user"),
):
    """
    Cross-tabulates two chosen dimensions by one metric.

    Returns a flat list of rows `{dim1_value, dim2_value, value}` which the
    frontend can pivot into a grouped / stacked bar chart.

    Changing either DIM dropdown or the metric selector calls ONLY this
    endpoint — the rest of the dashboard is untouched.

    Default dim1 is 'uploaded_by' (user) to match the User-Wise context.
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

    usr_filter = [("uploaded_by", "=", user)] if user else []

    if metric == "published_count":
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_published_filters(s, e, usr_filter),
            sort="count_video_id",
            order="DESC",
        )
    elif metric == "created_count":
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, usr_filter),
            sort="count_video_id",
            order="DESC",
        )
    else:  # uploaded_count
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("uploaded", "=", True)] + usr_filter),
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
        "dim1":        dim1,
        "dim2":        dim2,
        "metric":      metric,
        "user_filter": user or "All Users",
        "rows":        data,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 5. HOURLY ACTIVITY DISTRIBUTION
#    No independent filter – refreshes only with date / user change.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user_wise/hourly_distribution",
    summary="Hourly Activity Distribution – 24-hour bar chart",
    tags=["Distributions"],
)
def get_hourly(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    user:       Optional[str] = Query(None),
):
    """
    Returns clip count and total duration grouped by hour-of-day (0–23).
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if user:
        # get_hourly_distribution doesn't accept user; inline the query
        rows = analytics_query(
            aggregations=[("count", "video_id"), ("sum", "duration")],
            gp_by_time=("hour", "created_timestamp"),
            filters=_created_filters(s, e, [("uploaded_by", "=", user)]),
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
        "user_filter": user or "All Users",
        "hourly":      hourly,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 6. CLIP DURATION  –  bucket histogram
#    Independent param: user  (the per-chart user dropdown)
#    Mirror of channel_wise's clip_duration — the per-chart selector is now
#    a user picker instead of a channel picker.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user_wise/clip_duration",
    summary="Clip Duration – clip count by duration bucket",
    tags=["Distributions"],
)
def get_clip_duration(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    user:       Optional[str] = Query(
        None,
        description="Scope to one user. This dropdown is independent of the page-level filter.",
    ),
):
    """
    Returns clip counts bucketed by duration.

    The `user` param here maps to the per-chart user selector visible on the
    Clip Duration widget.  Changing it calls ONLY this endpoint.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if user:
        # get_clip_count_by_duration only accepts channel; inline with user filter
        _DURATION_BUCKETS = [
            ("0-30s",   0,    30),
            ("30-60s",  30,   60),
            ("1-2min",  60,   120),
            ("2-5min",  120,  300),
            ("5min+",   300,  None),
        ]
        base_filters = _created_filters(s, e, [("uploaded_by", "=", user)])
        buckets = []
        for label, lo, hi in _DURATION_BUCKETS:
            bucket_filters = list(base_filters)
            if hi is None:
                bucket_filters.append(("duration", ">=", lo))
            else:
                bucket_filters.append(("duration", "BETWEEN", [lo, hi - 1]))
            rows = analytics_query(
                aggregations=[("COUNT", "video_id")],
                filters=bucket_filters,
            )
            buckets.append({
                "bucket":     label,
                "min_sec":    lo,
                "max_sec":    hi,
                "clip_count": int((rows[0][0] if rows else 0) or 0),
            })
    else:
        buckets = get_clip_count_by_duration(s, e, channel=None)

    return {
        "user_filter": user or "All Users",
        "buckets":     buckets,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 7. LANGUAGE DISTRIBUTION  –  donut chart
#    No independent filter; refreshes with date / user.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user_wise/language_dist",
    summary="Language Distribution – donut chart",
    tags=["Distributions"],
)
def get_language_dist(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    user:       Optional[str] = Query(None),
):
    """
    Returns language share by clip count and total duration.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if user:
        count_rows = analytics_query(
            dimensions=["lang"],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("uploaded_by", "=", user)]),
            sort="count_video_id",
            order="DESC",
        )
        dur_rows = analytics_query(
            dimensions=["lang"],
            aggregations=[("SUM", "duration")],
            filters=_created_filters(s, e, [("uploaded_by", "=", user)]),
            sort="sum_duration",
            order="DESC",
        )
    else:
        count_rows = language_share_count(s, e)
        dur_rows   = language_share_duration(s, e)

    dur_map     = {r[0]: float(r[1] or 0) for r in dur_rows}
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
        "user_filter": user or "All Users",
        "languages":   languages,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 8. INPUT TYPE DISTRIBUTION  –  donut chart
#    No independent filter; refreshes with date / user.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user_wise/input_type_dist",
    summary="Input Type Distribution – donut chart",
    tags=["Distributions"],
)
def get_input_type_dist(
    start_date: Optional[str] = Query(None),
    end_date:   Optional[str] = Query(None),
    user:       Optional[str] = Query(None),
):
    """
    Returns source (input type) share by clip count.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    if user:
        rows = analytics_query(
            dimensions=["source"],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("uploaded_by", "=", user)]),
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
        "user_filter": user or "All Users",
        "input_types": input_types,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("user_wise_api:app", host="0.0.0.0", port=8002, reload=True)