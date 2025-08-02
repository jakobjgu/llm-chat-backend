#!/usr/bin/env python3
"""
Test script for Metro Database Tools
This script tests the metro database functionality for InsightBot.
"""

import os
import sys
import json
from typing import Dict, Any

# Add the project root to the path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

def test_metro_db_tools():
    """Test the metro database tools directly."""
    print("="*60)
    print("TESTING METRO DATABASE TOOLS")
    print("="*60)
    
    try:
        from mcp_app.tools.metro_db_tool import register_tools
        
        # Create a mock MCP server for testing
        class MockMCPServer:
            def __init__(self):
                self.tools = []
            
            def tool(self):
                def decorator(func):
                    self.tools.append({
                        "name": func.__name__,
                        "description": func.__doc__ or "",
                        "function": func
                    })
                    return func
                return decorator
        
        # Test tool registration
        mock_server = MockMCPServer()
        register_tools(mock_server)
        
        print(f"✅ Registered {len(mock_server.tools)} metro database tools:")
        for tool in mock_server.tools:
            print(f"  - {tool['name']}: {tool['description'][:50]}...")
        
        # Test each tool
        test_cases = [
            {
                "name": "metro_db_query",
                "function": "metro_db_query",
                "args": {
                    "query": "SELECT COUNT(*) as total_stations FROM dim_stations"
                },
                "description": "Count total stations"
            },
            {
                "name": "describe_metro_database",
                "function": "describe_metro_database",
                "args": {},
                "description": "Describe database structure"
            },
            {
                "name": "get_metro_quick_stats",
                "function": "get_metro_quick_stats",
                "args": {},
                "description": "Get quick metro statistics"
            },
            {
                "name": "find_station_by_name",
                "function": "find_station_by_name",
                "args": {"station_name": "Union"},
                "description": "Find Union Station"
            }
        ]
        
        for test_case in test_cases:
            print(f"\n🧪 Testing: {test_case['description']}")
            
            # Find the tool function
            tool_function = None
            for tool in mock_server.tools:
                if tool['name'] == test_case['function']:
                    tool_function = tool['function']
                    break
            
            if tool_function:
                try:
                    result = tool_function(**test_case['args'])
                    print(f"✅ Success! Result length: {len(result)} characters")
                    print(f"📝 Preview: {result[:200]}...")
                except Exception as e:
                    print(f"❌ Error testing {test_case['name']}: {e}")
            else:
                print(f"❌ Tool {test_case['function']} not found")
                
    except Exception as e:
        print(f"❌ Error testing metro database tools: {e}")

def test_lambda_metro_handler():
    """Test the Lambda metro database handler."""
    print("\n" + "="*60)
    print("TESTING LAMBDA METRO DATABASE HANDLER")
    print("="*60)
    
    try:
        from lambda_mcp_handler import handle_metro_db_query, handle_metro_quick_stats, handle_find_station
        
        # Test cases
        test_cases = [
            {
                "name": "Count stations",
                "function": handle_metro_db_query,
                "args": ["SELECT COUNT(*) as total_stations FROM dim_stations"],
                "description": "Count total stations"
            },
            {
                "name": "Get quick stats",
                "function": handle_metro_quick_stats,
                "args": [],
                "description": "Get metro quick statistics"
            },
            {
                "name": "Find station",
                "function": handle_find_station,
                "args": ["Union"],
                "description": "Find Union Station"
            }
        ]
        
        for test_case in test_cases:
            print(f"\n🧪 Testing: {test_case['description']}")
            
            try:
                if test_case['args']:
                    result = test_case['function'](*test_case['args'])
                else:
                    result = test_case['function']()
                
                print(f"✅ Success! Result length: {len(result)} characters")
                print(f"📝 Preview: {result[:200]}...")
                
            except Exception as e:
                print(f"❌ Error testing {test_case['name']}: {e}")
                
    except Exception as e:
        print(f"❌ Error testing Lambda metro handler: {e}")

def test_metro_db_queries():
    """Test specific metro database queries."""
    print("\n" + "="*60)
    print("TESTING METRO DATABASE QUERIES")
    print("="*60)
    
    try:
        import duckdb
        
        DB_PATH = "metro_data.duckdb"
        
        if not os.path.exists(DB_PATH):
            print(f"❌ Metro database file not found at: {DB_PATH}")
            return
        
        with duckdb.connect(DB_PATH, read_only=True) as con:
            # Test queries
            test_queries = [
                {
                    "name": "Total stations",
                    "query": "SELECT COUNT(*) as total_stations FROM dim_stations",
                    "expected": "Should return total number of stations"
                },
                {
                    "name": "Metro lines",
                    "query": "SELECT DISTINCT line_name FROM dim_stations ORDER BY line_name",
                    "expected": "Should return all metro line names"
                },
                {
                    "name": "Busiest stations",
                    "query": """
                        SELECT station_name, SUM(riders) as total_entries
                        FROM mart_entry_volume_by_station_and_period
                        WHERE day_type = 'weekday'
                        GROUP BY station_name
                        ORDER BY total_entries DESC
                        LIMIT 5
                    """,
                    "expected": "Should return top 5 busiest stations"
                },
                {
                    "name": "Average ridership",
                    "query": """
                        SELECT AVG(riders) as avg_riders
                        FROM mart_ridership_enriched
                        WHERE day_type = 'weekday'
                    """,
                    "expected": "Should return average weekday ridership"
                }
            ]
            
            for test_query in test_queries:
                print(f"\n🔍 Testing: {test_query['name']}")
                print(f"📋 Expected: {test_query['expected']}")
                
                try:
                    result = con.sql(test_query['query'])
                    rows = result.fetchall()
                    columns = [c[0] for c in result.description]
                    
                    print(f"✅ Success! Found {len(rows)} rows")
                    print(f"📊 Columns: {', '.join(columns)}")
                    
                    if rows:
                        print(f"📝 First row: {rows[0]}")
                    
                except Exception as e:
                    print(f"❌ Query failed: {e}")
                    
    except Exception as e:
        print(f"❌ Error testing metro database queries: {e}")

def test_metro_integration():
    """Test metro database integration with MCP tools."""
    print("\n" + "="*60)
    print("TESTING METRO DATABASE INTEGRATION")
    print("="*60)
    
    try:
        # Test that metro data can be accessed
        import duckdb
        
        DB_PATH = "metro_data.duckdb"
        
        if not os.path.exists(DB_PATH):
            print(f"❌ Metro database file not found at: {DB_PATH}")
            return
        
        with duckdb.connect(DB_PATH, read_only=True) as con:
            # Test basic connectivity
            total_stations = con.sql("SELECT COUNT(*) FROM dim_stations").fetchone()[0]
            print(f"✅ Database accessible: {total_stations} stations found")
            
            # Test table structure
            tables = con.sql("SHOW TABLES").fetchall()
            print(f"✅ Found {len(tables)} tables:")
            for (table,) in tables:
                print(f"  - {table}")
            
            # Test sample data
            sample_stations = con.sql("SELECT station_name, line_name FROM dim_stations LIMIT 3").fetchall()
            print(f"✅ Sample stations:")
            for station in sample_stations:
                print(f"  - {station[0]} ({station[1]} line)")
                
    except Exception as e:
        print(f"❌ Error testing metro integration: {e}")

def main():
    """Run all metro database tests."""
    print("🚇 Metro Database Tools Test Suite")
    print("="*60)
    
    # Run tests
    test_metro_db_tools()
    test_lambda_metro_handler()
    test_metro_db_queries()
    test_metro_integration()
    
    print("\n" + "="*60)
    print("✅ Metro database testing completed!")
    print("="*60)

if __name__ == "__main__":
    main() 