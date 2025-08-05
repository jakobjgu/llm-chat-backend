# === File: lambda_mcp_handler.py ===
import os
import json
import time
import uuid
import boto3
from typing import Dict, Any
from mcp_client import run_query_with_tools
from datetime import datetime, timezone
from tools import ALL_TOOLS
import tiktoken

# --- Constants ---
MAX_INPUT_TOKENS = int(os.getenv("MAX_INPUT_TOKENS", "300"))
RATE_LIMIT_SECONDS = 10
QUOTA_LIMIT = 100  # per day

# --- Globals ---
access_times = {}  # in-memory IP → timestamp

# --- token count setup --- #
MODEL = os.getenv("MODEL", "gpt-4o")
ENC = tiktoken.encoding_for_model("gpt-4o")
def count_tokens(text: str) -> int:
    return len(ENC.encode(text))


# DynamoDB setup
LOG_TABLE_NAME = os.getenv("LOG_TABLE", "InsightBotLogs")
QUOTA_TABLE_NAME = os.getenv("QUOTA_TABLE", "InsightBotQuotas")
_dynamodb = boto3.resource("dynamodb")
_log_table = _dynamodb.Table(LOG_TABLE_NAME)
_quota_table = _dynamodb.Table(QUOTA_TABLE_NAME)
s3 = boto3.client("s3")

# HTTP helper functions
def build_headers() -> Dict[str, str]:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Allow-Methods": "POST, OPTIONS"
    }

def build_success(body: Any, status: int = 200) -> Dict[str, Any]:
    return {"statusCode": status, "headers": build_headers(), "body": json.dumps(body)}

def build_error(code: str, message: str, status: int = 400) -> Dict[str, Any]:
    return {"statusCode": status, "headers": build_headers(), "body": json.dumps({"error": {"code": code, "message": message}})}

def get_start_of_today_epoch():
    now = datetime.now(timezone.utc)
    today = datetime(now.year, now.month, now.day)
    return int(today.timestamp())


# Lambda entrypoint
def lambda_handler(event, context):
    # start timing
    timing = {}
    timing["start"] = time.time()

    # Determine HTTP method (supports both REST and HTTP APIs)
    method = (
        event.get("requestContext", {})
             .get("http", {})
             .get("method")
        or event.get("httpMethod")
    )
    method = method.upper() if method else ""

    # CORS preflight
    if method == "OPTIONS":
        return build_success("", 200)

    # Only accept POST
    if method != "POST":
        return build_error("METHOD_NOT_ALLOWED", "Only POST permitted", 405)
    
    # Extract caller IP
    ip = (
        event.get("requestContext", {})
             .get("http", {})
             .get("sourceIp")
        or event.get("headers", {}).get("X-Forwarded-For", "unknown")
    )

    # Rate limit (in-memory)
    now = time.time()
    if now - access_times.get(ip, 0) < RATE_LIMIT_SECONDS:
        wait_time = int(RATE_LIMIT_SECONDS - (now - access_times[ip]))
        return build_error("RATE_LIMIT", f"You have hit the request limit. Please wait {wait_time} seconds.", 429)
    access_times[ip] = now

    # Quota check
    quota_key = {"pk": f"IP#{ip}"}
    quota_record = _quota_table.get_item(Key=quota_key).get("Item")
    reset_ts = get_start_of_today_epoch()

    if quota_record:
        if quota_record["last_reset_ts"] < reset_ts:
            _quota_table.put_item(Item={**quota_key, "daily_count": 1, "last_reset_ts": reset_ts})
        elif quota_record["daily_count"] >= QUOTA_LIMIT:
            return build_error("QUOTA_EXCEEDED", f"Daily quota exceeded. Limit: {QUOTA_LIMIT} requests/day.", 429)
        else:
            _quota_table.update_item(
                Key=quota_key,
                UpdateExpression="SET daily_count = daily_count + :inc",
                ExpressionAttributeValues={":inc": 1}
            )
    else:
        _quota_table.put_item(Item={**quota_key, "daily_count": 1, "last_reset_ts": reset_ts})

    # Parse JSON body
    try:
        payload = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return build_error("INVALID_JSON", "Request body is not valid JSON", 400)

    method = payload.get("method")
    params = payload.get("params", {})

    # 1) tools_list for debugging
    if method == "tools_list":
        tools_info = [
            {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}
            for t in ALL_TOOLS
        ]
        return build_success({"tools": tools_info})

    # 2) user_query → orchestration
    if method == "user_query":
        query = params.get("message")
        if not query:
            return build_error("INVALID_INPUT", "Missing 'message' parameter", 400)
        
        # Run the LLM + tool orchestration if token limit was not exceeded
        try:
            token_count = count_tokens(query)
            if token_count > MAX_INPUT_TOKENS:
                return {
                    "statusCode": 413,
                    "headers": build_headers(),
                    "body": json.dumps({
                    "error": {
                        "code": "INPUT_TOO_LARGE",
                        "message": (
                        f"Your message is too long ({token_count} tokens). "
                        f"Please reduce to under {MAX_INPUT_TOKENS} tokens."
                        )
                    }
                    })
                }
            answer, log = run_query_with_tools(query)
        except Exception as e:
            return build_error("INTERNAL_ERROR", str(e), 500)
        
        # Build the Dynamo item
        now = datetime.now(timezone.utc)
        item = {
        "pk": f"IP#{ip}",
        "sk": f"TS#{int(now.timestamp())}_{uuid.uuid4()}",
        "timestamp_iso": now.isoformat(),
        "user_input": query,
        "final_answer": answer,
        "model": log["model"],
        "status": log["status"],
        "max_iterations": log["max_iterations"],
        
        # summarize the mcp_client log
        "iteration_count": len(log["steps"]),
        "tool_call_count": sum(len(s["tool_calls"]) for s in log["steps"]),
        "used_tools": list({tc["tool_name"] 
                            for s in log["steps"] 
                            for tc in s["tool_calls"]}),
        "mcp_steps": log["steps"],      # full step-by-step history
        }

        # If RAG steps were run, copy over those fields if present
        for key in ("retrieved_context","retrieved_sources","retrieved_distances","retrieved_chunks"):
            if key in log:
                item[key] = log[key]

        # Write the log to DynamoDB (swallow errors so we still serve the user)
        try:
            _log_table.put_item(Item=item)
        except Exception:
            pass
        return build_success({"answer": answer})

    # Unknown method
    return build_error("UNKNOWN_METHOD", f"Unsupported method: {method}", 400)
