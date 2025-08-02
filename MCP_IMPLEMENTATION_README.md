# InsightBot MCP RAG Implementation

This document outlines the implementation of InsightBot's RAG (Retrieval-Augmented Generation) pipeline as an MCP (Model Context Protocol) tool.

## Overview

The MCP implementation provides a standardized way to access InsightBot's knowledge base through the MCP protocol, enabling integration with various MCP-compatible clients and servers.

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   MCP Client    │    │   MCP Server     │    │  Lambda MCP     │
│                 │◄──►│   (mcp_app/)     │◄──►│   Handler       │
│                 │    │                  │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌──────────────────┐
                       │   RAG Search     │
                       │   (utils/)       │
                       └──────────────────┘
                                │
                                ▼
                       ┌──────────────────┐
                       │   DuckDB + S3    │
                       │   (Embeddings)   │
                       └──────────────────┘
```

## Components

### 1. RAG Search Utilities (`utils/rag_search.py`)

Core RAG functionality extracted from the original Lambda function:

- **`get_embedding()`**: Generate embeddings using OpenAI
- **`cosine_similarity()`**: Compute similarity between vectors
- **`retrieve_relevant_chunks()`**: Search and rank chunks
- **`get_rag_context()`**: Main function for context retrieval

### 2. MCP Tools (`mcp_app/tools/insightbot_rag_tool.py`)

Three MCP tools for different use cases:

#### `retrieve_insightbot_context`
- **Purpose**: Get relevant context for LLM prompts
- **Parameters**: `user_query`, `top_k`, `similarity_threshold`
- **Returns**: Formatted context string

#### `search_insightbot_knowledge`
- **Purpose**: Detailed search with metadata
- **Parameters**: `user_query`, `top_k`, `include_scores`
- **Returns**: Detailed results with sources and scores

#### `get_insightbot_topics`
- **Purpose**: Get overview of supported topics
- **Parameters**: None
- **Returns**: Topic summary

### 3. MCP Server (`mcp_app/server.py`)

FastMCP server that registers and exposes the RAG tools.

### 4. Lambda MCP Handler (`lambda_mcp_handler.py`)

AWS Lambda function that implements the MCP protocol over HTTP:

- Handles JSON-RPC 2.0 requests
- Supports `tools/list` and `tools/call` methods
- Includes rate limiting and quota management
- CORS support for web clients

## Usage

### Local Development

1. **Start the MCP server**:
   ```bash
   cd mcp_app
   python server.py
   ```

2. **Test the tools**:
   ```bash
   python test_mcp_rag.py
   ```

3. **Use with MCP client**:
   ```python
   from mcp_app.client import connect_to_server, call_tool
   
   await connect_to_server()
   result = await call_tool("retrieve_insightbot_context", 
                           user_query="What is the busiest metro station?")
   print(result)
   ```

### AWS Lambda Deployment

1. **Deploy the MCP Lambda function**:
   ```bash
   chmod +x deploy_mcp_lambda.sh
   ./deploy_mcp_lambda.sh
   ```

2. **Create API Gateway endpoint** (manual step)

3. **Test the endpoint**:
   ```bash
   curl -X POST https://your-api-gateway-url/prod/mcp \
     -H "Content-Type: application/json" \
     -d '{
       "jsonrpc": "2.0",
       "id": "test-1",
       "method": "tools/call",
       "params": {
         "name": "retrieve_insightbot_context",
         "arguments": {
           "user_query": "What is the busiest metro station?",
           "top_k": 3
         }
       }
     }'
   ```

## API Reference

### MCP Protocol Methods

#### `tools/list`
Returns available tools:
```json
{
  "jsonrpc": "2.0",
  "id": "request-1",
  "method": "tools/list",
  "params": {}
}
```

#### `tools/call`
Execute a tool:
```json
{
  "jsonrpc": "2.0",
  "id": "request-2",
  "method": "tools/call",
  "params": {
    "name": "retrieve_insightbot_context",
    "arguments": {
      "user_query": "Your question here",
      "top_k": 3,
      "similarity_threshold": 0.5
    }
  }
}
```

### Tool Parameters

#### `retrieve_insightbot_context`
- `user_query` (required): The search query
- `top_k` (optional, default: 3): Number of chunks to retrieve
- `similarity_threshold` (optional, default: 0.0): Minimum similarity score

#### `search_insightbot_knowledge`
- `user_query` (required): The search query
- `top_k` (optional, default: 5): Number of results to return
- `include_scores` (optional, default: true): Include similarity scores

#### `get_insightbot_topics`
- No parameters required

## Integration with Existing Lambda

The original `lambda_function.py` can be updated to optionally use the MCP RAG tool:

```python
# Option 1: Use MCP RAG tool
if use_mcp_rag:
    mcp_context = get_rag_context(user_input)
    rag_context_message = [{
        "role": "user", 
        "content": f"Context: {mcp_context}"
    }]

# Option 2: Use existing RAG implementation
else:
    # Existing RAG code...
```

## Configuration

### Environment Variables
- `OPENAI_INSIGHTBOT_API_KEY`: OpenAI API key
- `S3_BUCKET`: S3 bucket containing embeddings
- `S3_DUCK_KEY`: S3 key for DuckDB file

### AWS Resources
- DynamoDB tables: `InsightBotLogs`, `InsightBotQuotas`
- S3 bucket: `insightdatallc.com`
- Lambda function: `insightbot-mcp-rag`

## Testing

Run the comprehensive test suite:
```bash
python test_mcp_rag.py
```

This tests:
1. Direct RAG search functionality
2. MCP tool integration
3. Lambda MCP handler

## Deployment Checklist

- [ ] Set up AWS credentials
- [ ] Configure environment variables
- [ ] Deploy Lambda function
- [ ] Create API Gateway endpoint
- [ ] Configure CORS settings
- [ ] Test MCP endpoint
- [ ] Update main Lambda function (optional)

## Troubleshooting

### Common Issues

1. **Import errors**: Ensure all dependencies are installed
2. **S3 access**: Verify Lambda has S3 read permissions
3. **DuckDB file**: Check if embeddings file exists in S3
4. **API Gateway**: Ensure CORS is configured correctly

### Debug Mode

Enable debug logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Future Enhancements

1. **Caching**: Implement Redis caching for embeddings
2. **Streaming**: Add streaming support for large responses
3. **Authentication**: Add JWT-based authentication
4. **Monitoring**: Add CloudWatch metrics and alarms
5. **Multi-region**: Deploy to multiple AWS regions

## Contributing

1. Follow the existing code style
2. Add tests for new functionality
3. Update documentation
4. Test with both local and Lambda environments 