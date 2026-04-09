"""
user_api.py
───────────
FastAPI endpoints for the Users tab of the Frammer AI Analytics Platform.
Exact mirror of channel_api.py with user ↔ channel swapped throughout.

Endpoint map
────────────
GET /api/user/activity_map      → User Activity Map bubble chart data
                                  Per-user: uploaded, created, published,
                                  activity_score, quality_score, avg_duration
                                  (one row per user — all users always returned)

GET /api/user/channel_activity  → Channel Activity panel (right sidebar)
                                  Per-channel: created_count, published_count
                                  Sorted by created_count DESC
                                  Optional: filter by user(s)

GET /api/user/multi_dim         → Multi-Dimensional Analysis chart
                                  Cross-tabulates dim1 × dim2 by a chosen metric.
                                  Accepts arbitrary extra filters via query params.
                                  Default: dim1=uploaded_by, dim2=lang
"""

from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import RedirectResponse
from datetime import datetime, timedelta
from typing import Optional
import uvicorn

from analytics import analytics_query

app = FastAPI(title="Users Tab API", version="1.0.0")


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
# 1. USER ACTIVITY MAP
#    Bubble chart: x = uploaded, y = created, size+shade = activity_score
#    Returns one row per user with ALL metrics needed to render the chart.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user/activity_map",
    summary="User Activity Map – per-user scores for the bubble chart",
    tags=["User Activity Map"],
)
def get_user_activity_map(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="YYYY-MM-DD (defaults to today)"),
):
    """
    Returns one object per user containing everything the bubble chart needs:

    - `uploaded_count`           → x-axis
    - `created_count`            → y-axis
    - `published_count`          → additional metric
    - `activity_score`           → created / uploaded  (bubble size + shade)
    - `quality_score`            → published / created
    - `avg_created_duration_s`   → avg duration of created clips
    - `avg_published_duration_s` → avg duration of published clips

    All users active in the window are always returned (no pagination).
    Sorted by activity_score DESC so the most active users appear first.
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    # ── uploaded per user ─────────────────────────────────────────────────────
    upl = {
        r[0]: int(r[1] or 0)
        for r in analytics_query(
            dimensions=["uploaded_by"],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(s, e, [("uploaded", "=", True)]),
            sort="count_video_id", order="DESC",
        )
    }

    # ── created per user (count + total duration) ─────────────────────────────
    cre_rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(s, e),
        sort="count_video_id", order="DESC",
    )
    cre     = {r[0]: int(r[1] or 0)   for r in cre_rows}
    cre_dur = {r[0]: float(r[2] or 0) for r in cre_rows}

    # ── published per user (count + total duration) ───────────────────────────
    pub_rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(s, e),
        sort="count_video_id", order="DESC",
    )
    pub     = {r[0]: int(r[1] or 0)   for r in pub_rows}
    pub_dur = {r[0]: float(r[2] or 0) for r in pub_rows}

    # ── assemble one object per user ──────────────────────────────────────────
    users = sorted(set(upl) | set(cre) | set(pub))
    result = []
    for usr in users:
        u = upl.get(usr, 0)
        c = cre.get(usr, 0)
        p = pub.get(usr, 0)
        result.append({
            "user":                     usr,
            "uploaded_count":           u,
            "created_count":            c,
            "published_count":          p,
            "activity_score":           _safe_div(c, u),           # created / uploaded
            "quality_score":            _safe_div(p, c),           # published / created
            "avg_created_duration_s":   _safe_div(cre_dur.get(usr, 0), c),
            "avg_published_duration_s": _safe_div(pub_dur.get(usr, 0), p),
        })

    result.sort(key=lambda x: x["activity_score"], reverse=True)

    return {
        "date_range":  {"start": s, "end": e},
        "total_users": len(result),
        "users":       result,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 2. CHANNEL ACTIVITY  (right-side panel)
#    Created vs Published per channel, sorted by created_count DESC.
#    Optional user filter so drilling down from the bubble chart works.
# ═════════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/user/channel_activity",
    summary="Channel Activity panel – created & published count per channel",
    tags=["Channel Activity"],
)
def get_channel_activity(
    start_date: Optional[str]      = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str]      = Query(None, description="YYYY-MM-DD (defaults to today)"),
    users:      Optional[list[str]] = Query(
        None,
        description="Filter to one or more users (repeat param for multiple). Omit for all users.",
    ),
    top_n: int = Query(50, ge=1, le=500, description="Max channels to return"),
):
    """
    Returns per-channel created and published counts sorted by created_count DESC.

    This is the 'Channel Activity — Created vs Published per channel' right panel.
    Pass one or more `users` values to scope to specific users, e.g.:
        ?users=James+Brown&users=Liam+Murphy

    Response shape per channel:
        {
            "channel":          "CNN",
            "created_count":    42,
            "published_count":  18,
            "publish_rate":     42.86   // published / created * 100
        }
    """
    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    usr_filter = [("uploaded_by", "IN", users)] if users else []

    # Created per channel
    cre_rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(s, e, usr_filter),
        sort="count_video_id",
        order="DESC",
        limit=top_n,
    )

    # Published per channel — no limit so merge is complete
    pub_rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(s, e, usr_filter),
        sort="count_video_id",
        order="DESC",
    )
    pub_map = {r[0]: int(r[1] or 0) for r in pub_rows}

    channels = []
    for r in cre_rows:
        ch = r[0] or "Unknown"
        c  = int(r[1] or 0)
        p  = pub_map.get(r[0], 0)
        channels.append({
            "channel":          ch,
            "created_count":    c,
            "published_count":  p,
            "publish_rate":     _safe_div(p, c, scale=100),
        })

    return {
        "date_range":     {"start": s, "end": e},
        "user_filter":    users or "All Users",
        "total_channels": len(channels),
        "channels":       channels,
    }


# ═════════════════════════════════════════════════════════════════════════════
# 3. MULTI-DIMENSIONAL ANALYSIS
#    Cross-tabulates any two dimensions by a chosen metric.
#    Default dims are uploaded_by × lang (user context).
#    All filters are optional query params — only this endpoint is called
#    when the DIM dropdowns or filters change.
# ═════════════════════════════════════════════════════════════════════════════

_ALLOWED_DIMS: set[str] = {
    "channel", "lang", "type", "source", "published_platform", "uploaded_by", "team_name",
}
_ALLOWED_METRICS: set[str] = {
    "published_count", "created_count", "uploaded_count",
}


@app.get(
    "/api/user/multi_dim",
    summary="Multi-Dimensional Analysis – cross-tabulate two dimensions by a metric",
    tags=["Multi-Dimensional Analysis"],
)
def get_multi_dim(
    start_date: Optional[str] = Query(None, description="YYYY-MM-DD (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="YYYY-MM-DD (defaults to today)"),

    # Dimension selectors (DIM 1 / DIM 2 dropdowns)
    # Defaults are swapped vs channel_api: uploaded_by is now DIM 1
    dim1: str = Query("uploaded_by", description=f"First dimension.  One of: {sorted(_ALLOWED_DIMS)}"),
    dim2: str = Query("lang",        description=f"Second dimension. One of: {sorted(_ALLOWED_DIMS)}"),

    # Metric toggle
    metric: str = Query(
        "published_count",
        description=f"Metric to aggregate. One of: {sorted(_ALLOWED_METRICS)}",
    ),

    # ── Optional column-level filters ────────────────────────────────────────
    # Each accepts one or more values (repeat the param for multi-select).
    # Only params present in the request are applied; omitting = no filter.
    channel:            Optional[list[str]] = Query(None, description="Filter: channel IN [...]"),
    lang:               Optional[list[str]] = Query(None, description="Filter: lang IN [...]"),
    type:               Optional[list[str]] = Query(None, description="Filter: type IN [...]"),
    source:             Optional[list[str]] = Query(None, description="Filter: source IN [...]"),
    published_platform: Optional[list[str]] = Query(None, description="Filter: published_platform IN [...]"),
    uploaded_by:        Optional[list[str]] = Query(None, description="Filter: uploaded_by IN [...]"),
    team_name:          Optional[list[str]] = Query(None, description="Filter: team_name IN [...]"),
):
    """
    Returns flat rows `{ dim1_value, dim2_value, value }` that the frontend
    pivots into a grouped / stacked bar chart.

    **Dimension dropdowns** — change DIM 1 or DIM 2 independently; only this
    endpoint is called, the rest of the page is untouched.

    **Filters** — every filterable column has its own query param that accepts
    one or more values.  Examples:
    ```
    ?dim1=uploaded_by&dim2=lang&metric=published_count&uploaded_by=James+Brown
    ?dim1=uploaded_by&dim2=channel&lang=Hindi&lang=English
    ```

    **Metric** choices:
    - `published_count` — rows counted via published_timestamp filter
    - `created_count`   — rows counted via created_timestamp filter
    - `uploaded_count`  — rows where uploaded = True via created_timestamp filter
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
    col_filter_map = {
        "channel":            channel,
        "lang":               lang,
        "type":               type,
        "source":             source,
        "published_platform": published_platform,
        "uploaded_by":        uploaded_by,
        "team_name":          team_name,
    }
    extra_filters = [
        (col, "IN", values)
        for col, values in col_filter_map.items()
        if values
    ]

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

    # ── applied-filters summary ───────────────────────────────────────────────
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
    uvicorn.run("user_api:app", host="0.0.0.0", port=8004, reload=True)