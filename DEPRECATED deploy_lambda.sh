#!/bin/bash

set -e  # Stop on first error

LAYER_NAME="lambda_layer"
LAMBDA_ZIP="llm_chat_backend.zip"
LAYER_ZIP="lambda_layer.zip"
BUCKET="insightdatallc.com"

# --- Build Layer ---
echo "📦 Building Lambda Layer..."
rm -rf lambda_layer
mkdir -p lambda_layer/python

docker run --rm -v "$PWD":/var/task public.ecr.aws/sam/build-python3.11 \
    pip install -r layer_requirements.txt -t lambda_layer/python

echo "🗜️  Zipping Lambda Layer..."
cd lambda_layer
zip -r ../$LAYER_ZIP .
cd ..

echo "☁️  Uploading Layer to S3..."
aws s3 cp $LAYER_ZIP s3://$BUCKET/

echo "📤 Publishing Layer Version..."
aws lambda publish-layer-version \
  --layer-name $LAYER_NAME \
  --description "Pandas, NumPy, OpenAI for Python3.11" \
  --zip-file fileb://$LAYER_ZIP \
  --compatible-runtimes python3.11

# --- Build Lambda Function ---
echo "⚙️  Building Lambda Function Package..."
rm -rf lambda_build
mkdir -p lambda_build

docker run --rm -v "$PWD":/var/task public.ecr.aws/sam/build-python3.11 \
    pip install -r lambda_requirements.txt -t lambda_build

cp lambda_function.py lambda_build/

echo "🗜️  Zipping Lambda Function..."
cd lambda_build
zip -r ../$LAMBDA_ZIP .
cd ..

echo "☁️  Uploading Lambda Function ZIP to S3..."
aws s3 cp $LAMBDA_ZIP s3://$BUCKET/

echo "✅ Done! ZIP paths:"
echo "  Lambda Layer:   s3://$BUCKET/$LAYER_ZIP"
echo "  Lambda Package: s3://$BUCKET/$LAMBDA_ZIP"
