#Dict that maps columns to their tables
COLUMN_MAP ={
    # table: channel_and_user
    "user_name": "channel_and_user",


    # Table: input_type
    "input_type": "input_type",


    # Table: language
    "language": "language",


    # Table: monthly_data
    "month": "monthly_data",


    # Table: output_type
    "output_type": "output_type",


    # Table: channel_wise_publishing_data
    "reels":"channel_wise_publishing_data",
    "facebook":"channel_wise_publishing_data",
    "instagram":"channel_wise_publishing_data",
    "linkedin":"channel_wise_publishing_data",
    "shorts":"channel_wise_publishing_data",
    "x":"channel_wise_publishing_data",
    "youtube":"channel_wise_publishing_data",
    "threads":"channel_wise_publishing_data",

    "reels_duration":"channel_wise_publishing_data",
    "facebook_duration":"channel_wise_publishing_data",
    "instagram_duration":"channel_wise_publishing_data",
    "linkedin_duration":"channel_wise_publishing_data",
    "shorts_duration":"channel_wise_publishing_data",
    "x_duration": "channel_wise_publishing_data",
    "youtube_duration": "channel_wise_publishing_data",
    "threads_duration": "channel_wise_publishing_data",


    # Table: video_list_data_synthesized
    "headline": "video_list_data_synthesized",
    "source": "video_list_data_synthesized",
    "published": "video_list_data_synthesized",
    "team_name": "video_list_data_synthesized",
    "type": "video_list_data_synthesized",
    "uploaded_by": "video_list_data_synthesized",
    "video_id": "video_list_data_synthesized",
    "published_platform": "video_list_data_synthesized",
    "published_url": "video_list_data_synthesized",
    "lang": "video_list_data_synthesized",
    "duration": "video_list_data_synthesized",
    "uploaded": "video_list_data_synthesized",
    "uploaded_duration": "video_list_data_synthesized",
    "created_timestamp": "video_list_data_synthesized",
    "published_timestamp": "video_list_data_synthesized"
}

# Common columns that appear in more than one table - cannot be used to uniquely identify a table
COMMON_COLUMNS = ["uploaded_count",
    "created_count",
    "published_count",
    "uploaded_duration",
    "created_duration",
    "published_duration",
    "channel"]
