from mcp.server.fastmcp import FastMCP
import sys
import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Dynamically resolve repo root based on current file location
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.abspath(os.path.join(current_dir, ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

# Create an MCP server
mcp = FastMCP(
    name="InsightBot Knowledge Server",
    host="0.0.0.0",  # only used for SSE transport (localhost)
    port=8050,  # only used for SSE transport (set this to any port)
)

# Import and register tools
try:
    from mcp_app.tools import insightbot_rag_tool, metro_db_tool
    
    # Register InsightBot RAG tools
    insightbot_rag_tool.register_tools(mcp)
    logger.info("Successfully registered InsightBot RAG tools")
    
    # Register Metro Database tools
    metro_db_tool.register_tools(mcp)
    logger.info("Successfully registered Metro Database tools")
    
except ImportError as e:
    logger.error(f"Failed to import tools: {e}")
except Exception as e:
    logger.error(f"Error registering tools: {e}")

# Run the server
if __name__ == "__main__":
    transport = "stdio"
    if transport == "stdio":
        print("Running InsightBot Knowledge Server with stdio transport")
        mcp.run(transport="stdio")
    elif transport == "sse":
        print("Running InsightBot Knowledge Server with SSE transport")
        mcp.run(transport="sse")
    else:
        raise ValueError(f"Unknown transport: {transport}")
