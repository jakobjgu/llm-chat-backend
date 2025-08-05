# InsightBot MCP Implementation

This document describes the InsightBot MCP pipeline with standardized tool registration, query handling, and AWS Lambda deployment.

## Architecture

```
┌─────────────────────┐        ┌───────────────────┐         ┌─────────────────────────┐
│      Frontend       │  ────> │ Lambda MCP Handler│ ────> │     MCP Client          │
└─────────────────────┘        └───────────────────┘         └─────────────────────────┘
                                                            │
                                                            ▼
                                               ┌──────────────────────────┐
                                               │       MCP Tools          │
                                               │(metro, rag, dummy, etc.) │
                                               └──────────────────────────┘
                                                            │
                                                            ▼
                                               ┌──────────────────────────┐
                                               │ DuckDB & DynamoDB logging│
                                               └──────────────────────────┘
```

## Directory Structure

```
mcp_app/
├── deploy_mcp_lambda.sh
├── lambda_mcp_handler.py
├── lambda_requirements.txt
├── mcp_client.py
└── tools
    ├── __init__.py
    ├── dummy_tools.py
    ├── metro_tools.py
    └── rag_tools.py (to be implemented)
```

## Implementation Overview

### 1. MCP Tools (`mcp_app/tools`)

* **Drop new tools** into the `tools/` directory, each tool defined as a Python file.
* Each tool file exposes a `register_tools(mcp)` function.
* Example files: `metro_tools.py`, `dummy_tools.py`, and upcoming `rag_tools.py`.

### 2. Tool Registration (`tools/__init__.py`)

Register all tools centrally:

```python
from .dummy_tools import register_tools as _reg_dummy
from .metro_tools import register_tools as _reg_metro
# from .rag_tools import register_tools as _reg_rag (future implementation)

__all__ = ["_reg_dummy", "_reg_metro"]  # Add more registrations as needed
```

### 3. Query Processing and Tool Loop (`mcp_client.py`)

* Handles iterative LLM interactions with tools via OpenAI API.
* Manages token counting, pruning message history to stay within token limits.
* Implements a defensive system prompt at the beginning of every interaction.

### 4. Request Handling and Logging (`lambda_mcp_handler.py`)

* Entry point for AWS Lambda requests.
* Parses incoming user requests, handles rate and quota limiting.
* Logs interactions extensively to DynamoDB for analytics and auditing.
* Passes processed requests to `mcp_client.py` for actual query execution.

### 5. DynamoDB Logging Structure

Each interaction is logged with the following attributes:

* `pk` and `sk` for unique identifiers (based on IP and timestamp)
* User input, final answer, model used, and detailed interaction steps
* Tool calls, their arguments, and results
* Iteration counts, tool usage summary, and detailed metadata

### 6. Automated Deployment (`deploy_mcp_lambda.sh`)

* Automates Lambda package creation, dependency installation in a Lambda-compatible Docker container, and upload to S3.
* Creates or updates the AWS Lambda function automatically.
* Supports environment variable configuration.
* Preconfigured Lambda layers for DuckDB and data-science packages.

## Deployment Procedure

Make the deployment script executable and run:

```bash
chmod +x deploy_mcp_lambda.sh
./deploy_mcp_lambda.sh
```

## AWS Configuration

### Environment Variables

* `OPENAI_INSIGHTBOT_API_KEY`: OpenAI API Key
* `MODEL`: OpenAI model (default: `gpt-4o`)
* `LOG_TABLE`: DynamoDB table name for logging
* `QUOTA_TABLE`: DynamoDB table name for quota management

### AWS Resources

* **Lambda function**: `insightbot-mcp`
* **DynamoDB Tables**: `InsightBotLogs`, `InsightBotQuotas`
* **S3 Bucket**: `insightdatallc.com` (for deployment packages and embeddings)
* **Lambda Layers**:

  * DuckDB layer
  * Data-science layer (Pandas, NumPy)

## Frontend Integration

Make HTTP POST requests to your AWS API Gateway endpoint with the following payload structure:

```json
{
  "method": "user_query",
  "params": {
    "message": "Your query here"
  }
}
```

## Security and Guardrails

* Implements token limiting for user inputs.
* Defensive system prompts to prevent abuse and out-of-scope queries.
* Robust error handling with clear user feedback.

## Future Enhancements

* **RAG Integration**: Integrate existing RAG pipeline as a standardized MCP tool.
* **Monitoring**: Implement CloudWatch alarms and metrics for deeper insights.
* **Caching**: Integrate caching mechanisms (e.g., Redis) for improved performance.
* **Authentication**: Add JWT-based authentication for secure client interaction.

## Testing and Debugging

Enable detailed debug logging by setting logging levels:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

Perform end-to-end tests and validate logs in AWS CloudWatch and DynamoDB tables.

## Troubleshooting Common Issues

* **Token Limit Exceeded**: Ensure token-counting logic is correctly implemented.
* **DynamoDB Logging**: Check IAM permissions and table configurations.
* **Lambda Layers**: Verify DuckDB and data-science layers are properly attached.
* **API Gateway CORS**: Confirm CORS policies are correctly configured in API Gateway.

---

This README reflects the current MCP implementation, best practices, and outlines future improvements for a robust and maintainable InsightBot pipeline.
