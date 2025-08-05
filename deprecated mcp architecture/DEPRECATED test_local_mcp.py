#!/usr/bin/env python3
"""
Local testing script for InsightBot MCP RAG functionality.
This script demonstrates how to test the MCP tools locally and monitor LLM tool usage.
"""

import os
import sys
import asyncio
import json
from typing import Dict, Any, List
from datetime import datetime

# Add the project root to the path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Import our utilities
from utils.rag_search import get_rag_context, retrieve_relevant_chunks

def test_direct_rag():
    """Test RAG functionality directly without MCP."""
    print("="*60)
    print("TESTING DIRECT RAG FUNCTIONALITY")
    print("="*60)
    
    test_queries = [
        "What is the busiest metro station?",
        "How does unemployment affect stock prices?",
        "Tell me about the DC Metro project",
        "What are the economic indicators used in forecasting?"
    ]
    
    for query in test_queries:
        print(f"\n🔍 Testing query: '{query}'")
        try:
            # Test direct context retrieval
            context = get_rag_context(query, top_k=2)
            print(f"📄 Context length: {len(context)} characters")
            if context.strip():
                print("📝 Context preview:", context[:200] + "..." if len(context) > 200 else context)
            else:
                print("❌ No context found")
            
            # Test detailed search
            chunks = retrieve_relevant_chunks(query, top_k=3)
            print(f"📊 Found {len(chunks)} chunks:")
            for i, (source, chunk, score) in enumerate(chunks):
                print(f"  {i+1}. {source} (score: {score:.4f})")
                print(f"     Preview: {chunk[:100]}...")
                
        except Exception as e:
            print(f"❌ Error testing query '{query}': {e}")

def test_mcp_server():
    """Test the MCP server locally."""
    print("\n" + "="*60)
    print("TESTING MCP SERVER")
    print("="*60)
    
    try:
        from mcp_app.tools.insightbot_rag_tool import register_tools as register_rag_tools
        from mcp_app.tools.metro_db_tool import register_tools as register_metro_tools
        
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
        register_rag_tools(mock_server)
        register_metro_tools(mock_server)
        
        print(f"✅ Registered {len(mock_server.tools)} tools:")
        for tool in mock_server.tools:
            print(f"  - {tool['name']}: {tool['description'][:50]}...")
        
        # Test each tool
        test_query = "What is the busiest metro station?"
        print(f"\n🧪 Testing tools with query: '{test_query}'")
        
        for tool in mock_server.tools:
            print(f"\n🔧 Testing tool: {tool['name']}")
            try:
                if tool['name'] == 'retrieve_insightbot_context':
                    result = tool['function'](test_query, top_k=2)
                elif tool['name'] == 'search_insightbot_knowledge':
                    result = tool['function'](test_query, top_k=3, include_scores=True)
                elif tool['name'] == 'get_insightbot_topics':
                    result = tool['function']()
                elif tool['name'] == 'metro_db_query':
                    result = tool['function']("SELECT COUNT(*) as total_stations FROM dim_stations")
                elif tool['name'] == 'describe_metro_database':
                    result = tool['function']()
                elif tool['name'] == 'get_metro_quick_stats':
                    result = tool['function']()
                elif tool['name'] == 'find_station_by_name':
                    result = tool['function']("Union")
                else:
                    continue
                
                print(f"✅ Success! Result length: {len(result)} characters")
                print(f"📝 Preview: {result[:200]}...")
                
            except Exception as e:
                print(f"❌ Error testing {tool['name']}: {e}")
                
    except Exception as e:
        print(f"❌ Error testing MCP server: {e}")

def test_lambda_mcp_handler():
    """Test the Lambda MCP handler locally."""
    print("\n" + "="*60)
    print("TESTING LAMBDA MCP HANDLER")
    print("="*60)
    
    try:
        from lambda_mcp_handler import handle_mcp_request
        
        # Test cases
        test_cases = [
            {
                "name": "List tools",
                "body": {
                    "jsonrpc": "2.0",
                    "id": "test-1",
                    "method": "tools/list",
                    "params": {}
                }
            },
            {
                "name": "Retrieve context",
                "body": {
                    "jsonrpc": "2.0",
                    "id": "test-2",
                    "method": "tools/call",
                    "params": {
                        "name": "retrieve_insightbot_context",
                        "arguments": {
                            "user_query": "What is the busiest metro station?",
                            "top_k": 2
                        }
                    }
                }
            },
            {
                "name": "Metro DB query",
                "body": {
                    "jsonrpc": "2.0",
                    "id": "test-3",
                    "method": "tools/call",
                    "params": {
                        "name": "metro_db_query",
                        "arguments": {
                            "query": "SELECT COUNT(*) as total_stations FROM dim_stations"
                        }
                    }
                }
            },
            {
                "name": "Get metro stats",
                "body": {
                    "jsonrpc": "2.0",
                    "id": "test-4",
                    "method": "tools/call",
                    "params": {
                        "name": "get_metro_quick_stats",
                        "arguments": {}
                    }
                }
            }
        ]
        
        for test_case in test_cases:
            print(f"\n🧪 Testing: {test_case['name']}")
            
            mock_event = {
                "body": json.dumps(test_case["body"]),
                "headers": {
                    "X-Forwarded-For": "127.0.0.1"
                }
            }
            
            # Test the handler
            response = handle_mcp_request(mock_event)
            print(f"Response status: {response['statusCode']}")
            
            if response['statusCode'] == 200:
                body = json.loads(response['body'])
                print("Success! Response contains:", list(body.keys()))
            else:
                print("Error response:", response['body'])
                
    except Exception as e:
        print(f"❌ Error testing Lambda MCP handler: {e}")

def test_llm_with_rag_tools():
    """Test LLM integration with RAG tools to monitor tool usage."""
    print("\n" + "="*60)
    print("TESTING LLM WITH RAG TOOLS")
    print("="*60)
    
    try:
        from openai import OpenAI
        import os
        
        # Initialize OpenAI client
        client = OpenAI(api_key=os.getenv("OPENAI_INSIGHTBOT_API_KEY"))
        
        # Test queries that should trigger RAG tool usage
        test_queries = [
            "What is the busiest metro station?",
            "How does unemployment affect the S&P 500?",
            "Tell me about the DC Metro project",
            "What economic indicators are used in stock forecasting?",
            "Who was the best U.S. president?"  # This should NOT trigger RAG
        ]
        
        for query in test_queries:
            print(f"\n🤖 Testing LLM with query: '{query}'")
            
            # Create messages with RAG context
            rag_context = get_rag_context(query, top_k=3)
            
            messages = [
                {
                    "role": "system",
                    "content": """You are InsightBot, a helpful assistant designed to answer questions about:
                    - The DC Metro Graph project (traffic patterns, ridership data, station details)
                    - The Stock Index Forecasting project (economic indicators, modeling choices)
                    - Related Insight Data LLC work
                    
                    If a user asks about unrelated topics, politely decline and redirect them to supported areas.
                    
                    You have access to RAG context that will be provided. Use it to give accurate, detailed answers."""
                },
                {
                    "role": "user",
                    "content": f"Here is some background context from prior work:\n\n{rag_context}" if rag_context.strip() else "No relevant context available."
                },
                {
                    "role": "user",
                    "content": query
                }
            ]
            
            # Track tool usage
            tool_usage = {
                "query": query,
                "timestamp": datetime.now().isoformat(),
                "rag_context_provided": bool(rag_context.strip()),
                "rag_context_length": len(rag_context),
                "rag_chunks_retrieved": len(retrieve_relevant_chunks(query, top_k=3))
            }
            
            try:
                # Generate response
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=messages,
                    temperature=0.7,
                    max_tokens=300
                )
                
                assistant_reply = response.choices[0].message.content
                tool_usage["llm_response"] = assistant_reply
                tool_usage["response_length"] = len(assistant_reply)
                
                # Analyze if RAG was useful
                if rag_context.strip():
                    print(f"✅ RAG context provided ({tool_usage['rag_context_length']} chars)")
                    print(f"📊 Retrieved {tool_usage['rag_chunks_retrieved']} chunks")
                    print(f"🤖 LLM response: {assistant_reply[:200]}...")
                else:
                    print(f"❌ No RAG context found")
                    print(f"🤖 LLM response: {assistant_reply[:200]}...")
                
                # Save tool usage log
                with open("tool_usage_log.jsonl", "a") as f:
                    f.write(json.dumps(tool_usage) + "\n")
                
            except Exception as e:
                print(f"❌ Error generating LLM response: {e}")
                
    except Exception as e:
        print(f"❌ Error testing LLM with RAG tools: {e}")

def test_metro_database_tools():
    """Test metro database tools specifically."""
    print("\n" + "="*60)
    print("TESTING METRO DATABASE TOOLS")
    print("="*60)
    
    try:
        import duckdb
        
        DB_PATH = "metro_data.duckdb"
        
        if not os.path.exists(DB_PATH):
            print(f"❌ Metro database file not found at: {DB_PATH}")
            return
        
        with duckdb.connect(DB_PATH, read_only=True) as con:
            # Test basic queries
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
        print(f"❌ Error testing metro database tools: {e}")

def analyze_tool_usage():
    """Analyze tool usage patterns from the log."""
    print("\n" + "="*60)
    print("ANALYZING TOOL USAGE PATTERNS")
    print("="*60)
    
    try:
        if not os.path.exists("tool_usage_log.jsonl"):
            print("❌ No tool usage log found. Run LLM tests first.")
            return
        
        with open("tool_usage_log.jsonl", "r") as f:
            logs = [json.loads(line) for line in f if line.strip()]
        
        if not logs:
            print("❌ No logs found in tool usage log.")
            return
        
        print(f"📊 Analyzing {len(logs)} log entries:")
        
        # Calculate statistics
        total_queries = len(logs)
        queries_with_rag = sum(1 for log in logs if log.get("rag_context_provided", False))
        avg_context_length = sum(log.get("rag_context_length", 0) for log in logs) / total_queries
        avg_chunks_retrieved = sum(log.get("rag_chunks_retrieved", 0) for log in logs) / total_queries
        avg_response_length = sum(log.get("response_length", 0) for log in logs) / total_queries
        
        print(f"📈 Total queries: {total_queries}")
        print(f"🔍 Queries with RAG context: {queries_with_rag} ({queries_with_rag/total_queries*100:.1f}%)")
        print(f"📄 Average context length: {avg_context_length:.0f} characters")
        print(f"📊 Average chunks retrieved: {avg_chunks_retrieved:.1f}")
        print(f"💬 Average response length: {avg_response_length:.0f} characters")
        
        # Show examples
        print(f"\n📝 Example queries with RAG:")
        rag_examples = [log for log in logs if log.get("rag_context_provided", False)][:3]
        for i, example in enumerate(rag_examples, 1):
            print(f"  {i}. '{example['query']}' -> {example['rag_chunks_retrieved']} chunks")
        
        print(f"\n📝 Example queries without RAG:")
        no_rag_examples = [log for log in logs if not log.get("rag_context_provided", False)][:3]
        for i, example in enumerate(no_rag_examples, 1):
            print(f"  {i}. '{example['query']}'")
        
    except Exception as e:
        print(f"❌ Error analyzing tool usage: {e}")

def main():
    """Run all local tests."""
    print("🧪 InsightBot MCP RAG Local Testing Suite")
    print("="*60)
    
    # Clear previous log
    if os.path.exists("tool_usage_log.jsonl"):
        os.remove("tool_usage_log.jsonl")
    
    # Run tests
    test_direct_rag()
    test_mcp_server()
    test_lambda_mcp_handler()
    test_llm_with_rag_tools()
    test_metro_database_tools()
    analyze_tool_usage()
    
    print("\n" + "="*60)
    print("✅ Local testing completed!")
    print("📊 Check tool_usage_log.jsonl for detailed usage patterns")
    print("="*60)

if __name__ == "__main__":
    import json
    main() 