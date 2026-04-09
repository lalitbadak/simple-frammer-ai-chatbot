# Backend processing utilities

All utilities that will be used to compute KPIs.

---

## INSTRUCTIONS

1. Read README in data_cleaner folder and follow the steps to save the database to PostgreSQL. (Once)
2. Run `uv sync` in the current directory.
3. Optional: Run `uv run analytics.py` for testing.

---

## Usage

Perform an SQL query using the given parameters and return the output.

### Args

- dimensions: A list (or string) of columns to be outputed.
- aggregations: A list(tuple) of 2-tuples of aggregations needed in the form ({agg_function}, {agg_column}).
- gp_by_timedelta: A tuple of a list(string) of intervals(year, month, week, day, hour) and the column. Eg: ("month", "created_timestamp")
- filters: A list(tuple) of 3-tuples of filters to be implemented in the form ({filter_column}, {filter_op}, {filter_value}).
- sort: Column to be sorted in some order. In case of an aggregated column, use the format {agg_function}_{agg_column}.
- order: Either "ASC" or "DESC", defaults to "ASC".
- limit: Limit the rows to this amount.
- offset: Offset rows by this amount.

### Returns

- List[tuples]: Result of the query

### Example

`>>> from analytics import analytics_query`\
`>>> analytics_query(dimensions= "channel", aggregations= ("sum","uploaded_count"), sort= "sum_uploaded_count", order= "DESC", limit= 1)`\
[(A, 2567)]\
`>>> filters = [("channel", "IN", ["A", "B", "C"])]`\
`>>> analytics_query(dimensions= ["channel", "x", "reels"], filters= filters)`\
[('A', 0, 5), ('B', 0, 0), ('C', 0, 0)]\
`>>> filters = [("uploaded_by", "=", "Neha")]`\
`>>> print(analytics_query(filters= filters, gp_by_timedelta= ("month", "created_timestamp"), aggregations= ("count","*"), limit= 5))`
[(82, datetime.datetime(2025, 3, 1, 0, 0)), (53, datetime.datetime(2025, 4, 1, 0, 0)), (14, datetime.datetime(2025, 5, 1, 0, 0)), (43, datetime.datetime(2025, 6, 1, 0, 0)), (26, datetime.datetime(2025, 7, 1, 0, 0))]\

---

## NOTES

- Table schema for all tables are given at the end of this document.
- Table *client_1* and table *user* are **not** used in the function.
- Instead, table *channel_and_user* is used. Structure the queries appropriately.
- To use COUNT(\*), pass ("count", "*") as an aggregation. Refer to this count later with the alias "total".
- To use range queries, use the filter ("{filter_column}", "BETWEEN", ["{lower_bound}", "{upper_bound}"]).

---

## Table Schema (After running data_cleaner script)

### **channel_wise_publishing_data**

- channel
- facebook
- instagram
- linkedin
- reels
- shorts
- x
- youtube
- threads
- facebook_duration
- instagram_duration
- linkedin_duration
- reels_duration
- shorts_duration
- x_duration
- youtube_duration
- threads_duration

### **client_1**

- channel
- uploaded_count
- created_count
- published_count
- uploaded_duration
- created_duration
- published_duration

### **channel_and_user**

- channel
- user_name
- uploaded_count
- created_count
- published_count
- uploaded_duration
- created_duration
- published_duration

### **input_type**

- input_type
- uploaded_count
- created_count
- published_count
- uploaded_duration
- created_duration
- published_duration

### **language**

- language
- uploaded_count
- created_count
- published_count
- uploaded_duration
- created_duration
- published_duration

### **output_type**

- output_type
- uploaded_count
- created_count
- published_count
- uploaded_duration
- created_duration
- published_duration

### **user_name**

- user_name
- uploaded_count
- created_count
- published_count
- uploaded_duration
- created_duration
- published_duration
  
### **monthly_data**

- month
- uploaded_count
- created_count
- published_count
- uploaded_duration
- created_duration
- published_duration

### **video_list_data_synthesized**

- headline
- source
- published
- team_name
- type
- uploaded_by
- video_id
- published_platform
- published_url
- lang
- channel
- duration
- created_timestamp
- published_timestamp
- uploaded_duration
- uploaded
