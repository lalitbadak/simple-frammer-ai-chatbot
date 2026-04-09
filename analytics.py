import psycopg2
import re
from contextlib import contextmanager
from dotenv import load_dotenv
import os
from typing import Literal

# Import column map from schemas
from schemas import COLUMN_MAP, COMMON_COLUMNS



# Load environment variables
load_dotenv()


# Helper function for connection generation
@contextmanager
def get_connection():
    conn = psycopg2.connect(
        database=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host= os.environ["DB_HOST"],
        port= os.environ["DB_PORT"]
    )
    try:
        yield conn
    finally:
        conn.close()





def analytics_query(
    dimensions: list[str] | str | None = [],
    aggregations: list[tuple[str, str]] | tuple[str,str] | None= [],
    gp_by_time: list[tuple[str, str, Literal["extract", "trunc"]]] | tuple[str, str, Literal["extract", "trunc"]] | None = None,
    filters: list[tuple[str, str, list[str]]] | tuple[str, str, list[str]] | list[tuple[str, str, str]] | tuple[str, str, str] | None = [],
    sort: str | None = None,
    order: Literal["ASC","DESC"] = "ASC",
    custom_select: list[str] | None = None,
    limit: int | None = None,
    offset: int | None =None
) -> list[tuple]:
    """
    Perform an SQL query using the given parameters and return the output.

    Args:
        dimensions : A list(string) of columns to be outputed.
        aggregations :
            A list(tuple) of 
                1) 2-tuples of aggregations needed in the form ({agg_function}, {agg_column}).
                2) dictionary of the form {"func": {agg_function}, "col": {agg_column}, "distinct" = True/False, "filter" = ({filter_column}, {filter_op}, {filter_value})}
        gp_by_time: 
            1) A 2-tuple including the time period to truncate it to and the column. Eg: ('month', 'created_timestamp'). EXTRACT is used.
            2) A 3-tuple including the time period to truncate it to and the column, and one of "extract" or "trunc".
        custom_select: Any string to run a custom select query. SUM(CASE WHEN published = "Yes" THEN 1 ELSE 0)
        filters : A list(tuple) of 3-tuples of filters to be implemented in the form ({filter_column}, {filter_op}, {filter_value}).
        sort : Column to be sorted in some order. In case of an aggregated column, use the format {agg_function}_{agg_column}.
        order : Either ASC or DESC, defaults to ASC.
        limit : Limit the rows to this amount.
        offset : Offset rows by this amount.

    Returns:
        List[tuples]: Result of the query

    Example:
        >>>analytics_query(dimensions= "channel", aggregations= ("sum","uploaded_count"), sort= "sum_uploaded_count", order= "DESC", limit= 1) 
        [(A, 2567)]   
    """

    # Convert everything to list so single element queries can be handled
    if dimensions and not isinstance(dimensions, list): dimensions= [dimensions]
    if aggregations and not isinstance(aggregations, list): aggregations= [aggregations]
    if filters and not isinstance(filters, list): filters= [filters]
    if custom_select and not isinstance(custom_select, list): custom_select = [custom_select]
    if gp_by_time and not isinstance(gp_by_time, list): gp_by_time = [gp_by_time] 
    


    query = "SELECT "
    params = []

    select_parts = []

    # Dimensions
    if dimensions:
        select_parts.extend(dimensions)

    # Aggregations
    if aggregations:
        for agg in aggregations:
            if isinstance(agg, tuple):
                agg, col = agg
                if col == "*":
                    alias = "total"
                    select_parts.append(f"{agg.upper()}(*) AS {alias}")
                else:
                    alias = f"{agg.lower()}_{col}"
                    select_parts.append(f"{agg.upper()}({col}) AS {alias}")
            else:
                part = ""
                part += f"{agg["func"].upper()}("
                if "distinct" in agg and agg["distinct"]:
                    part += "DISTINCT "
                part += f"{agg["col"]})"
                if "filter" in agg:
                    f = agg["filter"]
                    part += f" FILTER (WHERE {f[0]} {f[1]} '{f[2]}')"
                part +=  f" AS {agg["func"].lower()}_{agg["col"]}"
                select_parts.append(part)

    if gp_by_time:
        for gp in gp_by_time:
            if len(gp) == 2 or gp[-1].lower() == "extract":
                select_parts.append(f"EXTRACT({gp[0].upper()} FROM {gp[1]}) AS {gp[0].lower()}")
            else:
                select_parts.append(f"DATE_TRUNC('{gp[0].lower()}',{gp[1]}) AS {gp[0].lower()}")

    if custom_select:
        select_parts.extend(custom_select)

    query += ", ".join(select_parts)


    all_colums = []
    if dimensions: all_colums.extend(dimensions)
    if aggregations: all_colums.extend([agg[1] if isinstance(agg, tuple) else agg["col"] for agg in aggregations])
    if filters: all_colums.extend([f[0] for f in filters])
    if custom_select: all_colums.extend(custom_select)
    if sort: all_colums.append(sort)
    if gp_by_time: all_colums.extend([gp[1] for gp in gp_by_time])



    # Search up unique table names robustly ignoring sql functions
    table_names = []
    for col_str in all_colums:
        words = set(re.findall(r'\b[a-zA-Z_]\w*\b', str(col_str)))
        for word in words:
            if word in COLUMN_MAP and word not in COMMON_COLUMNS:
                table_names.append(COLUMN_MAP[word])

    resolved_table = list(set(table_names))

    #If none, it is the table channel_and_user
    if not resolved_table:
        resolved_table = ["channel_and_user"]


    query += f" FROM {resolved_table[0]}"

    # Filters
    if filters:
        conditions = []
        for col, op, val in filters:

            if op.upper() == "IN":
                placeholders = ", ".join(["%s"] * len(val))
                conditions.append(f"{col} IN ({placeholders})")
                params.extend(val)

            elif op.upper() in ("IS NULL", "IS NOT NULL"):
                conditions.append(f"{col} {op}")
            
            elif op.upper() == "BETWEEN":
                conditions.append(f"{col} BETWEEN %s AND %s")
                params.extend(val)

            else:
                conditions.append(f"{col} {op} %s")
                params.append(val)

        query += " WHERE " + " AND ".join(conditions)

    gp_by_added = False
    aliases = []
    if custom_select:
        aliases = [select.split()[-1].strip().lower() for select in custom_select if "as" in select.lower() and "extract" in select.lower()]
        if aliases:
            query += " GROUP BY " + ", ".join(aliases)
            gp_by_added = True

    # Group by
    if dimensions and (aggregations or custom_select):
        if gp_by_added:
            query += ",  " + ", ".join(dimensions) 
        else:
            query += " GROUP BY " + ", ".join(dimensions)
            gp_by_added = True
        

    # Group by Time delta
    if gp_by_time:
        if gp_by_added:
            query += ", "
        else:
            query += " GROUP BY "
            gp_by_added = True
        
        query += ", ".join([gp[0] for gp in gp_by_time])
        query += f" ORDER BY " + ", ".join([gp[0] for gp in gp_by_time])
    elif sort:
        query += f" ORDER BY {sort} {order}"

    # Pagination
    if limit:
        query += " LIMIT %s"
        params.append(limit)

    if offset:
        query += " OFFSET %s"
        params.append(offset)


    # Query execution
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        data = cursor.fetchall()

    return data



#Example output
if __name__ == "__main__":
    filters = [
        (
            "uploaded_by",
            "=",
            "Neha"
        ),
        (
            "created_timestamp",
            "BETWEEN",
            ["19/02/2025 00:00:00", "19/03/2025 00:00:00"]
        )
    ]
    print(analytics_query(filters= filters, gp_by_time= ("week", "created_timestamp"), aggregations= [("count","*"),("avg", "duration")]))

