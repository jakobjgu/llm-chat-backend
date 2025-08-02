#!/bin/bash

# Setup script for local testing of InsightBot MCP RAG functionality

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🔧 Setting up local testing environment for InsightBot MCP RAG${NC}"

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python 3 is not installed${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Python 3 found${NC}"

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}📦 Creating virtual environment...${NC}"
    python3 -m venv .venv
fi

# Activate virtual environment
echo -e "${YELLOW}🔌 Activating virtual environment...${NC}"
source .venv/bin/activate

# Install dependencies
echo -e "${YELLOW}📚 Installing dependencies...${NC}"
pip install --upgrade pip
pip install -r requirements.txt

# Check if required files exist
echo -e "${YELLOW}🔍 Checking required files...${NC}"

required_files=(
    "utils/rag_search.py"
    "mcp_app/tools/insightbot_rag_tool.py"
    "mcp_app/server.py"
    "lambda_mcp_handler.py"
    "rag_embeddings.duckdb"
)

missing_files=()

for file in "${required_files[@]}"; do
    if [ ! -f "$file" ]; then
        missing_files+=("$file")
    else
        echo -e "${GREEN}✅ $file${NC}"
    fi
done

if [ ${#missing_files[@]} -ne 0 ]; then
    echo -e "${RED}❌ Missing required files:${NC}"
    for file in "${missing_files[@]}"; do
        echo -e "${RED}   - $file${NC}"
    done
    echo -e "${YELLOW}Please ensure all required files are present before testing.${NC}"
fi

# Check environment variables
echo -e "${YELLOW}🔐 Checking environment variables...${NC}"

if [ -z "$OPENAI_INSIGHTBOT_API_KEY" ]; then
    echo -e "${RED}❌ OPENAI_INSIGHTBOT_API_KEY is not set${NC}"
    echo -e "${YELLOW}Please set your OpenAI API key:${NC}"
    echo -e "${BLUE}export OPENAI_INSIGHTBOT_API_KEY='your-api-key-here'${NC}"
else
    echo -e "${GREEN}✅ OPENAI_INSIGHTBOT_API_KEY is set${NC}"
fi

# Create test directories
echo -e "${YELLOW}📁 Creating test directories...${NC}"
mkdir -p test_outputs
mkdir -p logs

# Make scripts executable
echo -e "${YELLOW}🔧 Making scripts executable...${NC}"
chmod +x test_local_mcp.py
chmod +x mcp_client_monitor.py

echo -e "${GREEN}✅ Local testing environment setup complete!${NC}"
echo -e "${BLUE}📋 Available test commands:${NC}"
echo -e "${YELLOW}1. Run comprehensive local tests:${NC}"
echo -e "${BLUE}   python test_local_mcp.py${NC}"
echo -e "${YELLOW}2. Run MCP client with monitoring:${NC}"
echo -e "${BLUE}   python mcp_client_monitor.py --mode test${NC}"
echo -e "${YELLOW}3. Run interactive MCP client:${NC}"
echo -e "${BLUE}   python mcp_client_monitor.py --mode interactive${NC}"
echo -e "${YELLOW}4. Start MCP server manually:${NC}"
echo -e "${BLUE}   cd mcp_app && python server.py${NC}"

echo -e "${BLUE}📊 Test outputs will be saved to:${NC}"
echo -e "${YELLOW}   - tool_usage_log.jsonl${NC}"
echo -e "${YELLOW}   - mcp_tool_usage.json${NC}"
echo -e "${YELLOW}   - interactive_session.json${NC}"
echo -e "${YELLOW}   - test_outputs/ directory${NC}" 