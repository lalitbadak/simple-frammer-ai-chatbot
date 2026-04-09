# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 3 – ADITYA  (per-channel KPIs)
#
#  Each function now accepts `channels: list[str]` instead of `channel: str`.
#  Passing None or an empty list means "all channels" (no channel filter).
#  A single channel is passed as ["CNN"], multiple as ["CNN", "BBC", "NHK"].
#
#  The same pattern is applied to Aman's user KPIs: `users: list[str]`.
#
#  Implementation detail
#  ─────────────────────
#  Single-value lists still use IN so the query layer is uniform.
#  The helper _ch_filter / _usr_filter returns [] (no filter) when the list
#  is empty/None, or [("channel", "IN", channels)] / [("uploaded_by", "IN", users)]
#  otherwise — both of which analytics_query already handles correctly.
# ══════════════════════════════════════════════════════════════════════════════

from analytics import analytics_query


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers  (shared by both sections)
# ─────────────────────────────────────────────────────────────────────────────

def _created_filters(start_dt: str, end_dt: str, extra: list | None = None) -> list:
    f = [("created_timestamp", "BETWEEN", [start_dt, end_dt])]
    if extra:
        f.extend(extra)
    return f


def _published_filters(start_dt: str, end_dt: str, extra: list | None = None) -> list:
    f = [
        ("published_timestamp", "BETWEEN", [start_dt, end_dt]),
        ("published", "=", "Yes"),
    ]
    if extra:
        f.extend(extra)
    return f


def _safe_div(numerator, denominator, scale: float = 1, ndigits: int = 2):
    d = float(denominator or 0)
    return round(float(numerator or 0) / d * scale, ndigits) if d else 0


def _ch_filter(channels: list[str] | None) -> list:
    """Return an IN filter for channels, or [] if no restriction."""
    if not channels:
        return []
    return [("channel", "IN", channels)]


def _usr_filter(users: list[str] | None) -> list:
    """Return an IN filter for uploaded_by, or [] if no restriction."""
    if not users:
        return []
    return [("uploaded_by", "IN", users)]


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 3 – ADITYA  (channel-wise KPIs, now accepting a list of channels)
# ══════════════════════════════════════════════════════════════════════════════

# ── 1. Uploaded Videos ────────────────────────────────────────────────────────

def uploaded_videos(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Total uploaded videos + duration for the given channels, broken down by user.

    Args:
        channels: List of channel names to filter on. None / [] means all channels.
    """
    ch = _ch_filter(channels)

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, ch + [("uploaded", "=", True)]),
    )

    user_count = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch + [("uploaded", "=", True)]),
        sort="count_video_id",
        order="DESC",
    )

    user_duration = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, ch + [("uploaded", "=", True)]),
        sort="sum_uploaded_duration",
        order="DESC",
    )

    return {
        "channels_filter":             channels or "All",
        "total_uploaded_videos":       float(overall[0][0] or 0),
        "total_uploaded_duration":     float(overall[0][1] or 0),
        "user_wise_uploaded_count":    [
            {"user": r[0], "count": float(r[1] or 0)} for r in user_count
        ],
        "user_wise_uploaded_duration": [
            {"user": r[0], "duration": float(r[1] or 0)} for r in user_duration
        ],
    }


# ── 2. Processed / Created Videos ────────────────────────────────────────────

def processed_videos(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Total created videos + duration for the given channels, broken down by user."""
    ch = _ch_filter(channels)

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt, ch),
    )

    user_count = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="count_video_id",
        order="DESC",
    )

    user_duration = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="sum_duration",
        order="DESC",
    )

    return {
        "channels_filter":            channels or "All",
        "total_created_videos":       float(overall[0][0] or 0),
        "total_created_duration":     float(overall[0][1] or 0),
        "user_wise_created_count":    [
            {"user": r[0], "count": float(r[1] or 0)} for r in user_count
        ],
        "user_wise_created_duration": [
            {"user": r[0], "duration": float(r[1] or 0)} for r in user_duration
        ],
    }


# ── 3. Published Videos ───────────────────────────────────────────────────────

def published_videos(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Total published videos + duration for the given channels, broken down by user."""
    ch = _ch_filter(channels)

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, ch),
    )

    user_count = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id",
        order="DESC",
    )

    user_duration = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="sum_duration",
        order="DESC",
    )

    return {
        "channels_filter":              channels or "All",
        "total_published_videos":       float(overall[0][0] or 0),
        "total_published_duration":     float(overall[0][1] or 0),
        "user_wise_published_count":    [
            {"user": r[0], "count": float(r[1] or 0)} for r in user_count
        ],
        "user_wise_published_duration": [
            {"user": r[0], "duration": float(r[1] or 0)} for r in user_duration
        ],
    }


# ── 4. Upload-to-Process Rate ─────────────────────────────────────────────────

def upload_to_process_rate(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Upload-to-process rate = created / uploaded * 100, overall + per user."""
    ch = _ch_filter(channels)

    total_upl = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch + [("uploaded", "=", True)]),
    )[0][0] or 0)

    total_cre = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
    )[0][0] or 0)

    overall_rate = _safe_div(total_cre, total_upl, scale=100)

    upl_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch + [("uploaded", "=", True)]),
        sort="count_video_id", order="DESC",
    )}

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="count_video_id", order="DESC",
    )}

    users = sorted(set(upl_rows) | set(cre_rows))
    user_wise = [
        {
            "user":                   u,
            "uploaded":               upl_rows.get(u, 0),
            "created":                cre_rows.get(u, 0),
            "upload_to_process_rate": _safe_div(cre_rows.get(u, 0), upl_rows.get(u, 0), scale=100),
        }
        for u in users
    ]

    return {
        "channels_filter":                channels or "All",
        "overall_upload_to_process_rate": overall_rate,
        "total_uploaded":                 total_upl,
        "total_created":                  total_cre,
        "user_wise":                      user_wise,
    }


# ── 5. Process-to-Publish Rate ────────────────────────────────────────────────

def process_to_publish_rate(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Process-to-publish rate = published / created * 100, overall + per user."""
    ch = _ch_filter(channels)

    total_pub = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
    )[0][0] or 0)

    total_cre = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
    )[0][0] or 0)

    overall_rate = _safe_div(total_pub, total_cre, scale=100)

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id", order="DESC",
    )}

    users = sorted(set(cre_rows) | set(pub_rows))
    user_wise = [
        {
            "user":                    u,
            "published":               pub_rows.get(u, 0),
            "created":                 cre_rows.get(u, 0),
            "process_to_publish_rate": _safe_div(pub_rows.get(u, 0), cre_rows.get(u, 0), scale=100),
        }
        for u in users
    ]

    return {
        "channels_filter":                 channels or "All",
        "overall_process_to_publish_rate": overall_rate,
        "total_published":                 total_pub,
        "total_created":                   total_cre,
        "user_wise":                       user_wise,
    }


# ── 6. Published Duration ─────────────────────────────────────────────────────

def published_duration_by_channel(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Total published duration for the given channels, broken down per user."""
    ch = _ch_filter(channels)

    overall = analytics_query(
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, ch),
    )

    user_data = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="sum_duration",
        order="DESC",
    )

    user_wise = [
        {"user": r[0], "published_duration": float(r[1] or 0)}
        for r in user_data
    ]

    return {
        "channels_filter":           channels or "All",
        "total_published_duration":  float(overall[0][0] or 0),
        "highest_duration_user":     user_wise[0] if user_wise else None,
        "user_wise":                 user_wise,
    }


# ── 7. Avg Processed Duration ─────────────────────────────────────────────────

def avg_processed_duration(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Avg processed duration = created_duration / created_count, overall + per user."""
    ch = _ch_filter(channels)

    overall = analytics_query(
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
    )
    overall_avg = _safe_div(overall[0][0], overall[0][1])

    user_data = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="sum_duration",
        order="DESC",
    )
    user_wise = [
        {"user": r[0], "avg_processed_duration": _safe_div(r[1], r[2])}
        for r in user_data if r[2]
    ]

    return {
        "channels_filter":                channels or "All",
        "overall_avg_processed_duration": overall_avg,
        "user_wise":                      user_wise,
    }


# ── 8. Avg Published Duration ─────────────────────────────────────────────────

def avg_published_duration(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Avg published duration = published_duration / published_count, overall + per user."""
    ch = _ch_filter(channels)

    overall = analytics_query(
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
    )
    overall_avg = _safe_div(overall[0][0], overall[0][1])

    user_data = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="sum_duration",
        order="DESC",
    )
    user_wise = [
        {"user": r[0], "avg_published_duration": _safe_div(r[1], r[2])}
        for r in user_data if r[2]
    ]

    return {
        "channels_filter":               channels or "All",
        "overall_avg_published_duration": overall_avg,
        "user_wise":                     user_wise,
    }


# ── 9. Unpublished Processed Backlog ──────────────────────────────────────────

def unpublished_backlog(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Unpublished backlog by user and source, scoped to the given channels."""
    ch = _ch_filter(channels)

    cre_usr = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="count_video_id", order="DESC",
    )}
    pub_usr = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id", order="DESC",
    )}
    by_user = [
        {
            "user":        u,
            "created":     cre_usr.get(u, 0),
            "published":   pub_usr.get(u, 0),
            "unpublished": cre_usr.get(u, 0) - pub_usr.get(u, 0),
        }
        for u in sorted(set(cre_usr) | set(pub_usr))
    ]

    source_rows = analytics_query(
        dimensions=["source", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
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
        "channels_filter": channels or "All",
        "by_user":         by_user,
        "by_source":       by_source,
    }


# ── 10. Most / Least Used Platform ───────────────────────────────────────────

def most_used_platform(start_dt: str, end_dt: str, channels: list[str] | None = None, top_n: int = 3) -> dict:
    """Most and least used publishing platform within the given channels."""
    ch = _ch_filter(channels)

    rows = analytics_query(
        dimensions=["published_platform"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id",
        order="DESC",
    )

    platform_list = [
        {"platform": r[0], "count": int(r[1] or 0)}
        for r in rows if r[0] is not None
    ]

    return {
        "channels_filter":     channels or "All",
        "most_used_platform":  platform_list[0]  if platform_list else None,
        "least_used_platform": platform_list[-1] if platform_list else None,
        "top_n":               platform_list[:top_n],
        "all_platforms":       platform_list,
    }


# ── 11. Most Used Language ────────────────────────────────────────────────────

def most_used_language(start_dt: str, end_dt: str, channels: list[str] | None = None, top_n: int = 3) -> dict:
    """Most used language by published count within the given channels."""
    ch = _ch_filter(channels)

    rows = analytics_query(
        dimensions=["lang"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id",
        order="DESC",
    )

    lang_list = [
        {"language": r[0], "count": int(r[1] or 0)}
        for r in rows if r[0] is not None
    ]

    return {
        "channels_filter":     channels or "All",
        "most_used_language":  lang_list[0]  if lang_list else None,
        "least_used_language": lang_list[-1] if lang_list else None,
        "top_n":               lang_list[:top_n],
        "all_languages":       lang_list,
    }


# ── 12. Content Type Breakdown ────────────────────────────────────────────────

def most_created_input_type(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Content type breakdown (published vs unpublished) within the given channels."""
    ch = _ch_filter(channels)

    rows = analytics_query(
        dimensions=["type", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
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
        "channels_filter": channels or "All",
        "most_used_type":  type_list[0] if type_list else None,
        "all_types":       type_list,
    }


# ── 13. Most / Least Active Users ────────────────────────────────────────────

def most_active_users(start_dt: str, end_dt: str, channels: list[str] | None = None, top_n: int = 5) -> dict:
    """Most and least active users in the given channels by uploaded count."""
    ch = _ch_filter(channels)

    rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch + [("uploaded", "=", True)]),
        sort="count_video_id",
        order="DESC",
    )

    user_list = [
        {"user": r[0], "uploaded_count": float(r[1] or 0)}
        for r in rows
    ]

    return {
        "channels_filter":   channels or "All",
        "most_active_user":  user_list[0]  if user_list else None,
        "least_active_user": user_list[-1] if user_list else None,
        "top_n":             user_list[:top_n],
        "all_users":         user_list,
    }


# ── 14. Publish Percentage by Language ───────────────────────────────────────

def publish_percentage_language(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Percentage share of published videos by language within the given channels."""
    ch = _ch_filter(channels)

    rows = analytics_query(
        dimensions=["lang"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id",
        order="DESC",
    )

    total = sum(r[1] for r in rows if r[1]) or 0
    lang_list = [
        {
            "language":   r[0],
            "count":      int(r[1] or 0),
            "percentage": _safe_div(r[1], total, scale=100),
        }
        for r in rows if total
    ]

    return {
        "channels_filter": channels or "All",
        "top_language":    lang_list[0] if lang_list else None,
        "all_languages":   lang_list,
    }


# ── 15. Publish Percentage by Output Type ────────────────────────────────────

def publish_percentage_input_type(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Percentage share of published videos by content type within the given channels."""
    ch = _ch_filter(channels)

    rows = analytics_query(
        dimensions=["type"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id",
        order="DESC",
    )

    total = sum(r[1] for r in rows if r[1]) or 0
    type_list = [
        {
            "type":       r[0],
            "count":      int(r[1] or 0),
            "percentage": _safe_div(r[1], total, scale=100),
        }
        for r in rows if total
    ]

    return {
        "channels_filter": channels or "All",
        "top_type":        type_list[0] if type_list else None,
        "all_types":       type_list,
    }


# ── 16. Month-wise Growth ─────────────────────────────────────────────────────

def monthwise_growth(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Created video count per month for the given channels, with user-wise breakdown."""
    ch = _ch_filter(channels)

    monthly_rows = analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        gp_by_time=("month", "created_timestamp", "trunc"),
    )

    monthly = [
        {"month": str(r[1]), "count": int(r[0] or 0)}
        for r in monthly_rows
    ]

    user_rows = analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="count_video_id",
        order="DESC",
    )

    user_wise = [
        {"user": r[0], "total_created": int(r[1] or 0)}
        for r in user_rows
    ]

    return {
        "channels_filter": channels or "All",
        "monthly_trend":   monthly,
        "user_wise":       user_wise,
    }


# ── 17. Overall Data ─────────────────────────────────────────────────────────

def overall_data(start_dt: str, end_dt: str, channels: list[str] | None = None) -> dict:
    """Uploaded / created / published counts per user within the given channels."""
    ch = _ch_filter(channels)

    upl = {r[0]: int(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch + [("uploaded", "=", True)]),
        sort="count_video_id", order="DESC",
    )}
    cre = {r[0]: int(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
        sort="count_video_id", order="DESC",
    )}
    pub = {r[0]: int(r[1] or 0) for r in analytics_query(
        dimensions=["uploaded_by"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, ch),
        sort="count_video_id", order="DESC",
    )}

    users = sorted(set(upl) | set(cre) | set(pub))
    user_list = [
        {
            "user":            u,
            "uploaded_count":  upl.get(u, 0),
            "created_count":   cre.get(u, 0),
            "published_count": pub.get(u, 0),
        }
        for u in users
    ]

    return {
        "channels_filter": channels or "All",
        "user_wise":       user_list,
    }


# ── 18. Most Used Source ──────────────────────────────────────────────────────

def most_used_source(start_dt: str, end_dt: str, channels: list[str] | None = None, top_n: int = 5) -> dict:
    """Most used source within the given channels, with published vs unpublished split."""
    ch = _ch_filter(channels)

    rows = analytics_query(
        dimensions=["source", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, ch),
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
        "channels_filter":  channels or "All",
        "most_used_source": source_list[0]  if source_list else None,
        "top_n":            source_list[:top_n],
        "all_sources":      source_list,
    }


# ── 19. Channel Description ───────────────────────────────────────────────────

def channel_description():
    return "Not available — no description column in the dataset"


# ══════════════════════════════════════════════════════════════════════════════
#  SECTION 2 – AMAN  (per-user KPIs, now accepting a list of users)
# ══════════════════════════════════════════════════════════════════════════════

# ── 1. Published KPIs ─────────────────────────────────────────────────────────

def get_published_kpis(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Total published videos, duration, and channel-wise breakdown.

    Args:
        users: List of usernames to filter on. None / [] means all users.
    """
    usr = _usr_filter(users)

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, usr),
    )

    channel_count = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
        sort="count_video_id",
        order="DESC",
    )

    channel_duration = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, usr),
        sort="sum_duration",
        order="DESC",
    )

    return {
        "users_filter":                    users or "All",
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

def get_created_kpis(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Total created videos, duration, and channel-wise breakdown."""
    usr = _usr_filter(users)

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt, usr),
    )

    channel_count = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="count_video_id",
        order="DESC",
    )

    channel_duration = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="sum_duration",
        order="DESC",
    )

    return {
        "users_filter":                  users or "All",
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

def get_uploaded_kpis(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Total uploaded videos, duration, and channel-wise breakdown."""
    usr = _usr_filter(users)

    overall = analytics_query(
        aggregations=[("COUNT", "video_id"), ("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, usr + [("uploaded", "=", True)]),
    )

    channel_count = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr + [("uploaded", "=", True)]),
        sort="count_video_id",
        order="DESC",
    )

    channel_duration = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "uploaded_duration")],
        filters=_created_filters(start_dt, end_dt, usr + [("uploaded", "=", True)]),
        sort="sum_uploaded_duration",
        order="DESC",
    )

    return {
        "users_filter":                   users or "All",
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

def get_publish_rate(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Publish rate = published / created * 100, overall + channel-wise."""
    usr = _usr_filter(users)

    total_pub = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
    )[0][0] or 0)

    total_cre = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
    )[0][0] or 0)

    overall_rate = _safe_div(total_pub, total_cre, scale=100)

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
        sort="count_video_id", order="DESC",
    )}

    channels = sorted(set(cre_rows) | set(pub_rows))
    channel_wise = [
        {
            "channel":      ch,
            "published":    pub_rows.get(ch, 0),
            "created":      cre_rows.get(ch, 0),
            "publish_rate": _safe_div(pub_rows.get(ch, 0), cre_rows.get(ch, 0), scale=100),
        }
        for ch in channels
    ]

    return {
        "users_filter":         users or "All",
        "overall_publish_rate": overall_rate,
        "total_published":      total_pub,
        "total_created":        total_cre,
        "channel_wise":         channel_wise,
    }


# ── 5. Unpublished Videos ──────────────────────────────────────────────────────

def get_unpublished_videos(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Unpublished = created - published, overall + channel-wise."""
    usr = _usr_filter(users)

    total_cre = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
    )[0][0] or 0)

    total_pub = float(analytics_query(
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
    )[0][0] or 0)

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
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
        "users_filter":             users or "All",
        "total_unpublished_videos": total_cre - total_pub,
        "channel_wise":             channel_wise,
    }


# ── 6. Average Publish Duration ────────────────────────────────────────────────

def get_avg_publish_duration(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Avg publish duration = published_duration / published_count, overall + channel-wise."""
    usr = _usr_filter(users)

    overall = analytics_query(
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
    )
    overall_avg = _safe_div(overall[0][0], overall[0][1])

    channel_data = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
        sort="sum_duration",
        order="DESC",
    )
    channel_wise = [
        {"channel": r[0], "avg_publish_duration": _safe_div(r[1], r[2])}
        for r in channel_data
    ]

    return {
        "users_filter":                 users or "All",
        "overall_avg_publish_duration": overall_avg,
        "channel_wise":                 channel_wise,
    }


# ── 7. Average Processed Duration ─────────────────────────────────────────────

def get_avg_processed_duration(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Avg processed duration = created_duration / created_count, overall + channel-wise."""
    usr = _usr_filter(users)

    overall = analytics_query(
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
    )
    overall_avg = _safe_div(overall[0][0], overall[0][1])

    channel_data = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration"), ("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="sum_duration",
        order="DESC",
    )
    channel_wise = [
        {"channel": r[0], "avg_processed_duration": _safe_div(r[1], r[2])}
        for r in channel_data
    ]

    return {
        "users_filter":                   users or "All",
        "overall_avg_processed_duration": overall_avg,
        "channel_wise":                   channel_wise,
    }


# ── 8. Unpublished Processed Backlog ──────────────────────────────────────────

def get_unpublished_backlog(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Unpublished backlog by channel and source, scoped to the given users."""
    usr = _usr_filter(users)

    cre_ch = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="count_video_id", order="DESC",
    )}
    pub_ch = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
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

    source_rows = analytics_query(
        dimensions=["source", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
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
        "users_filter": users or "All",
        "by_channel":   by_channel,
        "by_source":    by_source,
    }


# ── 9. Most / Least Used Channel ──────────────────────────────────────────────

def get_channel_usage(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Most and least used channel by uploaded count for the given users."""
    usr = _usr_filter(users)

    channel_data = analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr + [("uploaded", "=", True)]),
        sort="count_video_id",
        order="DESC",
    )
    channel_list = [
        {"channel": r[0], "uploaded_count": float(r[1] or 0)}
        for r in channel_data
    ]

    return {
        "users_filter":       users or "All",
        "most_used_channel":  channel_list[0]  if channel_list else None,
        "least_used_channel": channel_list[-1] if channel_list else None,
        "all_channels":       channel_list,
    }


# ── 10. Most / Least Used Publishing Platform ─────────────────────────────────

def get_platform_usage(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Most and least used platform for publishing by the given users."""
    usr = _usr_filter(users)

    rows = analytics_query(
        dimensions=["published_platform"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
        sort="count_video_id",
        order="DESC",
    )

    platform_list = [
        {"platform": r[0], "count": int(r[1] or 0)}
        for r in rows if r[0] is not None
    ]

    return {
        "users_filter":        users or "All",
        "most_used_platform":  platform_list[0]  if platform_list else None,
        "least_used_platform": platform_list[-1] if platform_list else None,
        "all_platforms":       platform_list,
    }


# ── 11. Type of Content Created ───────────────────────────────────────────────

def get_content_type_breakdown(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Breakdown of content by type for the given users."""
    usr = _usr_filter(users)

    rows = analytics_query(
        dimensions=["type", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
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
        "users_filter":   users or "All",
        "most_used_type": type_list[0] if type_list else None,
        "all_types":      type_list,
    }


# ── 12. Most Used Source ──────────────────────────────────────────────────────

def get_source_usage(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Most used source for the given users."""
    usr = _usr_filter(users)

    rows = analytics_query(
        dimensions=["source", "published"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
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
        "users_filter":     users or "All",
        "most_used_source": source_list[0] if source_list else None,
        "all_sources":      source_list,
    }


# ── 13. Channel Content Type ──────────────────────────────────────────────────

def get_channel_content_type(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Content type breakdown per channel for the given users."""
    usr = _usr_filter(users)

    rows = analytics_query(
        dimensions=["channel", "type"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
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
            key=lambda x: x["total"], reverse=True,
        )
        channel_list.append({
            "channel":   ch,
            "top_type":  types[0]["type"] if types else None,
            "all_types": types,
        })

    return {
        "users_filter": users or "All",
        "by_channel":   channel_list,
    }


# ── 14. Channel Duration Breakdown ────────────────────────────────────────────

def get_channel_duration_breakdown(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Per-channel total published duration for the given users."""
    usr = _usr_filter(users)

    rows = analytics_query(
        dimensions=["channel"],
        aggregations=[("SUM", "duration")],
        filters=_published_filters(start_dt, end_dt, usr),
        sort="sum_duration",
        order="DESC",
    )

    channel_list = [
        {"channel": r[0], "published_duration": float(r[1] or 0)}
        for r in rows
    ]

    return {
        "users_filter":             users or "All",
        "by_channel":               channel_list,
        "highest_duration_channel": channel_list[0] if channel_list else None,
    }


# ── 15. Channel Publish Ratio ─────────────────────────────────────────────────

def get_channel_publish_ratio(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Published ratio = published / created per channel for the given users."""
    usr = _usr_filter(users)

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
        sort="count_video_id", order="DESC",
    )}

    channel_list = [
        {
            "channel":         ch,
            "published_count": pub_rows.get(ch, 0),
            "created_count":   cre_rows.get(ch, 0),
            "publish_ratio":   _safe_div(pub_rows.get(ch, 0), cre_rows.get(ch, 0), scale=100),
        }
        for ch in sorted(set(cre_rows) | set(pub_rows))
    ]
    channel_list.sort(key=lambda x: x["publish_ratio"], reverse=True)

    return {
        "users_filter":          users or "All",
        "highest_ratio_channel": channel_list[0]  if channel_list else None,
        "lowest_ratio_channel":  channel_list[-1] if channel_list else None,
        "by_channel":            channel_list,
    }


# ── 16. Most Frequented Channel ───────────────────────────────────────────────

def get_most_frequented_channel(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Most frequented channel by total activity for the given users."""
    usr = _usr_filter(users)

    upl_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr + [("uploaded", "=", True)]),
        sort="count_video_id", order="DESC",
    )}

    cre_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_created_filters(start_dt, end_dt, usr),
        sort="count_video_id", order="DESC",
    )}

    pub_rows = {r[0]: float(r[1] or 0) for r in analytics_query(
        dimensions=["channel"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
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
        "users_filter":             users or "All",
        "most_frequented_channel":  channel_list[0]  if channel_list else None,
        "least_frequented_channel": channel_list[-1] if channel_list else None,
        "by_channel":               channel_list,
    }


# ── 17. Channel Publishing Breakdown ──────────────────────────────────────────

def get_channel_publishing_breakdown(start_dt: str, end_dt: str, users: list[str] | None = None) -> dict:
    """Per-channel published count and platform breakdown for the given users."""
    usr = _usr_filter(users)

    rows = analytics_query(
        dimensions=["channel", "published_platform"],
        aggregations=[("COUNT", "video_id")],
        filters=_published_filters(start_dt, end_dt, usr),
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
            "channel":         ch,
            "total_published": total,
            "top_platform":    top,
            "by_platform":     plat_counts,
        })
    channel_list.sort(key=lambda x: x["total_published"], reverse=True)

    return {
        "users_filter":            users or "All",
        "by_channel":              channel_list,
        "highest_publish_channel": channel_list[0] if channel_list else None,
    }