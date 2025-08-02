#!/bin/bash

# Deploy InsightBot MCP Lambda Function
# This script deploys the MCP-enabled Lambda function for RAG functionality

set -e
DUCKDB_LAYER_ARN="arn:aws:lambda:us-east-1:145023132785:layer:duckdb-layer:1"
DATA_SCI_LAYER_ARN="arn:aws:lambda:us-east-1:145023132785:layer:data-science:2"

# Configuration
FUNCTION_NAME="insightbot-mcp-rag"
REGION="us-east-1"
RUNTIME="python3.11"
HANDLER="lambda_mcp_handler.lambda_handler"
TIMEOUT=30
MEMORY_SIZE=512

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${GREEN}Deploying InsightBot MCP RAG Lambda Function${NC}"

# Check if AWS CLI is installed
if ! command -v aws &> /dev/null; then
    echo -e "${RED}Error: AWS CLI is not installed${NC}"
    exit 1
fi

# Check for OpenAI API key
if [ -z "$OPENAI_INSIGHTBOT_API_KEY" ]; then
    echo -e "${YELLOW}Warning: OPENAI_INSIGHTBOT_API_KEY environment variable is not set${NC}"
    echo -e "${BLUE}Please enter your OpenAI API key:${NC}"
    read -s OPENAI_INSIGHTBOT_API_KEY
    echo ""
    
    if [ -z "$OPENAI_INSIGHTBOT_API_KEY" ]; then
        echo -e "${RED}Error: OpenAI API key is required${NC}"
        exit 1
    fi
else
    echo -e "${GREEN}✅ OpenAI API key found in environment${NC}"
fi

# Check if required files exist
if [ ! -f "lambda_mcp_handler.py" ]; then
    echo -e "${RED}Error: lambda_mcp_handler.py not found${NC}"
    exit 1
fi

if [ ! -f "utils/rag_search.py" ]; then
    echo -e "${RED}Error: utils/rag_search.py not found${NC}"
    exit 1
fi

if [ ! -f "metro_data.duckdb" ]; then
    echo -e "${RED}Error: metro_data.duckdb not found${NC}"
    exit 1
fi

# Upload metro database to S3 if not already present
echo -e "${YELLOW}Checking metro database on S3...${NC}"
if ! aws s3api head-object \
      --bucket insightdatallc.com \
      --key metro_data.duckdb \
      >/dev/null 2>&1; then
    echo -e "${YELLOW}Uploading metro database to S3...${NC}"
    aws s3 cp metro_data.duckdb s3://insightdatallc.com/metro_data.duckdb
else
    echo -e "${GREEN}Metro database already exists on S3; skipping upload.${NC}"
fi

# Create deployment package
echo -e "${YELLOW}Creating deployment package...${NC}"

# Create temporary directory
TEMP_DIR=$(mktemp -d)
trap "rm -rf $TEMP_DIR" EXIT

# Copy Lambda handler
cp lambda_mcp_handler.py "$TEMP_DIR/"

# Copy utils directory
cp -r utils "$TEMP_DIR/"

# Copy lambda requirements
cp lambda_requirements.txt "$TEMP_DIR/requirements.txt"

# Install dependencies in an Amazon Linux 2 build image (ensures binary wheels are compatible)
echo -e "${YELLOW}Installing dependencies in Lambda build container...${NC}"
docker run --rm \
  -v "$TEMP_DIR":/var/task \
  -w /var/task \
  public.ecr.aws/sam/build-python3.11:latest \
  bash -c "pip install --upgrade pip && pip install -r requirements.txt -t . --no-deps"

# Create ZIP file from only the temp dir contents
echo -e "${YELLOW}Creating ZIP package from $TEMP_DIR...${NC}"
pushd "$TEMP_DIR" > /dev/null

# use max compression
zip -r9 "$OLDPWD/lambda_mcp_package.zip" . \
    -x "*.pyc" "__pycache__/*" "*.pyo" "*.pyd" ".Python" "env/*" \
       "pip-log.txt" "pip-delete-this-directory.txt" ".tox/*" \
       ".coverage*" ".cache/*" "*.log" ".git/*" ".mypy_cache/*" \
       ".pytest_cache/*" ".hypothesis/*"

popd > /dev/null

# Upload ZIP to S3
echo -e "${YELLOW}Uploading ZIP package to S3...${NC}"
aws s3 cp lambda_mcp_package.zip s3://insightdatallc.com/lambda_mcp_package.zip

# Check if Lambda function exists
FUNCTION_EXISTS=$(aws lambda list-functions --region "$REGION" --query "Functions[?FunctionName=='$FUNCTION_NAME'].FunctionName" --output text)

# Create environment JSON safely with jq
ENVIRONMENT_JSON=$(jq -n --arg key "$OPENAI_INSIGHTBOT_API_KEY" \
  '{Variables: {OPENAI_INSIGHTBOT_API_KEY: $key}}')

# Safe debug echo of API key
echo "OPENAI_INSIGHTBOT_API_KEY=${OPENAI_INSIGHTBOT_API_KEY:0:4}...${OPENAI_INSIGHTBOT_API_KEY: -4}"
echo "arn:aws:iam::$(aws sts get-caller-identity --query Account --output text):role/service-role/InsightBot-api-role-g5h43rgce"
if [ -z "$FUNCTION_EXISTS" ]; then
    echo -e "${YELLOW}Creating new Lambda function...${NC}"
    aws lambda create-function \
        --function-name "$FUNCTION_NAME" \
        --runtime "$RUNTIME" \
        --role "arn:aws:iam::$(aws sts get-caller-identity --query Account --output text):role/service-role/InsightBot-api-role-g5h43rgc" \
        --handler "$HANDLER" \
        --code "S3Bucket=insightdatallc.com,S3Key=lambda_mcp_package.zip" \
        --timeout "$TIMEOUT" \
        --memory-size "$MEMORY_SIZE" \
        --region "$REGION" \
        --environment "$ENVIRONMENT_JSON"
else
    echo -e "${YELLOW}Updating existing Lambda function...${NC}"
    aws lambda update-function-code \
        --function-name "$FUNCTION_NAME" \
        --s3-bucket "insightdatallc.com" \
        --s3-key "lambda_mcp_package.zip" \
        --region "$REGION"

    aws lambda update-function-configuration \
        --function-name "$FUNCTION_NAME" \
        --timeout "$TIMEOUT" \
        --memory-size "$MEMORY_SIZE" \
        --region "$REGION" \
        --environment "$ENVIRONMENT_JSON"
fi

# Get function ARN
FUNCTION_ARN=$(aws lambda get-function --function-name "$FUNCTION_NAME" --region "$REGION" --query 'Configuration.FunctionArn' --output text)

echo -e "${GREEN}Deployment completed successfully!${NC}"
echo -e "${GREEN}Function ARN: $FUNCTION_ARN${NC}"
echo -e "${YELLOW}Next steps:${NC}"
echo -e "1. Create API Gateway endpoint for the Lambda function"
echo -e "2. Configure CORS settings in API Gateway"
echo -e "3. Test the MCP endpoint with a client"
echo -e "4. Metro database uploaded to S3: s3://insightdatallc.com/metro_data.duckdb"

# Optional: Create API Gateway (uncomment if needed)
# echo -e "${YELLOW}Creating API Gateway...${NC}"
# aws apigateway create-rest-api --name "insightbot-mcp-api" --region "$REGION"

cd - > /dev/null 