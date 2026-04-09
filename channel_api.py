"""
channel_api.py
──────────────
FastAPI endpoints for the Channel tab of the Frammer AI Analytics Platform.

Endpoint map
────────────
GET /api/channel/activity_map   → Channel Activity Map bubble chart data
                                  Per-channel: uploaded, created, published,
                                  activity_score, quality_score, avg_duration
                                  (one row per channel — all channels always returned)

GET /api/channel/user_activity  → User Activity panel (right sidebar)
                                  Per-user: created_count, published_count
                                  Sorted by created_count DESC
                                  Optional: filter by channel(s)

GET /api/channel/multi_dim      → Multi-Dimensional Analysis chart
                                  Cross-tabulates dim1 × dim2 by a chosen metric.
                                  Accepts arbitrary extra filters via query params.
"""

from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import RedirectResponse
from datetime import datetime, timedelta
from typing import Literal, Optional
import uvicorn

from analytics import analytics_query

app = FastAPI(title="Channel Tab API", version="1.0.0")


# ─────────────────────────────────────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────────────────────────────────────

def _parse_dates(start_date: Optional[str], end_date: Optional[str]):
    try:
        end_dt = (
            datetime.strptime(end_date + " 23:59:59", "%Y-%m-%d %H:%M:%S")
            if end_date else datetime.now()
        )
        start_dt = (
            datetime.strptime(start_date, "%Y-%m-%d")
            if start_date
            else (end_dt - timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0)
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD.")
    return start_dt, end_dt


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _safe_div(num, den, scale: float = 1, ndigits: int = 2) -> float:
    d = float(den or 0)
    return round(float(num or 0) / d * scale, ndigits) if d else 0.0


def _created_filters(s: str, e: str, extra: list | None = None) -> list:
    f = [("created_timestamp", "BETWEEN", [s, e])]
    if extra:
        f.extend(extra)
    return f


def _published_filters(s: str, e: str, extra: list | None = None) -> list:
    f = [("published_timestamp", "BETWEEN", [s, e]), ("published", "=", "Yes")]
    if extra:
        f.extend(extra)
    return f


@app.get("/", include_in_schema=False)
def docs_redirect():
    return RedirectResponse(url="/docs")


# ═════════════════════════════════════════════════════════════════════════════
# 1. CHANNEL ACTIVITY MAP
#    Bubble chart: x = uploaded, y = created, size+shade = activity_score
#    Returns one row per channel with ALL metrics needed to render the chart.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel/activity_map",
    summary="Channel Activity Map – per-channel scores for the bubble chart",
    tags=["Channel Activity Map"],
)
def get_channel_activity_map(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="YYYY-MM-DD (defaults to today)"),
):
    """
    Returns one object per channel containing everything the bubble chart needs:

    - `uploaded_count`    → x-axis
    - `created_count`     → y-axis
    - `published_count`   → additional metric
    - `activity_score`    → created / uploaded  (bubble size + shade)
    - `quality_score`     → published / created
    - `avg_created_duration_s` → avg duration of created clips
    - `avg_published_duration_s` → avg duration of published clips

    All channels active in the window are always returned (no pagination).
    The response is sorted by activity_score DESC so the most active
    channels appear first.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    # ── uploaded per channel ──────────────────────────────────────────────────
    upl = {
        r[0]: int(r[1] or 0)
        for r in analytics_query(
            dimensions=["channel"],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("uploaded", "=", True)]),
            sort="count_video_id", order="DESC",
        )
    }

    # ── created per channel (count + total duration) ──────────────────────────
    cre_rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(s, e),
        sort="count_video_id", order="DESC",
    )
    cre       = {r[0]: int(r[1] or 0)   for r in cre_rows}
    cre_dur   = {r[0]: float(r[2] or 0) for r in cre_rows}

    # ── published per channel (count + total duration) ────────────────────────
    pub_rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(s, e),
        sort="count_video_id", order="DESC",
    )
    pub       = {r[0]: int(r[1] or 0)   for r in pub_rows}
    pub_dur   = {r[0]: float(r[2] or 0) for r in pub_rows}

    # ── assemble one object per channel ──────────────────────────────────────
    channels = sorted(set(upl) | set(cre) | set(pub))
    result = []
    for ch in channels:
        u = upl.get(ch, 0)
        c = cre.get(ch, 0)
        p = pub.get(ch, 0)
        result.append({
            "channel":                  ch,
            "uploaded_count":           u,
            "created_count":            c,
            "published_count":          p,
            "activity_score":           _safe_div(c, u),          # created / uploaded
            "quality_score":            _safe_div(p, c),          # published / created
            "avg_created_duration_s":   _safe_div(cre_dur.get(ch, 0), c),
            "avg_published_duration_s": _safe_div(pub_dur.get(ch, 0), p),
        })

    result.sort(key=lambda x: x["activity_score"], reverse=True)

    return {
        "date_range": {"start": s, "end": e},
        "total_channels": len(result),
        "channels": result,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 2. USER ACTIVITY  (right-side panel)
#    Created vs Published per user, sorted by created_count DESC.
#    Optional channel filter so drilling down from the bubble chart works.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/channel/user_activity",
    summary="User Activity panel – created & published count per user",
    tags=["User Activity"],
)
def get_user_activity(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="YYYY-MM-DD (defaults to today)"),
    channels:   Optional[list[str]] = Query(None, description="Filter to one or more channels (repeat param for multiple). Omit for all channels."),
    top_n:      int = Query(50, ge=1, le=500, description="Max users to return"),
):
    """
    Returns per-user created and published counts sorted by created_count DESC.

    This is the 'User Activity — Created vs Published per user' right panel.
    Pass one or more `channels` values to scope to specific channels, e.g.:
        ?channels=CNN&channels=BBC+News

    Response shape per user:
        {
            "user":             "James Brown",
            "created_count":    42,
            "published_count":  18,
            "publish_rate":     42.86   // published / created * 100
        }
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    ch_filter = [("channel", "IN", channels)] if channels else []

    # Created per user
    cre_rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(s, e, ch_filter),
        sort="count_video_id",
        order="DESC",
        limit=top_n,
    )

    # Published per user — get all so we can merge; no limit here
    pub_rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(s, e, ch_filter),
        sort="count_video_id",
        order="DESC",
    )
    pub_map = {r[0]: int(r[1] or 0) for r in pub_rows}

    users = []
    for r in cre_rows:
        user = r[0] or "Unknown"
        c    = int(r[1] or 0)
        p    = pub_map.get(r[0], 0)
        users.append({
            "user":             user,
            "created_count":    c,
            "published_count":  p,
            "publish_rate":     _safe_div(p, c, scale=100),
        })

    return {
        "date_range":       {"start": s, "end": e},
        "channel_filter":   channels or "All Channels",
        "total_users":      len(users),
        "users":            users,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 3. MULTI-DIMENSIONAL ANALYSIS
#    Cross-tabulates any two dimensions by a chosen metric.
#    All filters are optional query params — only this endpoint is called
#    when the DIM dropdowns or filters change.
# ═════════════════════════════════════════════════════════════════════════════

_ALLOWED_DIMS: set[str] = {
    "channel", "lang", "type", "source", "published_platform", "uploaded_by", "team_name",
}
_ALLOWED_METRICS: set[str] = {
    "published_count", "created_count", "uploaded_count",
}
# Columns that accept free-text IN filters from the request
_FILTERABLE_COLS: set[str] = {
    "channel", "lang", "type", "source", "published_platform", "uploaded_by", "team_name",
}


@app.get(
    "/api/channel/multi_dim",
    summary="Multi-Dimensional Analysis – cross-tabulate two dimensions by a metric",
    tags=["Multi-Dimensional Analysis"],
)
def get_multi_dim(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="YYYY-MM-DD (defaults to today)"),

    # Dimension selectors (the DIM 1 / DIM 2 dropdowns)
    dim1: str = Query("channel",  description=f"First dimension.  One of: {sorted(_ALLOWED_DIMS)}"),
    dim2: str = Query("lang",     description=f"Second dimension. One of: {sorted(_ALLOWED_DIMS)}"),

    # Metric toggle
    metric: str = Query(
        "published_count",
        description=f"Metric to aggregate. One of: {sorted(_ALLOWED_METRICS)}",
    ),

    # ── Optional column-level filters ────────────────────────────────────────
    # Each accepts one or more values (repeat the param for multi-select).
    # Only values present in the request are applied; omitting a param = no filter.
    channel:           Optional[list[str]] = Query(None, description="Filter: channel IN [...]"),
    lang:              Optional[list[str]] = Query(None, description="Filter: lang IN [...]"),
    type:              Optional[list[str]] = Query(None, description="Filter: type IN [...]"),
    source:            Optional[list[str]] = Query(None, description="Filter: source IN [...]"),
    published_platform:Optional[list[str]] = Query(None, description="Filter: published_platform IN [...]"),
    uploaded_by:       Optional[list[str]] = Query(None, description="Filter: uploaded_by IN [...]"),
    team_name:         Optional[list[str]] = Query(None, description="Filter: team_name IN [...]"),
):
    """
    Returns flat rows `{ dim1_value, dim2_value, value }` that the frontend
    pivots into a grouped / stacked bar chart.

    **Dimension dropdowns** — change DIM 1 or DIM 2 independently; only this
    endpoint is called, the rest of the page is untouched.

    **Filters** — every filterable column has its own query param that accepts
    one or more values.  Examples:
    ```
    ?dim1=channel&dim2=lang&metric=published_count&channel=CNN&channel=BBC+News
    ?dim1=uploaded_by&dim2=type&lang=Hindi&lang=English
    ```

    **Metric** choices:
    - `published_count`  — rows counted via published_timestamp filter
    - `created_count`    — rows counted via created_timestamp filter
    - `uploaded_count`   — rows where uploaded = True via created_timestamp filter
    """
    # ── validation ────────────────────────────────────────────────────────────
    if dim1 not in _ALLOWED_DIMS:
        raise HTTPException(status_code=400, detail=f"dim1 must be one of {sorted(_ALLOWED_DIMS)}")
    if dim2 not in _ALLOWED_DIMS:
        raise HTTPException(status_code=400, detail=f"dim2 must be one of {sorted(_ALLOWED_DIMS)}")
    if dim1 == dim2:
        raise HTTPException(status_code=400, detail="dim1 and dim2 must be different.")
    if metric not in _ALLOWED_METRICS:
        raise HTTPException(status_code=400, detail=f"metric must be one of {sorted(_ALLOWED_METRICS)}")

    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    # ── build extra filters from whichever column params were provided ────────
    # Map param name → value list provided by caller
    extra_filters: list = []
    col_filter_map = {
        "channel":            channel,
        "lang":               lang,
        "type":               type,
        "source":             source,
        "published_platform": published_platform,
        "uploaded_by":        uploaded_by,
        "team_name":          team_name,
    }
    for col, values in col_filter_map.items():
        if values:
            extra_filters.append((col, "IN", values))

    # ── query ─────────────────────────────────────────────────────────────────
    if metric == "published_count":
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_published_filters(s, e, extra_filters or None),
            sort="count_video_id",
            order="DESC",
        )
    elif metric == "created_count":
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, extra_filters or None),
            sort="count_video_id",
            order="DESC",
        )
    else:  # uploaded_count
        rows = analytics_query(
            dimensions=[dim1, dim2],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(
                s, e,
                [("uploaded", "=", True)] + extra_filters,
            ),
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

    # ── build applied-filters summary for the response ────────────────────────
    applied_filters = {col: vals for col, vals in col_filter_map.items() if vals}

    return {
        "date_range":      {"start": s, "end": e},
        "dim1":            dim1,
        "dim2":            dim2,
        "metric":          metric,
        "applied_filters": applied_filters,
        "total_rows":      len(data),
        "rows":            data,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("channel_api:app", host="0.0.0.0", port=8003, reload=True)