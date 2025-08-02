# Local Testing Guide for InsightBot MCP RAG

This guide explains how to test the MCP RAG implementation locally before deploying to AWS.

## Quick Start

### 1. Setup Environment
```bash
# Make setup script executable and run it
chmod +x setup_local_testing.sh
./setup_local_testing.sh
```

### 2. Set Environment Variables
```bash
export OPENAI_INSIGHTBOT_API_KEY='your-openai-api-key-here'
```

### 3. Run Tests
```bash
# Comprehensive test suite
python test_local_mcp.py

# Interactive testing with monitoring
python mcp_client_monitor.py --mode interactive
```

## Testing Options

### Option 1: Comprehensive Test Suite
```bash
python test_local_mcp.py
```

This runs:
- ✅ Direct RAG functionality testing
- ✅ MCP server tool registration
- ✅ Lambda MCP handler testing
- ✅ LLM integration with RAG tools
- ✅ Tool usage pattern analysis

**Output**: `tool_usage_log.jsonl` with detailed usage patterns

### Option 2: Interactive Testing
```bash
python mcp_client_monitor.py --mode interactive
```

This provides:
- 🎮 Interactive query interface
- 📊 Real-time tool usage monitoring
- 📝 Detailed logging of each tool call
- 📈 Session statistics

**Output**: `interactive_session.json` with session details

### Option 3: Automated MCP Testing
```bash
python mcp_client_monitor.py --mode test
```

This runs:
- 🔍 Automated test cases
- 📊 Tool usage monitoring
- ✅ Success/failure tracking
- 📈 Performance metrics

**Output**: `mcp_tool_usage.json` with test results

## Monitoring LLM Tool Usage

### Real-time Monitoring
The testing scripts provide real-time feedback on tool usage:

```
🔧 Tool Call: retrieve_insightbot_context
   📊 Success: True
   📄 Result length: 1250 chars
   📈 Total calls: 3 (Success: 3, Failed: 0)
```

### Tool Usage Analysis
After running tests, you can analyze usage patterns:

```bash
# View tool usage statistics
cat mcp_tool_usage.json | jq '.summary'

# View detailed logs
cat mcp_tool_usage.json | jq '.detailed_log[] | {tool_name, success, result_length}'
```

### Understanding Tool Decisions

The system decides which tool to call based on query content:

1. **`retrieve_insightbot_context`** - Default for most queries
   - Triggers on: metro, station, stock, forecasting, etc.
   - Returns: Formatted context for LLM

2. **`search_insightbot_knowledge`** - Detailed search
   - Triggers on: "search", "detailed", specific technical terms
   - Returns: Detailed results with scores and metadata

3. **`get_insightbot_topics`** - Topic overview
   - Triggers on: "topic", "cover", "what can you help with"
   - Returns: Overview of supported topics

## Test Queries to Try

### Queries that SHOULD trigger RAG tools:
```bash
"What is the busiest metro station?"
"How does unemployment affect stock prices?"
"Tell me about the DC Metro project"
"What economic indicators are used in forecasting?"
"Search for information about metro ridership"
```

### Queries that should NOT trigger RAG tools:
```bash
"Who was the best U.S. president?"
"What's the weather like today?"
"Tell me a joke"
"Help me with my homework"
```

## Expected Output Examples

### Successful RAG Tool Call:
```
🔍 Testing query: 'What is the busiest metro station?'
✅ RAG context provided (1250 chars)
📊 Retrieved 3 chunks
🤖 LLM response: Based on the May 2012 dataset, Union Station is the busiest metro station...
```

### No RAG Context Found:
```
🔍 Testing query: 'Who was the best U.S. president?'
❌ No RAG context found
🤖 LLM response: I'm here to help with questions about InsightBot projects...
```

## Debugging

### Common Issues

1. **Import Errors**
   ```bash
   # Ensure you're in the project root
   cd /path/to/llm-chat-backend
   source .venv/bin/activate
   ```

2. **Missing API Key**
   ```bash
   # Set your OpenAI API key
   export OPENAI_INSIGHTBOT_API_KEY='your-key-here'
   ```

3. **Missing DuckDB File**
   ```bash
   # Check if embeddings file exists
   ls -la rag_embeddings.duckdb
   ```

4. **MCP Server Issues**
   ```bash
   # Test MCP server manually
   cd mcp_app
   python server.py
   ```

### Debug Mode
Enable detailed logging:
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## File Structure

```
llm-chat-backend/
├── test_local_mcp.py              # Comprehensive test suite
├── mcp_client_monitor.py          # Interactive testing
├── setup_local_testing.sh         # Setup script
├── tool_usage_log.jsonl           # Test output
├── mcp_tool_usage.json           # MCP test output
├── interactive_session.json       # Interactive session log
└── test_outputs/                  # Additional test outputs
```

## Performance Metrics

The testing scripts track:

- **Tool Call Success Rate**: Percentage of successful tool calls
- **Average Result Length**: Average response size from tools
- **Tool Usage Distribution**: Which tools are called most often
- **Response Time**: How long each tool call takes
- **Context Retrieval Rate**: How often RAG context is found

## Next Steps

After successful local testing:

1. **Deploy to AWS**: Use `deploy_mcp_lambda.sh`
2. **Test Lambda Endpoint**: Use the provided curl commands
3. **Monitor Production**: Set up CloudWatch monitoring
4. **Integrate with Main Lambda**: Update `lambda_function.py`

## Troubleshooting

### Tool Not Being Called
- Check if query contains relevant keywords
- Verify MCP server is running
- Check tool registration in `mcp_app/server.py`

### No RAG Context Found
- Verify DuckDB file exists and has data
- Check S3 bucket and file permissions
- Test embedding generation separately

### LLM Not Using Context
- Check if context is being passed correctly
- Verify system prompt includes RAG instructions
- Test with simpler queries first

For more detailed information, see `MCP_IMPLEMENTATION_README.md`. 