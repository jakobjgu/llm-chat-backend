#!/usr/bin/env bash
set -e

# Remember where we started
PROJECT_ROOT="$(pwd)"

### CONFIGURATION ###
FUNCTION_NAME="insightbot-mcp"
REGION="us-east-1"
RUNTIME="python3.11"
HANDLER="lambda_mcp_handler.lambda_handler"
ROLE_ARN="arn:aws:iam::145023132785:role/service-role/InsightBot-api-role-g5h43rgc"
TIMEOUT=30
MEMORY_SIZE=512

# Pre-published layer ARNs (you already have these)
DUCKDB_LAYER="arn:aws:lambda:us-east-1:145023132785:layer:duckdb-layer:4"
DATASCI_LAYER="arn:aws:lambda:us-east-1:145023132785:layer:data-science:2"

# Where to drop the ZIP
PACKAGE_ZIP="mcp_app_deploy.zip"

echo "📦 Building Lambda package…"

# 1) Prepare a clean temp dir
BUILD_DIR=$(mktemp -d)
trap "rm -rf $BUILD_DIR" EXIT

# 2a) Copy your code files
cp lambda_mcp_handler.py mcp_client.py lambda_requirements.txt "$BUILD_DIR"/

# 2b) Recursively copy your tool and utility directories
cp -r tools "$BUILD_DIR"/

# 3) Install dependencies inside a Linux Lambda build container
docker run --rm \
  -v "$BUILD_DIR":/var/task \
  -w /var/task \
  public.ecr.aws/sam/build-python3.11:latest \
  bash -c "pip install -r lambda_requirements.txt -t . --no-deps --no-cache-dir"

# 4) Create your ZIP with max compression, excluding junk
pushd "$BUILD_DIR" > /dev/null
zip -r9 "$OLDPWD/lambda_mcp_package.zip" . \
    -x "*.pyc" "__pycache__/*" "*.pyo" "*.pyd" ".Python" "env/*" \
       "pip-log.txt" "pip-delete-this-directory.txt" ".tox/*" \
       ".coverage*" ".cache/*" "*.log" ".git/*" ".mypy_cache/*" \
       ".pytest_cache/*" ".hypothesis/*"
popd > /dev/null

# 6) Upload ZIP to S3
echo -e "${YELLOW}Uploading ZIP package to S3…${NC}"
aws s3 cp lambda_mcp_package.zip s3://insightdatallc.com/lambda_mcp_package.zip

# 7) Prepare env JSON
ENVIRONMENT_JSON=$(jq -n --arg key "$OPENAI_INSIGHTBOT_API_KEY" \
  '{Variables: {OPENAI_INSIGHTBOT_API_KEY: $key}}')

# 8) Create or update the function using S3 code
FUNCTION_EXISTS=$(aws lambda list-functions \
  --region "$REGION" \
  --query "Functions[?FunctionName=='$FUNCTION_NAME'].FunctionName" \
  --output text)

if [ -z "$FUNCTION_EXISTS" ]; then
  echo -e "${YELLOW}Creating new Lambda function from S3 code…${NC}"
  aws lambda create-function \
    --function-name "$FUNCTION_NAME" \
    --runtime "$RUNTIME" \
    --role "$ROLE_ARN" \
    --handler "$HANDLER" \
    --code S3Bucket=insightdatallc.com,S3Key=lambda_mcp_package.zip \
    --timeout "$TIMEOUT" \
    --memory-size "$MEMORY_SIZE" \
    --region "$REGION" \
    --environment "$ENVIRONMENT_JSON" \
    --layers "$DUCKDB_LAYER" "$DATASCI_LAYER"
else
  echo -e "${YELLOW}Updating existing Lambda function code from S3…${NC}"
  aws lambda update-function-code \
    --function-name "$FUNCTION_NAME" \
    --s3-bucket insightdatallc.com \
    --s3-key lambda_mcp_package.zip \
    --region "$REGION"

  echo -e "${YELLOW}Updating Lambda configuration…${NC}"
  aws lambda update-function-configuration \
    --function-name "$FUNCTION_NAME" \
    --timeout "$TIMEOUT" \
    --memory-size "$MEMORY_SIZE" \
    --region "$REGION" \
    --environment "$ENVIRONMENT_JSON" \
    --layers "$DUCKDB_LAYER" "$DATASCI_LAYER"
fi

# 9) (Optional) Create an HTTP API and integrate with this Lambda
# Uncomment / adapt below if you want to script API Gateway too.
#
# API_NAME="insightbot-mcp-api"
# echo "🌐 Ensuring HTTP API exists…"
# API_ID=$(aws apigatewayv2 get-apis \
#   --region "$REGION" \
#   --query "Items[?Name=='$API_NAME'].ApiId" \
#   --output text)
# if [ -z "$API_ID" ]; then
#   API_ID=$(aws apigatewayv2 create-api \
#     --name "$API_NAME" \
#     --protocol-type HTTP \
#     --target arn:aws:lambda:$REGION:$(aws sts get-caller-identity --query Account --output text):function:$FUNCTION_NAME \
#     --query ApiId --output text)
# fi
# echo "☑️ API ID: $API_ID"
#
# echo "📍 Creating POST route /insightbot-mcp…"
# aws apigatewayv2 create-route \
#   --api-id "$API_ID" \
#   --route-key "POST /insightbot-mcp" \
#   --target "integrations/$(aws apigatewayv2 create-integration \
#       --api-id "$API_ID" \
#       --integration-type AWS_PROXY \
#       --integration-uri arn:aws:lambda:$REGION:$(aws sts get-caller-identity --query Account --output text):function:$FUNCTION_NAME \
#       --payload-format-version 2.0 \
#       --query IntegrationId --output text)"
#
# echo "🚢 Deploying API…"
# aws apigatewayv2 create-deployment --api-id "$API_ID" --region "$REGION"

echo "🎉 Deployment complete!"
echo "You can now configure your front-end to POST to your API Gateway endpoint."
