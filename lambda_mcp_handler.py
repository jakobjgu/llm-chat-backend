from multiprocessing import process
import os
import json
import time
import uuid
import boto3
from openai import OpenAI
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Import our RAG utilities
from utils.rag_search import get_rag_context, retrieve_relevant_chunks

# --- Constants & Config ---
MODEL = os.getenv("MODEL", "gpt-4o")
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "5"))
RATE_LIMIT_SECONDS = int(os.getenv("RATE_LIMIT_SECONDS", "10"))
QUOTA_LIMIT = int(os.getenv("QUOTA_LIMIT", "100"))

# DynamoDB tables and OpenAI key
LOG_TABLE_NAME = os.getenv("LOG_TABLE", "InsightBotLogs")
QUOTA_TABLE_NAME = os.getenv("QUOTA_TABLE", "InsightBotQuotas")
client = OpenAI(api_key=os.getenv("OPENAI_INSIGHTBOT_API_KEY"))

# --- AWS Clients ---
dynamodb = boto3.resource("dynamodb")
log_table = dynamodb.Table(LOG_TABLE_NAME)
quota_table = dynamodb.Table(QUOTA_TABLE_NAME)

# --- Globals ---
access_times: Dict[str, float] = {}

# --- Helpers ---
def get_start_of_today_epoch() -> int:
    now = datetime.now(timezone.utc)
    today = datetime(now.year, now.month, now.day)
    return int(today.timestamp())


def current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_headers() -> Dict[str, str]:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Allow-Methods": "POST, OPTIONS"
    }


def build_error(error_type: str, message: str, status: int = 400) -> Dict[str, Any]:
    return {"statusCode": status, "headers": build_headers(), "body": json.dumps({"error": {"type": error_type, "message": message}})}


def build_success(data: Any) -> Dict[str, Any]:
    return {"statusCode": 200, "headers": build_headers(), "body": json.dumps(data)}


# --- Metro DB tool implementations ---
def handle_metro_db_query(query: str) -> str:
    import duckdb
    DB_PATH = "/tmp/metro_data.duckdb"
    if not os.path.exists(DB_PATH):
        boto3.client("s3").download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
    if not query.lower().strip().startswith("select"):
        return "Only SELECT queries are permitted."
    try:
        with duckdb.connect(DB_PATH, read_only=True, config={
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
            }) as con:
            con.execute("SET home_directory = '/tmp'")
            result = con.sql(query)
            rows = result.fetchall()
            cols = [c[0] for c in result.description]
            if not rows:
                return "No results found."
            lines = [" | ".join(cols)] + [" | ".join(map(str, row)) for row in rows]
            return "\n".join(lines)
    except Exception as e:
        return f"Database query failed: {e}"


def handle_metro_db_describe() -> str:
    import duckdb
    DB_PATH = "/tmp/metro_data.duckdb"
    if not os.path.exists(DB_PATH):
        boto3.client("s3").download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
    try:
        with duckdb.connect(DB_PATH, read_only=True, config={
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
            }) as con:
            con.execute("SET home_directory = '/tmp'")
            info = []
            for (table,) in con.sql("SHOW TABLES").fetchall():
                info.append(f"Table: {table}")
                for col, typ, *_ in con.sql(f"DESCRIBE {table}").fetchall():
                    info.append(f"  - {col}: {typ}")
                info.append("")
            return "\n".join(info).strip() or "No tables found."
    except Exception as e:
        return f"Failed to describe database: {e}"


def handle_metro_quick_stats() -> str:
    import duckdb
    DB_PATH = "/tmp/metro_data.duckdb"
    if not os.path.exists(DB_PATH):
        boto3.client("s3").download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
    try:
        with duckdb.connect(DB_PATH, read_only=True, config={
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
            }) as con:
            con.execute("SET home_directory = '/tmp'")
            stats = []
            total = con.sql("SELECT COUNT(*) FROM dim_stations").fetchone()[0]
            stats.append(f"Total stations: {total}")
            busiest = con.sql("SELECT station, SUM(entries) AS total_riders FROM mart_entry_volume_by_station_and_period WHERE day_type='weekday' GROUP BY station ORDER BY total_riders DESC LIMIT 1").fetchone()
            if busiest:
                stats.append(f"Busiest station: {busiest[0]} ({busiest[1]:,.0f} riders)")
            avg = con.sql("SELECT AVG(riders) FROM mart_ridership_enriched WHERE day_type='weekday'").fetchone()[0]
            stats.append(f"Average weekday ridership: {avg:.0f}")
            return "\n".join(stats)
    except Exception as e:
        return f"Failed to get stats: {e}"


def handle_find_station(station_name: str) -> str:
    import duckdb
    DB_PATH = "/tmp/metro_data.duckdb"
    if not os.path.exists(DB_PATH):
        boto3.client("s3").download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
    try:
        with duckdb.connect(DB_PATH, read_only=True, config={
            "autoinstall_known_extensions": "false",
            "autoload_known_extensions": "false",
            }) as con:
            con.execute("SET home_directory = '/tmp'")
            rows = con.sql("SELECT station_name, station_id, line_name, lat, lon FROM dim_stations WHERE LOWER(station_name) LIKE LOWER(?) ORDER BY station_name", [f"%{station_name}%"]).fetchall()
            if not rows:
                return f"No stations matching '{station_name}'"
            hdr = "station_name | station_id | line_name | lat | lon"
            lines = [hdr] + [" | ".join(map(str,r)) for r in rows]
            return "\n".join(lines)
    except Exception as e:
        return f"Failed to find station: {e}"


# --- Tool Invocation Functions ---
def invoke_tool(name: str, args: Dict[str, Any]) -> str:
    # dispatch to your existing tool handlers
    if name == "metro_db_query":
        return handle_metro_db_query(args.get("query", ""))
    elif name == "metro_db_describe":
        return handle_metro_db_describe()
    elif name == "metro_quick_stats":
        return handle_metro_quick_stats()
    elif name == "metro_find_station":
        return handle_find_station(args.get("station_name", ""))
    else:
        return f"Unknown tool: {name}"


# --- Main Processing Function ---
def process_query(query: str, user_ip: str, max_iterations: int = MAX_ITERATIONS) -> str:
    """Process a query using OpenAI with tool-calling, structured logging, and fallback summarization."""

    schema = handle_metro_db_describe()
    logger.info("metrodb schema: %s ", schema)

    # Initialize conversation and logs
    messages: List[Dict[str,Any]] = [
        {
            "role": "system",
            "content": (
                "You have access to a DuckDB database `metro_data.duckdb`. "
                "Here is its schema:\n\n" + schema + 
                "\n\nWhen you generate SQL, use exactly these table and column names."
            )
        },
        {"role": "user", "content": query}
    ]
    log: Dict[str, Any] = {
        "timestamp": current_timestamp(),
        "original_query": query,
        "model": MODEL,
        "max_iterations": max_iterations,
        "iteration_count": 0,
        "tool_call_count": 0,
        "steps": [],
        "final_answer": None,
        "status": None
    }
    total_tool_calls = 0

    # Define tools for function-calling
    tools = [
        {
            "type": "function",
            "function": {
                "name": "metro_db_query",
                "description": "Run SQL on metro_data.duckdb",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "The SQL query to execute"}
                    },
                    "required": ["query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "metro_db_describe",
                "description": "List tables and columns in the metro_data.duckdb database",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "metro_quick_stats",
                "description": "Get quick usage statistics for the DC Metro system",
                "parameters": {
                    "type": "object",
                    "properties": {}
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "metro_find_station",
                "description": "Retrieve detailed info for a station by name",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "station_name": {
                            "type": "string",
                            "description": "Exact or partial station name"
                        }
                    },
                    "required": ["station_name"]
                }
            }
        }
    ]

    # Iterative tool-calling loop
    for itr in range(1, max_iterations+1):
        step = {
            "iteration": itr,
            "timestamp": current_timestamp(),
            "model_response": {
                "content": None,
                "proposed_tools": []
            },
            "tool_calls": []
        }
        # Call the model
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )
        msg = response.choices[0].message
        content = getattr(msg, "content", "") or ""
        
        # capture any tool_calls the model proposed
        proposed = []
        for tc in getattr(msg, "tool_calls", []) or []:
            proposed.append({"name": tc.function.name,
                            "arguments": json.loads(tc.function.arguments)})
        step["model_response"] = {
            "content": content,
            "proposed_tools": proposed,
            "timestamp": current_timestamp()
        }
        
        # Re-append the assistant message *with* its tool_calls
        messages.append({
            "role": "assistant",
            "content": content,
            "tool_calls": getattr(msg, "tool_calls", []) or []
        })

        # Tool calls list
        tool_calls = getattr(msg, "tool_calls", []) or []
        if tool_calls:
            for tc in tool_calls:
                total_tool_calls += 1
                name = tc.function.name
                args = json.loads(tc.function.arguments)
                logger.info("Tool invocation: %s with args %s", name, args)
                try:
                    result = invoke_tool(name, args)
                except Exception as e:
                    result = f"Tool {name} raised: {e}"
                
                # log tool call
                step["tool_calls"].append({
                    "tool_name": name,
                    "arguments": args,
                    "result": result,
                    "timestamp": current_timestamp()
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result
                })
            log["steps"].append(step)
            continue  # next iteration
        
        # No tools: final answer
        log.update({
            "iteration_count": itr,
            "tool_call_count": total_tool_calls,
            "final_answer": content,
            "status": "success"
        })
        log["steps"].append(step)
        break

    else:
        # Fallback summarization
        log["status"] = "max_iterations_reached"
        messages.insert(0, {"role": "system", "content":
            "Summarize the best possible answer based on prior tool responses."}
        )
        final_resp = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=tools,
            tool_choice="none"
        )
        final_answer = final_resp.choices[0].message.content or ""
        log["final_answer"] = final_answer
        log.update({"iteration_count": max_iterations, "tool_call_count": total_tool_calls})

    # Persist log to DynamoDB
    log_table.put_item(Item={"sk": f"TS#{uuid.uuid4()}", "pk": f"IP#{user_ip}", **log})
    return log["final_answer"]


# --- API Gateway / Lambda entrypoint ---
def lambda_handler(event, context):

    ip = event.get("headers", {}).get("X-Forwarded-For", "unknown")

    # 1) CORS preflight
    method = (
        event.get("requestContext", {})
             .get("http", {})
             .get("method")
        or event.get("httpMethod", "")
    ).upper()
    if method == "OPTIONS":
        return {"statusCode": 200, "headers": build_headers(), "body": ""}

    # 2) Only POST allowed
    if method != "POST":
        return build_error("METHOD_NOT_ALLOWED",
                           "Only POST and OPTIONS allowed", 405)

    # 3) Parse out the MCP envelope
    try:
        payload = json.loads(event.get("body", "{}"))
    except Exception as e:
        return build_error("INVALID_JSON", f"Body parse error: {e}", 400)

    if payload.get("method") != "user_query":
        return build_error("UNKNOWN_METHOD",
                           f"Unsupported method: {payload.get('method')}", 400)

    query = payload.get("params", {}).get("message")
    if not query:
        return build_error("INVALID_INPUT", "Missing 'message' param", 400)

    # 4) Delegate to your process_query() function
    try:
        answer = process_query(query, max_iterations=MAX_ITERATIONS, user_ip=ip)
        return build_success({"answer": answer})
    except Exception as e:
        # catch any downstream errors
        return build_error("INTERNAL_ERROR", str(e), 500)

