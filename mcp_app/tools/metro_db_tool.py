import os
import sys
import duckdb

# Dynamically resolve repo root based on current file location
_current_dir = os.path.dirname(os.path.abspath(__file__))
_repo_root = os.path.abspath(os.path.join(_current_dir, "..", ".."))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

DB_PATH = os.path.join(_repo_root, "metro_data.duckdb")


def register_tools(mcp):

    @mcp.tool()
    def metro_db_query(query: str) -> str:
        """Run read‑only **SELECT** statements on `metro_data.duckdb`.

        **Main tables:**
        | table | description | key columns |
        |-------|-------------|-------------|
        | `dim_stations` | Station information | `station_name`, `station_id`, `line_name`, `lat`, `lon` |
        | `mart_ridership_enriched` | Ridership data | `ent_station`, `ext_station`, `ent_time_period`, `day_type`, `riders`, `trip_length` |
        | `mart_entry_volume_by_station_and_period` | Entry volumes | `station_name`, `time_period`, `day_type`, `riders` |
        | `mart_exit_volume_by_station_and_period` | Exit volumes | `station_name`, `time_period`, `day_type`, `riders` |
        | `mart_trip_length_stats` | Trip statistics | `ent_station`, `ext_station`, `avg_trip_length`, `total_riders` |
        | `mart_weekday_weekend_ratio_by_station_and_daytime` | Weekday/weekend ratios | `station_name`, `time_period`, `ratio` |

        **Metro Lines:** blue, green, orange, red, silver, yellow

        **Time Periods:** AM_PEAK, PM_PEAK, OFF_PEAK, NIGHT

        **Day Types:** weekday, weekend

        **Example queries:**
        ```sql
        -- Top 10 busiest stations by entry volume
        SELECT station_name, SUM(riders) as total_entries
        FROM mart_entry_volume_by_station_and_period
        WHERE day_type = 'weekday'
        GROUP BY station_name
        ORDER BY total_entries DESC
        LIMIT 10;

        -- Average trip length by line
        SELECT s.line_name, AVG(t.avg_trip_length) as avg_trip_length
        FROM mart_trip_length_stats t
        JOIN dim_stations s ON t.ent_station = s.station_name
        GROUP BY s.line_name
        ORDER BY avg_trip_length DESC;

        -- Ridership by time period
        SELECT ent_time_period, SUM(riders) as total_riders
        FROM mart_ridership_enriched
        WHERE day_type = 'weekday'
        GROUP BY ent_time_period
        ORDER BY total_riders DESC;
        ```

        **Returns**: pipe‑delimited table with a header row. "Only SELECT" enforcement prevents data modification.
        """
        if not query.lower().strip().startswith("select"):
            return "Only SELECT queries are permitted."

        if not os.path.exists(DB_PATH):
            return f"Database file not found at: {DB_PATH}"

        try:
            with duckdb.connect(DB_PATH, read_only=True) as con:
                result = con.sql(query)
                rows = result.fetchall()
                columns = [c[0] for c in result.description]

                if not rows:
                    return "No results found."

                output = [" | ".join(columns)]
                output += [" | ".join(map(str, row)) for row in rows]
                return "\n".join(output)
        except Exception as e:
            return f"Database query failed: {e}"

    @mcp.tool()
    def describe_metro_database() -> str:
        """List every table and its columns in `metro_data.duckdb`.

        Use this helper before building SQL for `metro_db_query`. Helpful
        when you need exact spellings of table names or column names.

        **Output format**
        ```
        Table: dim_stations
          - station_name: VARCHAR
          - station_id: VARCHAR
          - line_name: VARCHAR
          - lat: DOUBLE
          - lon: DOUBLE
        ```
        """
        if not os.path.exists(DB_PATH):
            return f"Database file not found at: {DB_PATH}"

        try:
            with duckdb.connect(DB_PATH, read_only=True) as con:
                tables = con.sql("SHOW TABLES").fetchall()
                if not tables:
                    return "No tables found in the database."

                lines = []
                for (table,) in tables:
                    lines.append(f"Table: {table}")
                    for col_name, col_type, *_ in con.sql(f"DESCRIBE {table}").fetchall():
                        lines.append(f"  - {col_name}: {col_type}")
                    lines.append("")
                return "\n".join(lines).strip()
        except Exception as e:
            return f"Failed to describe database: {e}"

    @mcp.tool()
    def get_metro_quick_stats() -> str:
        """Get quick statistics about the DC Metro system.

        Returns key metrics about the metro system including:
        - Total number of stations
        - Number of metro lines
        - Busiest stations
        - Average ridership patterns
        """
        if not os.path.exists(DB_PATH):
            return f"Database file not found at: {DB_PATH}"

        try:
            with duckdb.connect(DB_PATH, read_only=True) as con:
                stats = []
                
                # Total stations
                total_stations = con.sql("SELECT COUNT(*) FROM dim_stations").fetchone()[0]
                stats.append(f"Total stations: {total_stations}")
                
                # Metro lines
                lines = con.sql("SELECT DISTINCT line_name FROM dim_stations ORDER BY line_name").fetchall()
                line_names = [line[0] for line in lines]
                stats.append(f"Metro lines: {', '.join(line_names)}")
                
                # Busiest station by entry volume
                busiest_entry = con.sql("""
                    SELECT station_name, SUM(riders) as total_entries
                    FROM mart_entry_volume_by_station_and_period
                    WHERE day_type = 'weekday'
                    GROUP BY station_name
                    ORDER BY total_entries DESC
                    LIMIT 1
                """).fetchone()
                if busiest_entry:
                    stats.append(f"Busiest station (entries): {busiest_entry[0]} ({busiest_entry[1]:,.0f} riders)")
                
                # Average weekday ridership
                avg_ridership = con.sql("""
                    SELECT AVG(riders) as avg_riders
                    FROM mart_ridership_enriched
                    WHERE day_type = 'weekday'
                """).fetchone()[0]
                stats.append(f"Average weekday ridership per trip: {avg_ridership:.0f} riders")
                
                # Peak time ridership
                peak_ridership = con.sql("""
                    SELECT ent_time_period, SUM(riders) as total_riders
                    FROM mart_ridership_enriched
                    WHERE day_type = 'weekday'
                    GROUP BY ent_time_period
                    ORDER BY total_riders DESC
                    LIMIT 1
                """).fetchone()
                if peak_ridership:
                    stats.append(f"Peak ridership time: {peak_ridership[0]} ({peak_ridership[1]:,.0f} riders)")
                
                return "\n".join(stats)
                
        except Exception as e:
            return f"Failed to get metro stats: {e}"

    @mcp.tool()
    def find_station_by_name(station_name: str) -> str:
        """Find station information by name (partial match supported).

        Args:
            station_name: Name or partial name of the station to search for

        Returns:
            Station information including name, ID, line, and coordinates
        """
        if not os.path.exists(DB_PATH):
            return f"Database file not found at: {DB_PATH}"

        try:
            with duckdb.connect(DB_PATH, read_only=True) as con:
                result = con.sql("""
                    SELECT station_name, station_id, line_name, lat, lon
                    FROM dim_stations
                    WHERE LOWER(station_name) LIKE LOWER(?)
                    ORDER BY station_name
                """, [f"%{station_name}%"]).fetchall()
                
                if not result:
                    return f"No stations found matching '{station_name}'"
                
                output = ["station_name | station_id | line_name | lat | lon"]
                for row in result:
                    output.append(" | ".join(map(str, row)))
                
                return "\n".join(output)
                
        except Exception as e:
            return f"Failed to find station: {e}"
