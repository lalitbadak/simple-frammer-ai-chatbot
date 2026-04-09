from analytics import analytics_query

# ══════════════════════════════════════════════════════════════════════════════
#  ALL KPI FUNCTIONS
#
#  Single source of truth: video_list_data_synthesized
#
#  Column reference:
#    headline, source, published, team_name, type, uploaded_by, video_id,
#    published_platform, published_url, lang, channel, duration,
#    created_timestamp, published_timestamp,
#    uploaded (bool)  ← marks the unique uploaded video
#    uploaded_duration ← duration where uploaded is true
#
#  Time scoping:
#    • Created / uploaded metrics  → filter on created_timestamp BETWEEN start_dt, end_dt
#    • Published metrics           → filter on published_timestamp BETWEEN start_dt, end_dt
#
#  Every public function accepts start_dt and end_dt as the first two positional
#  parameters so callers have a uniform interface.
# ══════════════════════════════════════════════════════════════════════════════


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _created_filters(start_dt: str, end_dt: str, extra: list | None = None) -> list:
    """Base filter list scoped to the created_timestamp window."""
    f = [("created_timestamp", "BETWEEN", [start_dt, end_dt])]
    if extra:
        f.extend(extra)
    return f


def _published_filters(start_dt: str, end_dt: str, extra: list | None = None) -> list:
    """Base filter list scoped to the published_timestamp window, published only."""
    f = [
        ("published_timestamp", "BETWEEN", [start_dt, end_dt]),
        ("published", "=", "Yes"),
    ]
    if extra:
        f.extend(extra)
    return f


def _safe_div(numerator, denominator, scale: float = 1, ndigits: int = 2):
    """Divide safely, returning 0 on zero-denominator."""
    d = float(denominator or 0)
    return round(float(numerator or 0) / d * scale, ndigits) if d else 0


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 1 – ISHAN  (global aggregates, type/language/platform shares)
# ══════════════════════════════════════════════════════════════════════════════

def total_published_count(start_dt: str, end_dt: str) -> float:
    """Total number of videos published within the time window."""
    res = analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
    )
    return float(res[0][0] or 0)


def total_uploaded_count(start_dt: str, end_dt: str) -> float:
    """Total number of unique uploaded videos within the time window."""
    res = analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [("uploaded", "=", True)]),
    )
    return float(res[0][0] or 0)


def total_created_count(start_dt: str, end_dt: str) -> float:
    """Total number of videos created within the time window."""
    res = analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
    )
    return float(res[0][0] or 0)


def total_published_duration(start_dt: str, end_dt: str) -> float:
    """Total duration of all published content within the time window."""
    res = analytics_query(
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt),
    )
    return float(res[0][0] or 0)


def total_created_duration(start_dt: str, end_dt: str) -> float:
    """Total duration of all created content within the time window."""
    res = analytics_query(
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt),
    )
    return float(res[0][0] or 0)


def total_uploaded_duration(start_dt: str, end_dt: str) -> float:
    """Total duration of all uploaded content within the time window."""
    res = analytics_query(
        aggregations=[("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, [("uploaded", "=", True)]),
    )
    return float(res[0][0] or 0)


def quality_ratio_bycount(start_dt: str, end_dt: str) -> float:
    """Published count / Created count."""
    return _safe_div(total_published_count(start_dt, end_dt),
                     total_created_count(start_dt, end_dt))


def quality_ratio_byduration(start_dt: str, end_dt: str) -> float:
    """Published duration / Created duration."""
    return _safe_div(total_published_duration(start_dt, end_dt),
                     total_created_duration(start_dt, end_dt))


def activity_rate_bycount(start_dt: str, end_dt: str) -> float:
    """Created count / Uploaded count."""
    return _safe_div(total_created_count(start_dt, end_dt),
                     total_uploaded_count(start_dt, end_dt))


def activity_rate_byduration(start_dt: str, end_dt: str) -> float:
    """Created duration / Uploaded duration."""
    return _safe_div(total_created_duration(start_dt, end_dt),
                     total_uploaded_duration(start_dt, end_dt))


def input_type_share_count(start_dt: str, end_dt: str) -> list:
    """Video count by output/content type for created videos."""
    return analytics_query(
        dimensions=["type"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
    )


def input_type_share_duration(start_dt: str, end_dt: str) -> list:
    """Total duration by output/content type for created videos."""
    return analytics_query(
        dimensions=["type"],
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt),
        sort="sum_duration",
        order="DESC",
    )


# Input type data not available
# def input_type_share_count(start_dt: str, end_dt: str) -> list:
#     """Video count by source (input type) for created videos."""
#     return analytics_query(
#         dimensions=["source"],
#         aggregations=[("COUNT", "video_id")],
#         filters=_created_filters(start_dt, end_dt),
#         sort="count_video_id",
#         order="DESC",
#     )


# def input_type_share_duration(start_dt: str, end_dt: str) -> list:
#     """Total duration by source (input type) for created videos."""
#     return analytics_query(
#         dimensions=["source"],
#         aggregations=[("SUM", "duration")],
#         filters=_created_filters(start_dt, end_dt),
#         sort="sum_duration",
#         order="DESC",
#     )


def language_share_count(start_dt: str, end_dt: str) -> list:
    """Video count by language for created videos."""
    return analytics_query(
        dimensions=["lang"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
    )


def language_share_duration(start_dt: str, end_dt: str) -> list:
    """Total duration by language for created videos."""
    return analytics_query(
        dimensions=["lang"],
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt),
        sort="sum_duration",
        order="DESC",
    )


def platform_share(start_dt: str, end_dt: str) -> list[tuple]:
    """Published video count per publishing platform."""
    rows = analytics_query(
        dimensions=["published_platform"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
    )
    return [(r[0], int(r[1] or 0)) for r in rows if r[0]]


def source_count(start_dt: str, end_dt: str, limit: int = 1) -> list:
    """Most used source within the time window."""
    return analytics_query(
        dimensions=["source"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
        limit=limit,
    )


# Generic count/duration helpers kept for backwards compatibility

def uploaded_count(start_dt: str, end_dt: str, extra_filters: list | None = None):
    """Uploaded video count, optionally with extra filters."""
    return analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded", "=", True)] + (extra_filters or [])),
    )[0]


def created_count(start_dt: str, end_dt: str, extra_filters: list | None = None):
    """Created video count, optionally with extra filters."""
    return analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, extra_filters),
    )[0]


def published_count(start_dt: str, end_dt: str, extra_filters: list | None = None):
    """Published video count, optionally with extra filters."""
    return analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, extra_filters),
    )[0]


def uploaded_duration(start_dt: str, end_dt: str, extra_filters: list | None = None):
    """Uploaded duration, optionally with extra filters."""
    return analytics_query(
        aggregations=[("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded", "=", True)] + (extra_filters or [])),
    )[0]


def created_duration(start_dt: str, end_dt: str, extra_filters: list | None = None):
    """Created duration, optionally with extra filters."""
    return analytics_query(
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt, extra_filters),
    )[0]


def published_duration(start_dt: str, end_dt: str, extra_filters: list | None = None):
    """Published duration, optionally with extra filters."""
    return analytics_query(
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, extra_filters),
    )[0]


def monthly_data_bycount(start_dt: str, end_dt: str) -> list:
    """Count of created videos grouped by week/month."""
    return analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        gp_by_time=("month", "created_timestamp", "trunc")
    )


def monthly_data_byduration(start_dt: str, end_dt: str) -> list:
    """Total created duration grouped by month."""
    return analytics_query(
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt),
        gp_by_time=("month", "created_timestamp", "trunc")
    )


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 2 – AMAN  (per-user KPIs)
# ══════════════════════════════════════════════════════════════════════════════

# ── 1. Published KPIs ─────────────────────────────────────────────────────────

def get_published_kpis(start_dt: str, end_dt: str, username: str) -> dict:
    """Total published videos, duration, and channel-wise breakdown."""

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
    )

    channel_count = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id",
        order="DESC",
    )

    channel_duration = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="sum_duration",
        order="DESC",
    )

    return {
        "total_published_videos":          float(overall[0][0] or 0),
        "total_published_duration":        float(overall[0][1] or 0),
        "channel_wise_published_count":    [
            {"channel": r[0], "count": float(r[1] or 0)} for r in channel_count
        ],
        "channel_wise_published_duration": [
            {"channel": r[0], "duration": float(r[1] or 0)} for r in channel_duration
        ],
    }


# ── 2. Created KPIs ────────────────────────────────────────────────────────────

def get_created_kpis(start_dt: str, end_dt: str, username: str) -> dict:
    """Total created videos, duration, and channel-wise breakdown."""

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
    )

    channel_count = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="count_video_id",
        order="DESC",
    )

    channel_duration = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="sum_duration",
        order="DESC",
    )

    return {
        "total_created_videos":          float(overall[0][0] or 0),
        "total_created_duration":        float(overall[0][1] or 0),
        "channel_wise_created_count":    [
            {"channel": r[0], "count": float(r[1] or 0)} for r in channel_count
        ],
        "channel_wise_created_duration": [
            {"channel": r[0], "duration": float(r[1] or 0)} for r in channel_duration
        ],
    }


# ── 3. Uploaded KPIs ───────────────────────────────────────────────────────────

def get_uploaded_kpis(start_dt: str, end_dt: str, username: str) -> dict:
    """Total uploaded videos, duration, and channel-wise breakdown."""

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, [
            ("uploaded_by", "=", username),
            ("uploaded", "=", True),
        ]),
    )

    channel_count = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [
            ("uploaded_by", "=", username),
            ("uploaded", "=", True),
        ]),
        sort="count_video_id",
        order="DESC",
    )

    channel_duration = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, [
            ("uploaded_by", "=", username),
            ("uploaded", "=", True),
        ]),
        sort="sum_uploaded_duration",
        order="DESC",
    )

    return {
        "total_uploaded_videos":          float(overall[0][0] or 0),
        "total_uploaded_duration":        float(overall[0][1] or 0),
        "channel_wise_uploaded_count":    [
            {"channel": r[0], "count": float(r[1] or 0)} for r in channel_count
        ],
        "channel_wise_uploaded_duration": [
            {"channel": r[0], "duration": float(r[1] or 0)} for r in channel_duration
        ],
    }


# ── 4. Publish Rate ────────────────────────────────────────────────────────────

def get_publish_rate(start_dt: str, end_dt: str, username: str) -> dict:
    """Publish rate = published_count / created_count * 100. Overall and channel-wise."""

    total_pub = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
    )[0][0] or 0)

    total_cre = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
    )[0][0] or 0)

    overall_rate = _safe_div(total_pub, total_cre, scale=100)

    # Channel-wise: pull created and published counts separately then merge
    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    channels = sorted(set(cre_rows) | set(pub_rows))
    channel_wise = [
        {
            "channel":      ch,
            "published":    pub_rows.get(ch, 0),
            "created":      cre_rows.get(ch, 0),
            "publish_rate": _safe_div(pub_rows.get(ch, 0),
                                      cre_rows.get(ch, 0), scale=100),
        }
        for ch in channels
    ]

    return {
        "overall_publish_rate": overall_rate,
        "total_published":      total_pub,
        "total_created":        total_cre,
        "channel_wise":         channel_wise,
    }


# ── 5. Unpublished Videos ──────────────────────────────────────────────────────

def get_unpublished_videos(start_dt: str, end_dt: str, username: str) -> dict:
    """Unpublished = created_count - published_count. Overall and channel-wise."""

    total_cre = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
    )[0][0] or 0)

    total_pub = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
    )[0][0] or 0)

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    channels = sorted(set(cre_rows) | set(pub_rows))
    channel_wise = [
        {
            "channel":     ch,
            "created":     cre_rows.get(ch, 0),
            "published":   pub_rows.get(ch, 0),
            "unpublished": cre_rows.get(ch, 0) - pub_rows.get(ch, 0),
        }
        for ch in channels
    ]

    return {
        "total_unpublished_videos": total_cre - total_pub,
        "channel_wise":             channel_wise,
    }


# ── 6. Average Publish Duration ────────────────────────────────────────────────

def get_avg_publish_duration(start_dt: str, end_dt: str, username: str) -> dict:
    """Avg publish duration = published_duration / published_count. Overall and channel-wise."""

    overall = analytics_query(
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
    )
    total_dur   = float(overall[0][0] or 0)
    total_count = float(overall[0][1] or 0)
    overall_avg = _safe_div(total_dur, total_count)

    channel_data = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="sum_duration",
        order="DESC",
    )
    channel_wise = [
        {
            "channel":              r[0],
            "avg_publish_duration": _safe_div(r[1], r[2]),
        }
        for r in channel_data
    ]

    return {
        "overall_avg_publish_duration": overall_avg,
        "channel_wise":                 channel_wise,
    }


# ── 7. Average Processed Duration ─────────────────────────────────────────────

def get_avg_processed_duration(start_dt: str, end_dt: str, username: str) -> dict:
    """Avg processed duration = created_duration / created_count. Overall and channel-wise."""

    overall = analytics_query(
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
    )
    total_dur   = float(overall[0][0] or 0)
    total_count = float(overall[0][1] or 0)
    overall_avg = _safe_div(total_dur, total_count)

    channel_data = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="sum_duration",
        order="DESC",
    )
    channel_wise = [
        {
            "channel":                r[0],
            "avg_processed_duration": _safe_div(r[1], r[2]),
        }
        for r in channel_data
    ]

    return {
        "overall_avg_processed_duration": overall_avg,
        "channel_wise":                   channel_wise,
    }


# ── 8. Unpublished Processed Backlog ──────────────────────────────────────────

def get_unpublished_backlog(start_dt: str, end_dt: str, username: str) -> dict:
    """Unpublished backlog by channel and source."""

    # By channel
    cre_ch = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}
    pub_ch = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}
    by_channel = [
        {
            "channel":     ch,
            "created":     cre_ch.get(ch, 0),
            "published":   pub_ch.get(ch, 0),
            "unpublished": cre_ch.get(ch, 0) - pub_ch.get(ch, 0),
        }
        for ch in sorted(set(cre_ch) | set(pub_ch))
    ]

    # By source — all videos in window; published flag indicates published status
    source_rows = analytics_query(
        dimensions=["source", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="source",
        order="ASC",
    )

    source_map: dict = {}
    for row in source_rows:
        src, pub_flag, cnt = row[0], row[1], int(row[2] or 0)
        if src not in source_map:
            source_map[src] = {"source": src, "total": 0, "published": 0, "unpublished": 0}
        source_map[src]["total"] += cnt
        if str(pub_flag).strip().lower() == "yes":
            source_map[src]["published"] += cnt
        else:
            source_map[src]["unpublished"] += cnt

    by_source = sorted(source_map.values(), key=lambda x: x["unpublished"], reverse=True)

    return {
        "by_channel": by_channel,
        "by_source":  by_source,
    }


# ── 9. Most / Least Used Channel ──────────────────────────────────────────────

def get_channel_usage(start_dt: str, end_dt: str, username: str) -> dict:
    """Most and least used channel by uploaded count."""

    channel_data = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [
            ("uploaded_by", "=", username),
            ("uploaded", "=", True),
        ]),
        sort="count_video_id",
        order="DESC",
    )
    channel_list = [
        {"channel": r[0], "uploaded_count": float(r[1] or 0)}
        for r in channel_data
    ]

    return {
        "most_used_channel":  channel_list[0]  if channel_list else None,
        "least_used_channel": channel_list[-1] if channel_list else None,
        "all_channels":       channel_list,
    }


# ── 10. Most / Least Used Publishing Platform ─────────────────────────────────

def get_platform_usage(start_dt: str, end_dt: str, username: str) -> dict:
    """Most and least used platform for publishing."""

    rows = analytics_query(
        dimensions=["published_platform"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id",
        order="DESC",
    )

    platform_list = [
        {"platform": r[0], "count": int(r[1] or 0)}
        for r in rows
        if r[0] is not None
    ]

    return {
        "most_used_platform":  platform_list[0]  if platform_list else None,
        "least_used_platform": platform_list[-1] if platform_list else None,
        "all_platforms":       platform_list,
    }


# ── 11. Type of Content Created ───────────────────────────────────────────────

def get_content_type_breakdown(start_dt: str, end_dt: str, username: str) -> dict:
    """Breakdown of content by type."""

    rows = analytics_query(
        dimensions=["type", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="type",
        order="ASC",
    )

    type_map: dict = {}
    for row in rows:
        t, pub_flag, cnt = row[0], row[1], int(row[2] or 0)
        if t not in type_map:
            type_map[t] = {"type": t, "total": 0, "published": 0, "unpublished": 0}
        type_map[t]["total"] += cnt
        if str(pub_flag).strip().lower() == "yes":
            type_map[t]["published"] += cnt
        else:
            type_map[t]["unpublished"] += cnt

    type_list = sorted(type_map.values(), key=lambda x: x["total"], reverse=True)

    return {
        "most_used_type": type_list[0] if type_list else None,
        "all_types":      type_list,
    }


# ── 12. Most Used Source ──────────────────────────────────────────────────────

def get_source_usage(start_dt: str, end_dt: str, username: str) -> dict:
    """Most used source."""

    rows = analytics_query(
        dimensions=["source", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="source",
        order="ASC",
    )

    source_map: dict = {}
    for row in rows:
        src, pub_flag, cnt = row[0], row[1], int(row[2] or 0)
        if src not in source_map:
            source_map[src] = {"source": src, "total": 0, "published": 0, "unpublished": 0}
        source_map[src]["total"] += cnt
        if str(pub_flag).strip().lower() == "yes":
            source_map[src]["published"] += cnt
        else:
            source_map[src]["unpublished"] += cnt

    source_list = sorted(source_map.values(), key=lambda x: x["total"], reverse=True)

    return {
        "most_used_source": source_list[0] if source_list else None,
        "all_sources":      source_list,
    }


# ── 13. Which Channel Pushes Which Content Type More ──────────────────────────

def get_channel_content_type(start_dt: str, end_dt: str, username: str) -> dict:
    """Content type breakdown per channel."""

    rows = analytics_query(
        dimensions=["channel", "type"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="type",
        order="ASC",
    )

    result: dict = {}
    for row in rows:
        ch, content_type, cnt = row[0], row[1], int(row[2] or 0)
        if ch not in result:
            result[ch] = {}
        result[ch][content_type] = result[ch].get(content_type, 0) + cnt

    channel_list = []
    for ch, type_counts in result.items():
        types = sorted(
            [{"type": t, "total": c} for t, c in type_counts.items()],
            key=lambda x: x["total"],
            reverse=True,
        )
        channel_list.append({
            "channel":   ch,
            "top_type":  types[0]["type"] if types else None,
            "all_types": types,
        })

    return {"by_channel": channel_list}


# ── 14. Channel Duration Breakdown ────────────────────────────────────────────

def get_channel_duration_breakdown(start_dt: str, end_dt: str, username: str) -> dict:
    """Per-channel total published duration."""

    rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="sum_duration",
        order="DESC",
    )

    channel_list = [
        {
            "channel":          r[0],
            "published_duration": float(r[1] or 0),
        }
        for r in rows
    ]

    return {
        "by_channel":               channel_list,
        "highest_duration_channel": channel_list[0] if channel_list else None,
    }


# ── 15. Channel Publish Ratio ─────────────────────────────────────────────────

def get_channel_publish_ratio(start_dt: str, end_dt: str, username: str) -> dict:
    """Published ratio = published_count / created_count per channel."""

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    channel_list = [
        {
            "channel":         ch,
            "published_count": pub_rows.get(ch, 0),
            "created_count":   cre_rows.get(ch, 0),
            "publish_ratio":   _safe_div(pub_rows.get(ch, 0),
                                         cre_rows.get(ch, 0), scale=100),
        }
        for ch in sorted(set(cre_rows) | set(pub_rows))
    ]

    channel_list.sort(key=lambda x: x["publish_ratio"], reverse=True)

    return {
        "highest_ratio_channel": channel_list[0]  if channel_list else None,
        "lowest_ratio_channel":  channel_list[-1] if channel_list else None,
        "by_channel":            channel_list,
    }


# ── 16. Most Frequented Channel ───────────────────────────────────────────────

def get_most_frequented_channel(start_dt: str, end_dt: str, username: str) -> dict:
    """Most frequented channel by total activity (uploaded + created + published)."""

    upl_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [
            ("uploaded_by", "=", username),
            ("uploaded", "=", True),
        ]),
        sort="count_video_id", order="DESC",
    )}

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt,
                                 [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id", order="DESC",
    )}

    channels = sorted(set(upl_rows) | set(cre_rows) | set(pub_rows))
    channel_list = [
        {
            "channel":         ch,
            "uploaded_count":  upl_rows.get(ch, 0),
            "created_count":   cre_rows.get(ch, 0),
            "published_count": pub_rows.get(ch, 0),
            "total_activity":  upl_rows.get(ch, 0) + cre_rows.get(ch, 0) + pub_rows.get(ch, 0),
        }
        for ch in channels
    ]

    channel_list.sort(key=lambda x: x["total_activity"], reverse=True)

    return {
        "most_frequented_channel":  channel_list[0]  if channel_list else None,
        "least_frequented_channel": channel_list[-1] if channel_list else None,
        "by_channel":               channel_list,
    }


# ── 17. Channel Publishing Breakdown ──────────────────────────────────────────

def get_channel_publishing_breakdown(start_dt: str, end_dt: str, username: str) -> dict:
    """Per-channel published video count and breakdown by published_platform."""

    rows = analytics_query(
        dimensions=["channel", "published_platform"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt,
                                   [("uploaded_by", "=", username)]),
        sort="count_video_id",
        order="DESC",
    )

    result: dict = {}
    for row in rows:
        ch, plat, cnt = row[0], row[1], int(row[2] or 0)
        if ch not in result:
            result[ch] = {}
        if plat:
            result[ch][plat] = result[ch].get(plat, 0) + cnt

    channel_list = []
    for ch, plat_counts in result.items():
        total = sum(plat_counts.values())
        top   = max(plat_counts, key=plat_counts.get) if plat_counts else None
        channel_list.append({
            "channel":       ch,
            "total_published": total,
            "top_platform":  top,
            "by_platform":   plat_counts,
        })

    channel_list.sort(key=lambda x: x["total_published"], reverse=True)

    return {
        "by_channel":              channel_list,
        "highest_publish_channel": channel_list[0] if channel_list else None,
    }

# Get active users
def get_active_users(start_dt: str, end_dt: str):
    return analytics_query(
        custom_select= "COUNT(DISTINCT uploaded_by)",
        filters=_created_filters(start_dt, end_dt),
    )[0][0]


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 3 – ADITYA  (global / channel-level analytics)
# ══════════════════════════════════════════════════════════════════════════════

# 1. Uploaded Videos (count + duration)
def uploaded_videos(start_dt: str, end_dt: str) -> list:
    return analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id"), ("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, [("uploaded", "=", True)]),
        sort="count_video_id",
        order="DESC",
    )


# 2. Processed / Created Videos (count + duration)
def processed_videos(start_dt: str, end_dt: str) -> list:
    return analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
    )


# 3. Published Videos (count + duration)
def published_videos(start_dt: str, end_dt: str) -> list:
    return analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
    )


# 4. Upload-to-Process Rate (created / uploaded * 100) per channel
def upload_to_process_rate(start_dt: str, end_dt: str) -> list[tuple]:
    upl = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [("uploaded", "=", True)]),
        sort="count_video_id", order="DESC",
    )}
    cre = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id", order="DESC",
    )}
    return [
        (ch, _safe_div(cre.get(ch, 0), upl.get(ch, 0), scale=100))
        for ch in sorted(set(upl) | set(cre))
        if upl.get(ch, 0)
    ]


# 5. Process-to-Publish Rate (published / created * 100) per channel
def process_to_publish_rate(start_dt: str, end_dt: str) -> list[tuple]:
    cre = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id", order="DESC",
    )}
    pub = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id", order="DESC",
    )}
    return [
        (ch, _safe_div(pub.get(ch, 0), cre.get(ch, 0), scale=100))
        for ch in sorted(set(cre) | set(pub))
        if cre.get(ch, 0)
    ]


# 6. Published Duration per channel
def published_duration_by_channel(start_dt: str, end_dt: str) -> list:
    return analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt),
        sort="sum_duration",
        order="DESC",
    )


# 7. Avg Processed Duration (created_duration / created_count) per channel
def avg_processed_duration(start_dt: str, end_dt: str) -> list[tuple]:
    result = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="sum_duration",
        order="DESC",
    )
    return [
        (r[0], _safe_div(r[1], r[2]))
        for r in result if r[2]
    ]


# 8. Avg Published Duration (published_duration / published_count) per channel
def avg_published_duration(start_dt: str, end_dt: str) -> list[tuple]:
    result = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="sum_duration",
        order="DESC",
    )
    return [
        (r[0], _safe_div(r[1], r[2]))
        for r in result if r[2]
    ]


# 9. Unpublished Processed Backlog per language, type, source
def unpublished_backlog(start_dt: str, end_dt: str) -> dict:
    def calc_backlog(dim: str) -> list:
        cre = {r[0]: float(r[1] or 0) for r in analytics_query(
            dimensions=[dim],
            aggregations=[("COUNT", "video_id")],
            filters=_created_filters(start_dt, end_dt),
            sort="count_video_id", order="DESC",
        )}
        pub = {r[0]: float(r[1] or 0) for r in analytics_query(
            dimensions=[dim],
            aggregations=[("COUNT", "video_id")],
            filters=_published_filters(start_dt, end_dt),
            sort="count_video_id", order="DESC",
        )}
        rows = [
            (x, cre.get(x, 0) - pub.get(x, 0))
             for x in set(cre) | set(pub) if x is not None
        ]
        return sorted(rows, key=lambda x: x[1], reverse=True)

    return {
        "language":   calc_backlog("lang"),
        "type":       calc_backlog("type"),
        "source":     calc_backlog("source"),
    }


# 10. Most Used Platform (by published count, top N)
def most_used_platform(start_dt: str, end_dt: str, top_n: int = 3) -> list[tuple]:
    rows = analytics_query(
        dimensions=["published_platform"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
        limit=top_n,
    )
    return [(r[0], int(r[1] or 0)) for r in rows if r[0]]


# 11. Most Used Language (by published count, top N)
def most_used_language(start_dt: str, end_dt: str, top_n: int = 3) -> list:
    return analytics_query(
        dimensions=["lang"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
        limit=top_n,
    )


# 12. Most Used Input Type (source) by published count, top N
# def most_used_input_type(start_dt: str, end_dt: str, top_n: int = 3) -> list:
#     return analytics_query(
#         dimensions=["source"],
#         aggregations=[("COUNT", "video_id")],
#         filters=_published_filters(start_dt, end_dt),
#         sort="count_video_id",
#         order="DESC",
#         limit=top_n,
#     )


# 13. Most Created Output Type (content type) by created count, top N
def most_created_input_type(start_dt: str, end_dt: str, top_n: int = 3) -> list:
    return analytics_query(
        dimensions=["type"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
        limit=top_n,
    )


# 14. Most Active Users (by uploaded count)
def most_active_users(start_dt: str, end_dt: str, top_n: int = 5) -> list:
    return analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [("uploaded", "=", True)]),
        sort="count_video_id",
        order="DESC",
        limit=top_n,
    )


# 15. Least Active Users (by uploaded count)
def least_active_users(start_dt: str, end_dt: str, top_n: int = 5) -> list:
    return analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [("uploaded", "=", True)]),
        sort="count_video_id",
        order="ASC",
        limit=top_n,
    )


# 15a. Publish Percentage per Language
def publish_percentage_language(start_dt: str, end_dt: str) -> list[tuple]:
    result = analytics_query(
        dimensions=["lang"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
    )
    total = sum(r[1] for r in result if r[1])
    return [(r[0], _safe_div(r[1], total, scale=100)) for r in result if total]


# 15b. Publish Percentage per Input Type (source)
# def publish_percentage_input_type(start_dt: str, end_dt: str) -> list[tuple]:
#     result = analytics_query(
#         dimensions=["source"],
#         aggregations=[("COUNT", "video_id")],
#         filters=_published_filters(start_dt, end_dt),
#         sort="count_video_id",
#         order="DESC",
#     )
#     total = sum(r[1] for r in result if r[1])
#     return [(r[0], _safe_div(r[1], total, scale=100)) for r in result if total]


# 15c. Publish Percentage per Output Type (content type)
def publish_percentage_input_type(start_dt: str, end_dt: str) -> list[tuple]:
    result = analytics_query(
        dimensions=["type"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
    )
    total = sum(r[1] for r in result if r[1])
    return [(r[0], _safe_div(r[1], total, scale=100)) for r in result if total]


# 16. Month-wise Growth (created count per month)
def monthwise_growth(start_dt: str, end_dt: str) -> list:
    return analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        gp_by_time=("month", "created_timestamp", "trunc"),
    )


# 17. Input / Output type per video headline
# def video_input_input_type(start_dt: str, end_dt: str, top_n: int = 10) -> list:
#     return analytics_query(
#         dimensions=["headline", "type", "source"],
#         filters=_created_filters(start_dt, end_dt),
#         sort="type",
#         order="ASC",
#         limit=top_n,
#     )


# 18. Overall and channel-wise data
def overall_data(start_dt: str, end_dt: str) -> dict:
    upl = {r[0]: int(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, [("uploaded", "=", True)]),
        sort="count_video_id", order="DESC",
    )}
    cre = {r[0]: int(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id", order="DESC",
    )}
    pub = {r[0]: int(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt),
        sort="count_video_id", order="DESC",
    )}
    channels = sorted(set(upl) | set(cre) | set(pub))
    return [
        {
            "channel":         ch,
            "uploaded_count":  upl.get(ch, 0),
            "created_count":   cre.get(ch, 0),
            "published_count": pub.get(ch, 0),
        }
        for ch in channels
    ]

# Get active channels for a timeperiod
def active_channels(start_dt: str, end_dt: str):
    return analytics_query(
        custom_select= "COUNT(DISTINCT channel)",
        filters=_created_filters(start_dt, end_dt),
    )[0][0]



# 19. Most Used Source
def most_used_source(start_dt: str, end_dt: str, top_n: int = 5) -> list:
    return analytics_query(
        dimensions=["source"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt),
        sort="count_video_id",
        order="DESC",
        limit=top_n,
    )


# 20. Not possible — no description column in the dataset
def channel_description():
    return "Not available — no description column in the dataset"

#------------------NEW----------------------------------------

# 4. Hourly Distribution (Added Duration)
def get_hourly_distribution(start_dt: str, end_dt: str):
    hourly_res = analytics_query(
        aggregations= [
            ("count", "video_id"),
            ("sum", "duration")
        ],
        gp_by_time= ("hour", "created_timestamp"),
        filters=_created_filters(start_dt, end_dt)
    )
    hourly = [{"hour": int(r[2] or 0), "count": int(r[0] or 0), "total_duration": float(r[1] or 0)} for r in hourly_res if r[1] is not None]
    return hourly


# clip-count duration
_DURATION_BUCKETS = [
    ("0-30s",   0,    30),
    ("30-60s",  30,   60),
    ("1-2min",  60,   120),
    ("2-5min",  120,  300),
    ("5min+",   300,  None),   # None = no upper bound
]
def get_clip_count_by_duration(
    start_dt: str,
    end_dt: str,
    channel: str | None = None,
) -> list[dict]:
    
    base_filters = list(_created_filters(start_dt, end_dt))
    if channel is not None:
        base_filters.append(("channel", "=", channel))
 
    result = []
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
        clip_count = int((rows[0][0] if rows else 0) or 0)
        result.append({
            "bucket":     label,
            "min_sec":    lo,
            "max_sec":    hi,
            "clip_count": clip_count,
        })
 
    return result

# ══════════════════════════════════════════════════════════════════════════════
#  USAGE EXAMPLE
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":

    START = "2025-01-01 00:00:00"
    END   = "2025-12-31 23:59:59"
    USER  = "Neha"

    # ── helper ────────────────────────────────────────────────────────────────
    def _run(label: str, fn, *args, **kwargs):
        """Call fn, print result; print the error message on failure."""
        try:
            result = fn(*args, **kwargs)
            print(f"\n{'─'*60}")
            print(f"  {label}")
            print(f"{'─'*60}")
            print(result)
        except Exception as exc:
            print(f"\n[ERROR] {label}: {exc}")

    # ══════════════════════════════════════════════════════════════════════════
    #  SECTION 1 – ISHAN  (global aggregates)
    # ══════════════════════════════════════════════════════════════════════════

    _run("total_published_count",        total_published_count,        START, END)
    _run("total_created_count",          total_created_count,          START, END)
    _run("total_published_duration",     total_published_duration,     START, END)
    _run("total_created_duration",       total_created_duration,       START, END)
    _run("quality_ratio_bycount",        quality_ratio_bycount,        START, END)
    _run("quality_ratio_byduration",     quality_ratio_byduration,     START, END)
    _run("input_type_share_count",      input_type_share_count,      START, END)
    _run("input_type_share_duration",   input_type_share_duration,   START, END)
    # _run("input_type_share_count",       input_type_share_count,       START, END)
    # _run("input_type_share_duration",    input_type_share_duration,    START, END)
    _run("language_share_count",         language_share_count,         START, END)
    _run("language_share_duration",      language_share_duration,      START, END)
    _run("platform_share",               platform_share,               START, END)
    _run("source_count",                 source_count,                 START, END)

    # Generic count/duration helpers (no uploaded)
    _run("created_count (raw)",          created_count,                START, END)
    _run("published_count (raw)",        published_count,              START, END)
    _run("created_duration (raw)",       created_duration,             START, END)
    _run("published_duration (raw)",     published_duration,           START, END)

    # Time-series
    _run("monthly_data_bycount",         monthly_data_bycount,         START, END)
    _run("monthly_data_byduration",      monthly_data_byduration,      START, END)

    # ══════════════════════════════════════════════════════════════════════════
    #  SECTION 2 – AMAN  (per-user KPIs)
    # ══════════════════════════════════════════════════════════════════════════

    _run("get_published_kpis",           get_published_kpis,           START, END, USER)
    _run("get_created_kpis",             get_created_kpis,             START, END, USER)
    _run("get_publish_rate",             get_publish_rate,             START, END, USER)
    _run("get_unpublished_videos",       get_unpublished_videos,       START, END, USER)
    _run("get_avg_publish_duration",     get_avg_publish_duration,     START, END, USER)
    _run("get_avg_processed_duration",   get_avg_processed_duration,   START, END, USER)
    _run("get_unpublished_backlog",      get_unpublished_backlog,      START, END, USER)
    _run("get_platform_usage",           get_platform_usage,           START, END, USER)
    _run("get_content_type_breakdown",   get_content_type_breakdown,   START, END, USER)
    _run("get_source_usage",             get_source_usage,             START, END, USER)
    _run("get_channel_content_type",     get_channel_content_type,     START, END, USER)
    _run("get_channel_duration_breakdown", get_channel_duration_breakdown, START, END, USER)
    _run("get_channel_publish_ratio",    get_channel_publish_ratio,    START, END, USER)
    _run("get_channel_publishing_breakdown", get_channel_publishing_breakdown, START, END, USER)

    # ══════════════════════════════════════════════════════════════════════════
    #  SECTION 3 – ADITYA  (global / channel-level analytics)
    # ══════════════════════════════════════════════════════════════════════════

    _run("processed_videos",             processed_videos,             START, END)
    _run("published_videos",             published_videos,             START, END)
    _run("process_to_publish_rate",      process_to_publish_rate,      START, END)
    _run("published_duration_by_channel", published_duration_by_channel, START, END)
    _run("avg_processed_duration",       avg_processed_duration,       START, END)
    _run("avg_published_duration",       avg_published_duration,       START, END)
    # _run("unpublished_backlog",          unpublished_backlog,          START, END)
    _run("most_used_platform",           most_used_platform,           START, END)
    _run("most_used_language",           most_used_language,           START, END)
    # _run("most_used_input_type",         most_used_input_type,         START, END)
    _run("most_created_input_type",     most_created_input_type,     START, END)
    _run("least_active_users",           least_active_users,           START, END)
    _run("publish_percentage_language",  publish_percentage_language,  START, END)
    # _run("publish_percentage_input_type", publish_percentage_input_type, START, END)
    _run("publish_percentage_input_type", publish_percentage_input_type, START, END)
    _run("monthwise_growth",             monthwise_growth,             START, END)
    # _run("video_input_input_type",      video_input_input_type,      START, END)
    _run("overall_data",                 overall_data,                 START, END)
    _run("most_used_source",             most_used_source,             START, END)
    _run("channel_description",          channel_description)

    #-------------------------NEW-------------------------------
    _run("active channels", active_channels, START, END)
    _run("active users", get_active_users, START, END)
    _run("hourly distribution", get_hourly_distribution, START, END)
    _run("clip_count_by_duration (channel A)", get_clip_count_by_duration, START, END, "A")
    _run("total_uploaded_count", total_uploaded_count, START, END)
    _run("total_uploaded_duration", total_uploaded_duration, START, END)
