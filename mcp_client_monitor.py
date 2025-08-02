#!/usr/bin/env python3
"""
MCP Client Monitor for InsightBot RAG Tools
This script demonstrates how to monitor LLM tool usage in real-time.
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Dict, Any, List

# Add the project root to the path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Import MCP client utilities
from mcp_app.client import connect_to_server, call_tool, get_mcp_tools

class MCPToolMonitor:
    """Monitor for tracking MCP tool usage."""
    
    def __init__(self):
        self.usage_log = []
        self.tool_calls = 0
        self.successful_calls = 0
        self.failed_calls = 0
    
    def log_tool_call(self, tool_name: str, arguments: Dict, result: str, success: bool, error: str = None):
        """Log a tool call with details."""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "tool_name": tool_name,
            "arguments": arguments,
            "success": success,
            "result_length": len(result) if result else 0,
            "error": error
        }
        
        self.usage_log.append(log_entry)
        self.tool_calls += 1
        
        if success:
            self.successful_calls += 1
        else:
            self.failed_calls += 1
        
        # Print real-time status
        print(f"\n🔧 Tool Call: {tool_name}")
        print(f"   📊 Success: {success}")
        print(f"   📄 Result length: {log_entry['result_length']} chars")
        if error:
            print(f"   ❌ Error: {error}")
        print(f"   📈 Total calls: {self.tool_calls} (Success: {self.successful_calls}, Failed: {self.failed_calls})")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get usage statistics."""
        if not self.usage_log:
            return {}
        
        tool_counts = {}
        for entry in self.usage_log:
            tool_name = entry["tool_name"]
            tool_counts[tool_name] = tool_counts.get(tool_name, 0) + 1
        
        return {
            "total_calls": self.tool_calls,
            "successful_calls": self.successful_calls,
            "failed_calls": self.failed_calls,
            "success_rate": self.successful_calls / self.tool_calls if self.tool_calls > 0 else 0,
            "tool_breakdown": tool_counts,
            "average_result_length": sum(entry["result_length"] for entry in self.usage_log) / len(self.usage_log)
        }
    
    def save_log(self, filename: str = "mcp_tool_usage.json"):
        """Save usage log to file."""
        with open(filename, "w") as f:
            json.dump({
                "summary": self.get_statistics(),
                "detailed_log": self.usage_log
            }, f, indent=2)
        print(f"📊 Usage log saved to {filename}")

async def test_mcp_tools_with_monitoring():
    """Test MCP tools with real-time monitoring."""
    print("🔍 Testing MCP Tools with Real-time Monitoring")
    print("="*60)
    
    # Initialize monitor
    monitor = MCPToolMonitor()
    
    try:
        # Connect to MCP server
        print("🔌 Connecting to MCP server...")
        await connect_to_server("mcp_app/server.py")
        print("✅ Connected to MCP server")
        
        # Get available tools
        tools = await get_mcp_tools()
        print(f"📋 Available tools: {len(tools)}")
        for tool in tools:
            print(f"  - {tool['function']['name']}: {tool['function']['description'][:50]}...")
        
        # Test queries that should trigger different tools
        test_cases = [
            {
                "query": "What is the busiest metro station?",
                "expected_tool": "retrieve_insightbot_context",
                "description": "Should trigger RAG context retrieval"
            },
            {
                "query": "How does unemployment affect stock prices?",
                "expected_tool": "search_insightbot_knowledge",
                "description": "Should trigger detailed knowledge search"
            },
            {
                "query": "What topics does InsightBot cover?",
                "expected_tool": "get_insightbot_topics",
                "description": "Should trigger topics overview"
            },
            {
                "query": "Who was the best U.S. president?",
                "expected_tool": None,
                "description": "Should NOT trigger any RAG tools (out of scope)"
            }
        ]
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"\n🧪 Test Case {i}: {test_case['description']}")
            print(f"   Query: '{test_case['query']}'")
            print(f"   Expected tool: {test_case['expected_tool']}")
            
            # Try different tools based on the query
            tools_to_try = []
            
            if "metro" in test_case['query'].lower() or "station" in test_case['query'].lower():
                tools_to_try.append(("retrieve_insightbot_context", {"user_query": test_case['query'], "top_k": 2}))
            
            if "unemployment" in test_case['query'].lower() or "stock" in test_case['query'].lower():
                tools_to_try.append(("search_insightbot_knowledge", {"user_query": test_case['query'], "top_k": 3, "include_scores": True}))
            
            if "topic" in test_case['query'].lower() or "cover" in test_case['query'].lower():
                tools_to_try.append(("get_insightbot_topics", {}))
            
            # If no specific tool matches, try the context retrieval
            if not tools_to_try:
                tools_to_try.append(("retrieve_insightbot_context", {"user_query": test_case['query'], "top_k": 2}))
            
            for tool_name, arguments in tools_to_try:
                try:
                    print(f"   🔧 Calling tool: {tool_name}")
                    result = await call_tool(tool_name, **arguments)
                    
                    # Log successful call
                    monitor.log_tool_call(tool_name, arguments, result, True)
                    
                    # Check if this was the expected tool
                    if tool_name == test_case['expected_tool']:
                        print(f"   ✅ Expected tool called successfully")
                    else:
                        print(f"   ⚠️  Different tool called (expected: {test_case['expected_tool']})")
                    
                    print(f"   📝 Result preview: {result[:100]}...")
                    
                except Exception as e:
                    # Log failed call
                    monitor.log_tool_call(tool_name, arguments, "", False, str(e))
                    print(f"   ❌ Tool call failed: {e}")
        
        # Print final statistics
        print(f"\n📊 Final Statistics:")
        stats = monitor.get_statistics()
        for key, value in stats.items():
            if key != "tool_breakdown":
                print(f"   {key}: {value}")
        
        print(f"\n📋 Tool Breakdown:")
        for tool, count in stats.get("tool_breakdown", {}).items():
            print(f"   {tool}: {count} calls")
        
        # Save detailed log
        monitor.save_log()
        
    except Exception as e:
        print(f"❌ Error in MCP tool testing: {e}")

async def interactive_mcp_client():
    """Interactive MCP client for manual testing."""
    print("🎮 Interactive MCP Client")
    print("="*60)
    
    monitor = MCPToolMonitor()
    
    try:
        # Connect to MCP server
        print("🔌 Connecting to MCP server...")
        await connect_to_server("mcp_app/server.py")
        print("✅ Connected to MCP server")
        
        # Get available tools
        tools = await get_mcp_tools()
        print(f"📋 Available tools:")
        for i, tool in enumerate(tools, 1):
            print(f"  {i}. {tool['function']['name']}: {tool['function']['description']}")
        
        print(f"\n🎯 Enter queries to test RAG tools (type 'quit' to exit):")
        
        while True:
            try:
                query = input("\n🤖 Enter your query: ").strip()
                
                if query.lower() in ['quit', 'exit', 'q']:
                    break
                
                if not query:
                    continue
                
                print(f"🔍 Processing query: '{query}'")
                
                # Determine which tool to call based on query content
                tool_to_call = None
                arguments = {}
                
                if "topic" in query.lower() or "cover" in query.lower():
                    tool_to_call = "get_insightbot_topics"
                    arguments = {}
                elif "search" in query.lower() or "detailed" in query.lower():
                    tool_to_call = "search_insightbot_knowledge"
                    arguments = {"user_query": query, "top_k": 5, "include_scores": True}
                else:
                    tool_to_call = "retrieve_insightbot_context"
                    arguments = {"user_query": query, "top_k": 3}
                
                print(f"🔧 Calling tool: {tool_to_call}")
                
                # Call the tool
                result = await call_tool(tool_to_call, **arguments)
                
                # Log the call
                monitor.log_tool_call(tool_to_call, arguments, result, True)
                
                # Display result
                print(f"📝 Result:")
                print(f"{'='*40}")
                print(result)
                print(f"{'='*40}")
                
            except KeyboardInterrupt:
                print("\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"❌ Error: {e}")
                monitor.log_tool_call("unknown", {}, "", False, str(e))
        
        # Print final statistics
        print(f"\n📊 Session Statistics:")
        stats = monitor.get_statistics()
        for key, value in stats.items():
            if key != "tool_breakdown":
                print(f"   {key}: {value}")
        
        monitor.save_log("interactive_session.json")
        
    except Exception as e:
        print(f"❌ Error in interactive client: {e}")

async def main():
    """Main function to run different testing modes."""
    import argparse
    
    parser = argparse.ArgumentParser(description="MCP Client Monitor for InsightBot RAG Tools")
    parser.add_argument("--mode", choices=["test", "interactive"], default="test",
                       help="Testing mode: 'test' for automated tests, 'interactive' for manual testing")
    
    args = parser.parse_args()
    
    if args.mode == "test":
        await test_mcp_tools_with_monitoring()
    elif args.mode == "interactive":
        await interactive_mcp_client()
    else:
        print("❌ Invalid mode specified")

if __name__ == "__main__":
    asyncio.run(main()) 