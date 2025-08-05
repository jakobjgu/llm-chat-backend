# tools/dummy_tools.py

from typing import Dict, Any
from .metro_tools import validate_select, with_duckdb

def register_tools(mcp):
    @mcp.tool(
        name="dummy_tool",
        description="Echo back the provided message for testing",
        parameters={
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "Any text; the tool will return it verbatim"
                }
            },
            "required": ["message"]
        }
    )
    def dummy_tool(message: str) -> str:
        """Simply echoes the incoming message."""
        return f"[dummy_tool] received: {message}"

    @mcp.tool(
        name="dummy_db_query",
        description="Validate a SELECT query and echo it back (tests DB decorators)",
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "A SQL SELECT statement to validate and echo"
                }
            },
            "required": ["query"]
        }
    )
    @with_duckdb
    @validate_select
    def dummy_db_query(con, query: str) -> str:
        """
        Tests that:
         - @validate_select rejects non-SELECT statements
         - @with_duckdb sets up the DuckDB connection correctly
        """
        return f"[dummy_db_query] Decorators OK. You ran: {query}"
