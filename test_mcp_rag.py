#!/usr/bin/env python3
"""
Test script for InsightBot MCP RAG functionality.
This script tests the RAG search utilities and MCP tool integration.
"""

import os
import sys
import asyncio
from typing import Dict, Any

# Add the project root to the path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from utils.rag_search import get_rag_context, retrieve_relevant_chunks

def test_rag_search():
    """Test the RAG search functionality directly."""
    print("Testing RAG search functionality...")
    
    # Test queries
    test_queries = [
        "What is the busiest metro station?",
        "How does unemployment affect stock prices?",
        "Tell me about the DC Metro project",
        "What are the economic indicators used in forecasting?"
    ]
    
    for query in test_queries:
        print(f"\n--- Testing query: '{query}' ---")
        try:
            # Test direct RAG context retrieval
            context = get_rag_context(query, top_k=2)
            print(f"Context length: {len(context)} characters")
            if context.strip():
                print("Context preview:", context[:200] + "..." if len(context) > 200 else context)
            else:
                print("No context found")
            
            # Test detailed search
            chunks = retrieve_relevant_chunks(query, top_k=3)
            print(f"Found {len(chunks)} chunks")
            for i, (source, chunk, score) in enumerate(chunks):
                print(f"  {i+1}. {source} (score: {score:.4f})")
                print(f"     Preview: {chunk[:100]}...")
                
        except Exception as e:
            print(f"Error testing query '{query}': {e}")

def test_mcp_tool_integration():
    """Test the MCP tool integration."""
    print("\n" + "="*50)
    print("Testing MCP tool integration...")
    
    try:
        from mcp_app.tools.insightbot_rag_tool import register_tools
        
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
        
        print(f"Registered {len(mock_server.tools)} tools:")
        for tool in mock_server.tools:
            print(f"  - {tool['name']}: {tool['description'][:50]}...")
        
        # Test tool execution
        test_query = "What is the busiest metro station?"
        print(f"\nTesting tool execution with query: '{test_query}'")
        
        # Find the retrieve_insightbot_context tool
        retrieve_tool = None
        for tool in mock_server.tools:
            if tool['name'] == 'retrieve_insightbot_context':
                retrieve_tool = tool['function']
                break
        
        if retrieve_tool:
            result = retrieve_tool(test_query, top_k=2)
            print(f"Tool result length: {len(result)} characters")
            print("Result preview:", result[:200] + "..." if len(result) > 200 else result)
        else:
            print("Could not find retrieve_insightbot_context tool")
            
    except Exception as e:
        print(f"Error testing MCP tool integration: {e}")

def test_lambda_mcp_handler():
    """Test the Lambda MCP handler functionality."""
    print("\n" + "="*50)
    print("Testing Lambda MCP handler...")
    
    try:
        from lambda_mcp_handler import handle_mcp_request
        
        # Create a mock event
        mock_event = {
            "body": json.dumps({
                "jsonrpc": "2.0",
                "id": "test-1",
                "method": "tools/call",
                "params": {
                    "name": "retrieve_insightbot_context",
                    "arguments": {
                        "user_query": "What is the busiest metro station?",
                        "top_k": 2
                    }
                }
            }),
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
        print(f"Error testing Lambda MCP handler: {e}")

def main():
    """Run all tests."""
    print("InsightBot MCP RAG Test Suite")
    print("="*50)
    
    # Test 1: Direct RAG search
    test_rag_search()
    
    # Test 2: MCP tool integration
    test_mcp_tool_integration()
    
    # Test 3: Lambda MCP handler
    test_lambda_mcp_handler()
    
    print("\n" + "="*50)
    print("Test suite completed!")

if __name__ == "__main__":
    import json
    main() 