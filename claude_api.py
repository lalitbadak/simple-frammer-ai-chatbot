import os
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import RedirectResponse
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional
import uvicorn

# ── KPI functions (single source of truth) ────────────────────────────────────
from kpis import (
    # Overview scalars
    total_uploaded_count,
    total_created_count,
    total_published_count,
    total_created_duration,
    total_published_duration,
    total_uploaded_duration,
    activity_rate_bycount,
    quality_ratio_bycount,
    active_channels,
    get_active_users,               # COUNT DISTINCT uploaded_by

    # Breakdowns
    # output_type_share_count,
    # output_type_share_duration,
    input_type_share_count,
    language_share_count,
    language_share_duration,
    platform_share,
    # publish_percentage_output_type, # % share of published count per output type

    # Trends
    monthly_data_bycount,           # per-month created count time-series

    # Hourly distribution
    get_hourly_distribution,
)

# analytics_query is only needed for the multi-metric usage-trends time-series
# (4 aggregations in one query — no single KPI covers this combination).
from analytics import analytics_query

app = FastAPI(title="Executive Tab API")


@app.get("/", include_in_schema=False)
def docs_redirect():
    return RedirectResponse(url='/docs')


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _parse_dates(start_date: Optional[str], end_date: Optional[str]):
    """Parse and normalise the optional date query parameters."""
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
            detail="Invalid date format. Use YYYY-MM-DD."
        )
    return start_dt, end_dt


def _fmt(dt: datetime) -> str:
    """Format a datetime for KPI function consumption."""
    return dt.strftime("%Y-%m-%d %H:%M:%S")


# ─────────────────────────────────────────────────────────────────────────────
# Endpoint
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/executive_tab")
def get_executive_tab_data(
    start_date: Optional[str] = Query(None, description="Start date in YYYY-MM-DD format (defaults to 30 days ago)"),
    end_date:   Optional[str] = Query(None, description="End date in YYYY-MM-DD format (defaults to today)"),
    interval:   str           = Query("month", description="Interval for trends: day, week, month, quarter"),
):
    """
    Fetches all Executive Tab data for a given date range and interval.
    If no dates are provided, defaults to the last 30 days.
    Each metric delegates to the corresponding KPI function in kpis.py.
    """

    start_dt, end_dt = _parse_dates(start_date, end_date)
    s, e = _fmt(start_dt), _fmt(end_dt)

    # ── 1. Overview scalars ───────────────────────────────────────────────────
    uploads        = int(total_uploaded_count(s, e))
    created        = int(total_created_count(s, e))
    published      = int(total_published_count(s, e))
    n_channels     = int(active_channels(s, e))
    active_users   = int(get_active_users(s, e) or 0)   # COUNT DISTINCT uploaded_by
    created_duration = int(total_created_duration(s, e) or 0)
    uploaded_duration = int(total_uploaded_duration(s, e) or 0)
    published_duration = int(total_published_duration(s, e) or 0)
    activity_score = activity_rate_bycount(s, e)         # created / uploaded
    quality_score  = quality_ratio_bycount(s, e)         # published / created

    # ── 2. Breakdowns ─────────────────────────────────────────────────────────

    # Output types — count + duration merged by type key
    # ot_count_rows      = output_type_share_count(s, e)   # [(type, count), ...]
    # count_output_types = len(ot_count_rows)              # distinct type count
    # ot_dur_rows        = output_type_share_duration(s, e)
    # ot_dur_map         = {r[0]: float(r[1] or 0) for r in ot_dur_rows}
    # output_types       = [
    #     {
    #         "type":           r[0] if r[0] else "Unknown",
    #         "count":          int(r[1] or 0),
    #         "total_duration": ot_dur_map.get(r[0], 0.0),
    #     }
    #     for r in ot_count_rows
    # ]

    # Input types
    it_count_rows = input_type_share_count(s, e)
    input_types   = [
        {
            "type":  r[0] if r[0] else "Unknown",
            "count": int(r[1] or 0),
        }
        for r in it_count_rows
    ]

    # Languages — count + duration merged by lang key
    lang_count_rows = language_share_count(s, e)
    lang_dur_rows   = language_share_duration(s, e)
    lang_dur_map    = {r[0]: float(r[1] or 0) for r in lang_dur_rows}
    languages       = [
        {
            "language":       r[0] if r[0] else "Unknown",
            "count":          int(r[1] or 0),
            "total_duration": lang_dur_map.get(r[0], 0.0),
        }
        for r in lang_count_rows
    ]

    # Social platforms
    plat_rows = platform_share(s, e)          # [(platform, count), ...]
    platforms = [
        {"platform": r[0], "count": r[1]}
        for r in plat_rows
    ]

    # Publish % share per output type  → [(type, pct), ...]
    # pub_pct_rows = publish_percentage_output_type(s, e)
    # publish_pct_by_output_type = [
    #     {"type": r[0] if r[0] else "Unknown", "publish_percentage": r[1]}
    #     for r in pub_pct_rows
    # ]

    # ── 3. Trends ─────────────────────────────────────────────────────────────
    trunc_interval = "month" if interval.lower() == "quarter" else "day"

    # Multi-metric usage trends (uploads / created / published / duration per period)
    trends_res = analytics_query(
        aggregations=[
            {"func": "count", "col": "source", "distinct": True},
            ("count", "video_id"),
            {"func": "count", "col": "source", "filter": ("published", "=", "Yes")},
            ("sum", "duration"),
        ],
        gp_by_time=(trunc_interval, "created_timestamp", "trunc"),
        filters=[("created_timestamp", "BETWEEN", [start_dt, end_dt])],
    )
    trends = []
    for r in trends_res:
        if r[4]:
            period_str = (
                r[4].strftime("%Y-%m-%d") if isinstance(r[4], datetime) else str(r[4])
            )
            trends.append({
                "period":         period_str,
                "uploads":        int(r[0] or 0),
                "created":        int(r[1] or 0),
                "published":      int(r[2] or 0),
                "total_duration": float(r[3] or 0),
            })

    # Monthly created count time-series from kpis.monthly_data_bycount
    monthly_rows = monthly_data_bycount(s, e)   # [(count, period), ...]
    monthly_created = [
        {
            "period":        r[-1].strftime("%Y-%m-%d") if isinstance(r[-1], datetime) else str(r[-1]),
            "created_count": int(r[0] or 0),
        }
        for r in monthly_rows
        if r[-1] is not None
    ]

    # ── 4. Hourly distribution ────────────────────────────────────────────────
    hourly = get_hourly_distribution(s, e)

    # ── Response ──────────────────────────────────────────────────────────────
    return {
        "overview": {
            "total_uploads":    uploads,
            "total_created":    created,
            "total_published":  published,
            "active_channels":  n_channels,
            "active_users":     active_users,
            "activity_score":   activity_score,
            "quality_score":    quality_score,
            "total_uploaded_duration": uploaded_duration,
            "total_created_duration": created_duration,
            "total_published_duration": published_duration
            # "no_of_output_types": {
            #     "count":            count_output_types,
            #     "total_duration_s": total_duration,
            # },
        },
        "breakdowns": {
            # "output_types":               output_types,
            "input_types":                input_types,
            "languages":                  languages,
            "social_platforms":           platforms,
            # "publish_pct_by_output_type": publish_pct_by_output_type,
        },
        "trends": {
            "interval":              interval,
            "truncation_used":       trunc_interval,
            "usage_trends":          trends,
            "monthly_created_count": monthly_created,
            "hourly_distribution":   hourly,
        },
    }


if __name__ == "__main__":
    uvicorn.run("claude_api:app", host="0.0.0.0", port=8000, reload=True)