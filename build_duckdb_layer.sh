#!/usr/bin/env bash
set -e

# Resolve directories relative to this script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
LAYER_ROOT="$PROJECT_ROOT/duckdb_layer"
PY_DIR="$LAYER_ROOT/python"

# Debug prints to verify paths
echo "DEBUG: SCRIPT_DIR=$SCRIPT_DIR"
echo "DEBUG: PROJECT_ROOT=$PROJECT_ROOT"
echo "DEBUG: LAYER_ROOT=$LAYER_ROOT"
echo "DEBUG: PY_DIR=$PY_DIR"

# Clean and prep host folders
rm -rf "$LAYER_ROOT"
mkdir -p "$PY_DIR"

# Build DuckDB layer inside SAM build image
# Mount project root so the container can write to duckdb_layer/python
docker run --rm \
  -v "$PROJECT_ROOT":/project \
  -w /project \
  public.ecr.aws/sam/build-python3.11:latest \
  bash -c "\
    pip install --upgrade pip && \
    pip install duckdb==1.2.2 \
      --no-deps \
      --only-binary=:all: \
      -t duckdb_layer/python \
  "

# Zip: ensure the root of the ZIP contains the python/ folder
pushd "$LAYER_ROOT" >/dev/null
zip -r9 duckdb_layer.zip python
popd >/dev/null

# Publish the new layer and print ARN
aws lambda publish-layer-version \
  --layer-name duckdb-layer \
  --zip-file fileb://"$LAYER_ROOT/duckdb_layer.zip" \
  --compatible-runtimes python3.11 \
  --query LayerVersionArn \
  --output text
