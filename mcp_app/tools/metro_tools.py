"""
Metro DB tools: DuckDB-backed functions with decorators for setup and SQL safety.
Exports:
  - register_tools(mcp): registers metro_db_query and other metro tools
  - validate_select: decorator to enforce SELECT-only queries
  - with_duckdb: decorator to ensure DB file exists and disable extensions
"""
import os
import re
import duckdb
import boto3

# Constants for S3-backed DuckDB
DB_PATH = "/tmp/metro_data.duckdb"
S3_BUCKET = "insightdatallc.com"
S3_KEY = "metro_data.duckdb"


def _ensure_db_exists():
    """Download the DuckDB file from S3 if it's not already on local disk."""
    if not os.path.exists(DB_PATH):
        boto3.client("s3").download_file(S3_BUCKET, S3_KEY, DB_PATH)


def with_duckdb(fn):
    """Decorator: ensure DB file is present, open a read-only DuckDB connection with extensions disabled."""
    def wrapper(*args, **kwargs):
        _ensure_db_exists()
        with duckdb.connect(DB_PATH, read_only=True) as con:
            # Disable auto-install & auto-load of known extensions in DuckDB 1.x
            con.execute("SET autoinstall_known_extensions = false")
            con.execute("SET autoload_known_extensions = false")
            return fn(con, *args, **kwargs)
    return wrapper


def validate_select(fn):
    """Decorator: only allow SQL queries that begin with SELECT."""
    def wrapper(con, query: str):
        if not re.match(r"(?i)^\s*select\b", query):
            return "Only SELECT queries are permitted."
        return fn(con, query)
    return wrapper


def register_tools(mcp):
    """Register metro DB tools on the given MCP server instance."""

    @mcp.tool(
        name="metro_db_query",
        description=
            "Run a SQL SELECT query against metro_data.duckdb. "
            "First use the `metro_describe` tool to explore available tables and columns. "
            "Only SELECT statements are permitted.",
        parameters={
        "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "A SQL SELECT statement (only SELECTs allowed). "
                        "The `station` column holds station names; "
                        "the `trip_time` column uses one of: ['AM Peak', 'Midday', 'PM Peak', 'Evening', 'Late Night']; "
                        "the `day_type` column uses one of: ['weekday', 'saturday', 'sunday']. "
                        "Use precise table and column names from `metro_describe` before querying."
                    )
                }
            },
            "required": ["query"]
        }
    )
    @with_duckdb
    @validate_select
    def metro_db_query(con: duckdb.DuckDBPyConnection, query: str) -> str:
        """Run the query and format results as a simple table.

        **Main tables:**
        | table | description | key columns |
        |-------|-------------|-------------|
        | `dim_stations` | Station information | `station_name`, `station_id`, `line_name`, `lat`, `lon` |
        | `mart_ridership_enriched` | Ridership data | `ent_station`, `ext_station`, `ent_time_period`, `day_type`, `riders`, `trip_length` |
        | `mart_entry_volume_by_station_and_period` | Entry volumes | `station`, `trip_time`, `day_type`, `average_entries`, `sum_entries`, `trips_from_this_station`, `average_number_of_stops_from_this_station` |
        | `mart_exit_volume_by_station_and_period` | Exit volumes | `station`, `trip_time`, `day_type`, `average_exits`, `sum_exits`, `trips_to_this_station`, `average_number_of_stops_to_this_station` |
        | `mart_trip_length_stats` | Trip statistics | `ent_time_period`, `day_type`, `avg_trip_length`, `max_trip_length` |
        | `mart_weekday_weekend_ratio_by_station_and_daytime` | Weekday/weekend ratios | `entrance_station`, `time_of_day`, `weekday_entrances`, `weekend_entrances`, `weekday_to_weekend_ratio` |
        | `mart_volume_by_station_and_period` | Entry and Exit vlumes | `station`, `day_type`, `trip_time`, `avg_station_usage`, `usage_type` |


        **Metro Lines:** blue, green, orange, red, silver, yellow
        **Time Periods:** AM Peak, PM Peak, Evening, Late Night, Midday
        **Day Types:** weekday, saturday, sunday
        **Returns**: pipe‑delimited table with a header row. "Only SELECT" enforcement prevents data modification.
        """
        try:
            result = con.sql(query)
            rows = result.fetchall()
            cols = [c[0] for c in result.description]
            if not rows:
                return "No results found."
            lines = [" | ".join(cols)]
            lines += [" | ".join(map(str, row)) for row in rows]
            return "\n".join(lines)
        except Exception as e:
            return f"Database query failed: {e}"

    
    @mcp.tool(
        name="metro_describe",
        description="List every table and its columns in metro_data.duckdb",
        parameters={
            "type": "object",
            "properties": {},
            "required": []
        }
    )
    @with_duckdb
    def metro_describe(con: duckdb.DuckDBPyConnection) -> str:
        """List every table and its columns in `metro_data.duckdb`.

        **Output format**
        ```
        Table: dim_stations
          - station_name: VARCHAR
          - station_id: VARCHAR
          ...
        ```
        """
        try:
            tables = con.sql("SHOW TABLES").fetchall()
            if not tables:
                return "No tables found in the database."
            lines = []
            for (table,) in tables:
                lines.append(f"Table: {table}")
                cols = con.sql(f"DESCRIBE {table}").fetchall()
                for col_name, col_type, *_ in cols:
                    lines.append(f"  - {col_name}: {col_type}")
                lines.append("")
            return "\n".join(lines).strip()
        except Exception as e:
            return f"Failed to describe database: {e}"

    @mcp.tool(
        name="metro_quick_stats",
        description="Get quick statistics about the DC Metro system from metro_data.duckdb",
        parameters={
            "type": "object",
            "properties": {},
            "required": []
        }
    )
    @with_duckdb
    def metro_quick_stats(con: duckdb.DuckDBPyConnection) -> str:
        """Get key metrics:
        - Total number of stations
        - Available metro lines
        - Busiest station by weekday entries
        - Average weekday ridership per trip
        - Peak ridership time period per day_type
        """
        try:
            # Total stations
            total_stations = con.sql("SELECT COUNT(*) FROM dim_stations").fetchone()[0]
            
            # Metro lines
            lines = [row[0] for row in con.sql(
                "SELECT DISTINCT line_name FROM dim_stations ORDER BY line_name"
            ).fetchall()]
            
            # Busiest station by entry volume on weekdays
            busiest = con.sql(
                """
                SELECT station, SUM(sum_entries) AS total_entries
                FROM mart_entry_volume_by_station_and_period
                WHERE day_type = 'weekday'
                GROUP BY station
                ORDER BY total_entries DESC
                LIMIT 1
                """
            ).fetchone() or (None, None)
            
            # Average weekday ridership per trip
            avg_ridership = con.sql(
                "SELECT AVG(riders) FROM mart_ridership_enriched WHERE day_type = 'weekday'"
            ).fetchone()[0]
           
           # Peak time period per weekday
            peak_rows = con.sql(
                """
                SELECT
                    day_type,
                    ent_time_period,
                    total_riders
                FROM (
                    SELECT
                        day_type,
                        ent_time_period,
                        SUM(riders) AS total_riders,
                        ROW_NUMBER() OVER (
                        PARTITION BY day_type
                        ORDER BY SUM(riders) DESC
                        ) AS rn
                    FROM mart_ridership_enriched
                    GROUP BY day_type, ent_time_period
                    ) AS ranked
                WHERE rn = 1
                ORDER BY day_type
                """
            ).fetchall() or (None, None)
            parts = []
            parts.append(f"Total stations: {total_stations}")
            parts.append(f"Metro lines: {', '.join(lines)}")
            if busiest[0]:
                parts.append(f"Busiest station (weekday entries): {busiest[0]} ({busiest[1]:,.0f} riders)")
            parts.append(f"Average weekday ridership per trip: {avg_ridership:.0f} riders")
            for day_type, period, riders in peak_rows:
                parts.append(f"Peak ridership time for {day_type}: {period} ({riders:,.0f} riders)")
            return "\n".join(parts)
        except Exception as e:
            return f"Failed to get metro stats: {e}"

    # Find station by name tool: supports partial match
    @mcp.tool(
        name="metro_find_station_by_name",
        description="Find station information by name (partial match supported) from metro_data.duckdb",
        parameters={
            "type": "object",
            "properties": {
                "station_name": {
                    "type": "string",
                    "description": "Name or partial name of the station to search for"
                }
            },
            "required": ["station_name"]
        }
    )
    @with_duckdb
    def metro_find_station_by_name(con: duckdb.DuckDBPyConnection, station_name: str) -> str:
        """Retrieve station details for a given (partial) name."""
        try:
            rows = con.sql(
                """
                SELECT station_name, station_id, line_name, lat, lon
                FROM dim_stations
                WHERE LOWER(station_name) LIKE LOWER(?)
                ORDER BY station_name
                """, [f"%{station_name}%"]
            ).fetchall()
            if not rows:
                return f"No stations found matching '{station_name}'"
            header = "station_name | station_id | line_name | lat | lon"
            lines = [header] + [" | ".join(map(str, r)) for r in rows]
            return "".join(lines)
        except Exception as e:
            return f"Failed to find station: {e}"

__all__ = [
    'register_tools',
    'validate_select',
    'with_duckdb'
]
