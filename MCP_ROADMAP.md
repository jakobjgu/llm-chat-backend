# InsightBot RAG to MCP Conversion Roadmap

## Executive Summary

This roadmap outlines the conversion of InsightBot's existing RAG (Retrieval-Augmented Generation) pipeline into an MCP (Model Context Protocol) tool, making it available to MCP servers via AWS Lambda.

## Current State Analysis

### Existing Components
1. **Lambda-based RAG**: Embedded in `lambda_function.py` (lines 120-140)
2. **DuckDB storage**: Local file `rag_embeddings.duckdb` with embeddings
3. **Simple similarity search**: Cosine similarity with top-3 retrieval
4. **Basic MCP infrastructure**: Partial setup in `mcp_app/` directory

### Key Features to Preserve
- Semantic search using OpenAI embeddings
- Cosine similarity ranking
- DuckDB storage with S3 backup
- Rate limiting and quota management
- DynamoDB logging

## Phase-by-Phase Implementation Plan

### Phase 1: Extract and Modularize RAG Components ✅ COMPLETED

**Objective**: Separate RAG logic from Lambda function for reusability

**Deliverables**:
- ✅ `utils/rag_search.py` - Core RAG utilities
- ✅ `utils/db_utils.py` - Database connection management
- ✅ Extracted embedding generation and similarity search
- ✅ Modular DuckDB access with S3 support

**Key Functions Created**:
```python
def get_embedding(text: str) -> List[float]
def cosine_similarity(a: List[float], b: List[float]) -> float
def retrieve_relevant_chunks(query: str, top_k: int) -> List[Tuple]
def get_rag_context(query: str, top_k: int) -> str
```

### Phase 2: Build MCP RAG Tool ✅ COMPLETED

**Objective**: Create MCP-compatible tools for RAG functionality

**Deliverables**:
- ✅ `mcp_app/tools/insightbot_rag_tool.py` - MCP tool implementation
- ✅ Three specialized tools for different use cases
- ✅ Proper error handling and logging
- ✅ Type hints and documentation

**Tools Created**:
1. **`retrieve_insightbot_context`** - Main context retrieval
2. **`search_insightbot_knowledge`** - Detailed search with metadata
3. **`get_insightbot_topics`** - Topic overview

### Phase 3: Update MCP Server ✅ COMPLETED

**Objective**: Complete MCP server setup and tool registration

**Deliverables**:
- ✅ Updated `mcp_app/server.py` with proper configuration
- ✅ Tool registration and error handling
- ✅ Logging and monitoring setup
- ✅ FastMCP server implementation

### Phase 4: Lambda Integration ✅ COMPLETED

**Objective**: Create Lambda function that serves MCP protocol over HTTP

**Deliverables**:
- ✅ `lambda_mcp_handler.py` - MCP protocol over HTTP
- ✅ JSON-RPC 2.0 implementation
- ✅ Rate limiting and quota management
- ✅ CORS support for web clients
- ✅ Error handling and logging

**Key Features**:
- Supports `tools/list` and `tools/call` methods
- Maintains existing rate limiting logic
- Includes DynamoDB logging
- Handles CORS preflight requests

### Phase 5: Testing and Deployment ✅ COMPLETED

**Objective**: Comprehensive testing and deployment automation

**Deliverables**:
- ✅ `test_mcp_rag.py` - Comprehensive test suite
- ✅ `deploy_mcp_lambda.sh` - Automated deployment script
- ✅ `MCP_IMPLEMENTATION_README.md` - Complete documentation
- ✅ Updated `requirements.txt` with MCP dependencies

## Implementation Details

### Architecture Overview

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

### Key Components

#### 1. RAG Search Utilities (`utils/rag_search.py`)
- **Purpose**: Core RAG functionality extracted from Lambda
- **Functions**: Embedding generation, similarity search, context retrieval
- **Features**: S3 integration, connection pooling, error handling

#### 2. MCP Tools (`mcp_app/tools/insightbot_rag_tool.py`)
- **Purpose**: MCP-compatible tool interfaces
- **Tools**: Context retrieval, detailed search, topic overview
- **Features**: Type hints, documentation, error handling

#### 3. MCP Server (`mcp_app/server.py`)
- **Purpose**: FastMCP server for tool registration
- **Features**: Logging, error handling, tool management

#### 4. Lambda MCP Handler (`lambda_mcp_handler.py`)
- **Purpose**: HTTP endpoint for MCP protocol
- **Features**: JSON-RPC 2.0, rate limiting, CORS, logging

### API Reference

#### MCP Protocol Methods

**`tools/list`** - List available tools:
```json
{
  "jsonrpc": "2.0",
  "id": "request-1",
  "method": "tools/list",
  "params": {}
}
```

**`tools/call`** - Execute tool:
```json
{
  "jsonrpc": "2.0",
  "id": "request-2",
  "method": "tools/call",
  "params": {
    "name": "retrieve_insightbot_context",
    "arguments": {
      "user_query": "What is the busiest metro station?",
      "top_k": 3,
      "similarity_threshold": 0.5
    }
  }
}
```

### Tool Parameters

#### `retrieve_insightbot_context`
- `user_query` (required): Search query
- `top_k` (optional, default: 3): Number of chunks
- `similarity_threshold` (optional, default: 0.0): Minimum score

#### `search_insightbot_knowledge`
- `user_query` (required): Search query
- `top_k` (optional, default: 5): Number of results
- `include_scores` (optional, default: true): Include scores

#### `get_insightbot_topics`
- No parameters required

## Deployment Instructions

### Prerequisites
1. AWS CLI configured
2. Environment variables set (`OPENAI_INSIGHTBOT_API_KEY`)
3. Required AWS resources (DynamoDB tables, S3 bucket)

### Step 1: Deploy MCP Lambda Function
```bash
chmod +x deploy_mcp_lambda.sh
./deploy_mcp_lambda.sh
```

### Step 2: Create API Gateway Endpoint
1. Create REST API in API Gateway
2. Create resource and POST method
3. Integrate with Lambda function
4. Configure CORS settings

### Step 3: Test the Endpoint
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

### Step 4: Run Test Suite
```bash
python test_mcp_rag.py
```

## Integration with Existing System

### Option 1: Parallel Deployment
- Deploy MCP Lambda alongside existing Lambda
- Use MCP for new features, existing Lambda for current functionality
- Gradual migration path

### Option 2: Replace Existing RAG
- Update `lambda_function.py` to use MCP RAG tool
- Maintain backward compatibility
- Single Lambda function with MCP integration

### Option 3: Hybrid Approach
- Use MCP for advanced features
- Keep existing RAG for basic functionality
- Feature flag to switch between implementations

## Testing Strategy

### Unit Tests
- RAG search utilities
- MCP tool functions
- Lambda handler methods

### Integration Tests
- MCP server-client communication
- Lambda MCP endpoint
- End-to-end RAG pipeline

### Performance Tests
- Response time benchmarks
- Memory usage monitoring
- Rate limiting validation

## Monitoring and Observability

### CloudWatch Metrics
- Lambda invocation count and duration
- Error rates and types
- API Gateway metrics

### DynamoDB Logging
- Request/response logging
- Tool usage tracking
- Performance metrics

### Custom Metrics
- RAG search performance
- Embedding generation time
- Similarity score distribution

## Future Enhancements

### Phase 6: Advanced Features
1. **Caching Layer**: Redis for embedding caching
2. **Streaming Support**: Large response streaming
3. **Authentication**: JWT-based auth
4. **Multi-region**: Global deployment
5. **Monitoring**: Advanced CloudWatch dashboards

### Phase 7: Optimization
1. **Performance**: Response time optimization
2. **Cost**: Lambda optimization
3. **Scalability**: Auto-scaling improvements
4. **Security**: Enhanced security measures

## Success Metrics

### Technical Metrics
- [ ] MCP endpoint response time < 2 seconds
- [ ] 99.9% uptime for MCP Lambda
- [ ] < 1% error rate
- [ ] Successful integration with existing system

### Business Metrics
- [ ] Reduced development time for new features
- [ ] Improved RAG search accuracy
- [ ] Enhanced user experience
- [ ] Cost optimization

## Risk Mitigation

### Technical Risks
1. **Dependency Issues**: Comprehensive testing
2. **Performance Degradation**: Monitoring and optimization
3. **Integration Complexity**: Gradual rollout

### Operational Risks
1. **Deployment Failures**: Automated rollback
2. **Data Loss**: Backup and recovery procedures
3. **Security Vulnerabilities**: Regular security audits

## Conclusion

This roadmap provides a comprehensive plan for converting InsightBot's RAG pipeline to an MCP tool while maintaining all existing functionality. The implementation is modular, testable, and deployable, with clear integration paths for the existing system.

The MCP implementation opens up new possibilities for:
- Integration with other MCP-compatible systems
- Enhanced tooling and development workflows
- Improved scalability and maintainability
- Future feature development and expansion 