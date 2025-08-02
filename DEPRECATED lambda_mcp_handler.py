import os
import json
import time
import uuid
import boto3
from openai import OpenAI
from datetime import datetime, timezone
from typing import Dict, Any, Optional

# Import our RAG utilities
from utils.rag_search import get_rag_context, retrieve_relevant_chunks

# --- Constants ---
MODEL = "gpt-4o"
MODEL_MAX_TOKENS = 8192
MAX_RESPONSE_TOKENS = 300
MAX_INPUT_TOKENS = MODEL_MAX_TOKENS - MAX_RESPONSE_TOKENS
RATE_LIMIT_SECONDS = 10
QUOTA_LIMIT = 100  # per day

# --- Configuration ---
S3_BUCKET = "insightdatallc.com"
S3_DUCK_KEY = "rag_embeddings.duckdb"
DUCK_LOCAL_PATH = "/tmp/rag_embeddings.duckdb"

# --- Clients ---
dynamodb = boto3.resource("dynamodb")
log_table = dynamodb.Table("InsightBotLogs")
quota_table = dynamodb.Table("InsightBotQuotas")
client = OpenAI(api_key=os.getenv("OPENAI_INSIGHTBOT_API_KEY"))

# --- Globals ---
access_times = {}  # in-memory IP → timestamp

# --- Helpers ---
def get_start_of_today_epoch():
    now = datetime.now(timezone.utc)
    today = datetime(now.year, now.month, now.day)
    return int(today.timestamp())

def build_headers():
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Allow-Methods": "POST, OPTIONS"
    }

def build_error(error_type: str, message: str, status: int = 400):
    return {
        "statusCode": status,
        "headers": build_headers(),
        "body": json.dumps({
            "error": {
                "type": error_type,
                "message": message
            }
        })
    }

def build_success(data: Any):
    return {
        "statusCode": 200,
        "headers": build_headers(),
        "body": json.dumps(data)
    }

# --- Debug wrapper for event -> method/route detection ---
def extract_method_and_route(event: Dict[str, Any]) -> (str, str):
    # Log raw event for debugging
    print("DEBUG raw event:", json.dumps(event))

    # Try HTTP API v2
    method = (
        event.get("requestContext", {})
             .get("http", {})
             .get("method")
        or event.get("httpMethod")
        or ""
    ).upper()

    route_key = (
        event.get("routeKey")
        or f"{method} {event.get('rawPath', event.get('path', ''))}"
    )
    print(f"DEBUG method={method}, routeKey={route_key}")
    return method, route_key

def handle_metro_db_query(query: str) -> str:
    """Handle metro database queries."""
    import duckdb
    
    DB_PATH = "/tmp/metro_data.duckdb"
    
    # Download metro data from S3 if not exists
    if not os.path.exists(DB_PATH):
        s3 = boto3.client("s3")
        try:
            s3.download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
        except Exception as e:
            return f"Failed to download metro database: {e}"
    
    if not query.lower().strip().startswith("select"):
        return "Only SELECT queries are permitted."
    
    try:
        with duckdb.connect(DB_PATH, read_only=True) as con:
            result = con.sql(query)
            rows = result.fetchall()
            columns = [c[0] for c in result.description]
            
            if not rows:
                return "No results found."
            
            output = [" | ".join(columns)]
            output += [" | ".join(map(str, row)) for row in rows]
            return "\n".join(output)
    except Exception as e:
        return f"Database query failed: {e}"

def handle_metro_db_describe() -> str:
    """Describe the metro database structure."""
    import duckdb
    
    DB_PATH = "/tmp/metro_data.duckdb"
    
    # Download metro data from S3 if not exists
    if not os.path.exists(DB_PATH):
        s3 = boto3.client("s3")
        try:
            s3.download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
        except Exception as e:
            return f"Failed to download metro database: {e}"
    
    try:
        with duckdb.connect(DB_PATH, read_only=True) as con:
            tables = con.sql("SHOW TABLES").fetchall()
            if not tables:
                return "No tables found in the database."
            
            lines = []
            for (table,) in tables:
                lines.append(f"Table: {table}")
                for col_name, col_type, *_ in con.sql(f"DESCRIBE {table}").fetchall():
                    lines.append(f"  - {col_name}: {col_type}")
                lines.append("")
            return "\n".join(lines).strip()
    except Exception as e:
        return f"Failed to describe database: {e}"

def handle_metro_quick_stats() -> str:
    """Get quick statistics about the DC Metro system."""
    import duckdb
    
    DB_PATH = "/tmp/metro_data.duckdb"
    
    # Download metro data from S3 if not exists
    if not os.path.exists(DB_PATH):
        s3 = boto3.client("s3")
        try:
            s3.download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
        except Exception as e:
            return f"Failed to download metro database: {e}"
    
    try:
        with duckdb.connect(DB_PATH, read_only=True) as con:
            stats = []
            
            # Total stations
            total_stations = con.sql("SELECT COUNT(*) FROM dim_stations").fetchone()[0]
            stats.append(f"Total stations: {total_stations}")
            
            # Metro lines
            lines = con.sql("SELECT DISTINCT line_name FROM dim_stations ORDER BY line_name").fetchall()
            line_names = [line[0] for line in lines]
            stats.append(f"Metro lines: {', '.join(line_names)}")
            
            # Busiest station by entry volume
            busiest_entry = con.sql("""
                SELECT station_name, SUM(riders) as total_entries
                FROM mart_entry_volume_by_station_and_period
                WHERE day_type = 'weekday'
                GROUP BY station_name
                ORDER BY total_entries DESC
                LIMIT 1
            """).fetchone()
            if busiest_entry:
                stats.append(f"Busiest station (entries): {busiest_entry[0]} ({busiest_entry[1]:,.0f} riders)")
            
            # Average weekday ridership
            avg_ridership = con.sql("""
                SELECT AVG(riders) as avg_riders
                FROM mart_ridership_enriched
                WHERE day_type = 'weekday'
            """).fetchone()[0]
            stats.append(f"Average weekday ridership per trip: {avg_ridership:.0f} riders")
            
            # Peak time ridership
            peak_ridership = con.sql("""
                SELECT ent_time_period, SUM(riders) as total_riders
                FROM mart_ridership_enriched
                WHERE day_type = 'weekday'
                GROUP BY ent_time_period
                ORDER BY total_riders DESC
                LIMIT 1
            """).fetchone()
            if peak_ridership:
                stats.append(f"Peak ridership time: {peak_ridership[0]} ({peak_ridership[1]:,.0f} riders)")
            
            return "\n".join(stats)
            
    except Exception as e:
        return f"Failed to get metro stats: {e}"

def handle_find_station(station_name: str) -> str:
    """Find station information by name."""
    import duckdb
    
    DB_PATH = "/tmp/metro_data.duckdb"
    
    # Download metro data from S3 if not exists
    if not os.path.exists(DB_PATH):
        s3 = boto3.client("s3")
        try:
            s3.download_file("insightdatallc.com", "metro_data.duckdb", DB_PATH)
        except Exception as e:
            return f"Failed to download metro database: {e}"
    
    try:
        with duckdb.connect(DB_PATH, read_only=True) as con:
            result = con.sql("""
                SELECT station_name, station_id, line_name, lat, lon
                FROM dim_stations
                WHERE LOWER(station_name) LIKE LOWER(?)
                ORDER BY station_name
            """, [f"%{station_name}%"]).fetchall()
            
            if not result:
                return f"No stations found matching '{station_name}'"
            
            output = ["station_name | station_id | line_name | lat | lon"]
            for row in result:
                output.append(" | ".join(map(str, row)))
            
            return "\n".join(output)
            
    except Exception as e:
        return f"Failed to find station: {e}"

def handle_user_query(message: str) -> Dict[str, Any]:
    # 1) declare your tool specs for function-calling
    functions = [
        {
            "name": "tools_list",
            "description": "List available tools",
            "parameters": {
                "type": "object",
                "properties": {}
            },
        },
        {
            "name": "tools_call",
            "description": "Invoke a specific tool",
            "parameters": {
                "type": "object",
                "properties": {
                    "tool":   {"type": "string"},
                    "args":   {"type": "object"}
                },
                "required": ["tool", "args"]
            },
        },
        # … add any other tool defs you want the model to see …
    ]

    # 2) call the model with function‐calling enabled
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role":"user", "content": message}],
        functions=functions,
        function_call="auto"  # let the model decide
    )
    msg = response.choices[0].message

    # 3a) if the model wants to call a tool, dispatch it
    fn_call = getattr(msg, "function_call", None)
    if fn_call:
        name = fn_call.name
        args = json.loads(fn_call.arguments)
        # invoke your tools_call handler directly
        return handle_mcp_request({
            "body": json.dumps({
                "method": "tools_call",
                "params": {"tool": name, "args": args}
            })
        })

    # 3b) otherwise just return the content
    return build_success({"answer": msg.content})

def handle_mcp_request(event: Dict[str, Any]) -> Dict[str, Any]:
    """Handle MCP protocol requests."""
    try:
        # Parse the request
        body = json.loads(event.get("body", "{}"))
        method = body.get("method")
        params = body.get("params", {})
        
        # Rate limiting
        ip = event.get("headers", {}).get("X-Forwarded-For", "unknown")
        now = time.time()
        if now - access_times.get(ip, 0) < RATE_LIMIT_SECONDS:
            wait_time = int(RATE_LIMIT_SECONDS - (now - access_times[ip]))
            return build_error("RATE_LIMIT", f"You have hit the request limit. Please wait {wait_time} seconds.", 429)
        access_times[ip] = now
        
        # Quota check
        quota_key = {"pk": f"IP#{ip}"}
        quota_record = quota_table.get_item(Key=quota_key).get("Item")
        reset_ts = get_start_of_today_epoch()

        if quota_record:
            if quota_record["last_reset_ts"] < reset_ts:
                quota_table.put_item(Item={**quota_key, "daily_count": 1, "last_reset_ts": reset_ts})
            elif quota_record["daily_count"] >= QUOTA_LIMIT:
                return build_error("QUOTA_EXCEEDED", f"Daily quota exceeded. Limit: {QUOTA_LIMIT} requests/day.", 429)
            else:
                quota_table.update_item(
                    Key=quota_key,
                    UpdateExpression="SET daily_count = daily_count + :inc",
                    ExpressionAttributeValues={":inc": 1}
                )
        else:
            quota_table.put_item(Item={**quota_key, "daily_count": 1, "last_reset_ts": reset_ts})
        
        # Handle different MCP methods
        if method == "tools_list":
            return build_success({
                "jsonrpc": "2.0",
                "id": body.get("id"),
                "result": {
                    "tools": [
                        {
                            "name": "retrieve_insightbot_context",
                            "description": "Retrieve relevant context from InsightBot's knowledge base",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "user_query": {"type": "string"},
                                    "top_k": {"type": "integer", "default": 3},
                                    "similarity_threshold": {"type": "number", "default": 0.0}
                                },
                                "required": ["user_query"]
                            }
                        },
                        {
                            "name": "search_insightbot_knowledge",
                            "description": "Search InsightBot's knowledge base with detailed results",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "user_query": {"type": "string"},
                                    "top_k": {"type": "integer", "default": 5},
                                    "include_scores": {"type": "boolean", "default": True}
                                },
                                "required": ["user_query"]
                            }
                        },
                        {
                            "name": "get_insightbot_topics",
                            "description": "Get overview of topics covered in knowledge base",
                            "inputSchema": {
                                "type": "object",
                                "properties": {}
                            }
                        },
                        {
                            "name": "metro_db_query",
                            "description": "Run read-only SELECT statements on metro_data.duckdb",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "query": {"type": "string"}
                                },
                                "required": ["query"]
                            }
                        },
                        {
                            "name": "describe_metro_database",
                            "description": "List every table and its columns in metro_data.duckdb",
                            "inputSchema": {
                                "type": "object",
                                "properties": {}
                            }
                        },
                        {
                            "name": "get_metro_quick_stats",
                            "description": "Get quick statistics about the DC Metro system",
                            "inputSchema": {
                                "type": "object",
                                "properties": {}
                            }
                        },
                        {
                            "name": "find_station_by_name",
                            "description": "Find station information by name (partial match supported)",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "station_name": {"type": "string"}
                                },
                                "required": ["station_name"]
                            }
                        }
                    ]
                }
            })
        
        elif method == "tools_call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            
            if tool_name == "retrieve_insightbot_context":
                user_query = arguments.get("user_query")
                top_k = arguments.get("top_k", 3)
                similarity_threshold = arguments.get("similarity_threshold", 0.0)
                
                if not user_query:
                    return build_error("INVALID_INPUT", "user_query is required")
                
                context = get_rag_context(
                    query=user_query,
                    top_k=top_k,
                    similarity_threshold=similarity_threshold
                )
                
                return build_success({
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": context if context.strip() else "No relevant context found."
                            }
                        ]
                    }
                })
            
            elif tool_name == "search_insightbot_knowledge":
                user_query = arguments.get("user_query")
                top_k = arguments.get("top_k", 5)
                include_scores = arguments.get("include_scores", True)
                
                if not user_query:
                    return build_error("INVALID_INPUT", "user_query is required")
                
                chunks = retrieve_relevant_chunks(user_query, top_k=top_k)
                
                if not chunks:
                    result_text = "No relevant documents found in the knowledge base."
                else:
                    output = []
                    for idx, (source, chunk, score) in enumerate(chunks, 1):
                        snippet = chunk.strip().replace("\n", " ")
                        if len(snippet) > 300:
                            snippet = snippet[:300] + "..."
                        
                        if include_scores:
                            output.append(f"{idx}. Score: {score:.4f} | Source: {source}\nSnippet: {snippet}\n")
                        else:
                            output.append(f"{idx}. Source: {source}\nSnippet: {snippet}\n")
                    
                    result_text = "\n".join(output)
                
                return build_success({
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result_text
                            }
                        ]
                    }
                })
            
            elif tool_name == "get_insightbot_topics":
                topics = """InsightBot's knowledge base covers the following topics:

1. DC Metro Graph Project
   - Traffic patterns and ridership data
   - Station details and connectivity
   - Metro system analysis and insights

2. Stock Index Forecasting Project
   - Economic indicators and their impact
   - Modeling choices and methodologies
   - S&P 500 forecasting techniques

3. Related Insight Data LLC Work
   - Web scraping projects
   - Data analysis methodologies
   - Project documentation and insights

All queries should be related to these topics. For questions outside this scope, 
InsightBot will politely redirect users to these supported areas."""
                
                return build_success({
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": topics
                            }
                        ]
                    }
                })
            
            elif tool_name == "metro_db_query":
                query = arguments.get("query")
                
                if not query:
                    return build_error("INVALID_INPUT", "query is required")
                
                result = handle_metro_db_query(query)
                
                return build_success({
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result
                            }
                        ]
                    }
                })
            
            elif tool_name == "describe_metro_database":
                result = handle_metro_db_describe()
                
                return build_success({
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result
                            }
                        ]
                    }
                })
            
            elif tool_name == "get_metro_quick_stats":
                result = handle_metro_quick_stats()
                
                return build_success({
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result
                            }
                        ]
                    }
                })
            
            elif tool_name == "find_station_by_name":
                station_name = arguments.get("station_name")
                
                if not station_name:
                    return build_error("INVALID_INPUT", "station_name is required")
                
                result = handle_find_station(station_name)
                
                return build_success({
                    "jsonrpc": "2.0",
                    "id": body.get("id"),
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": result
                            }
                        ]
                    }
                })
            
            else:
                return build_error("UNKNOWN_TOOL", f"Unknown tool: {tool_name}")
        
        # NEW: default “user_query” method
        elif method == "user_query":
            return handle_user_query(params.get("message", ""))
        
        else:
            return build_error("UNKNOWN_METHOD", f"Unknown method: {method}")
    
    except Exception as e:
        return build_error("INTERNAL_ERROR", f"Internal server error: {str(e)}", 500)

def handle_request(event: Dict[str, Any]) -> Dict[str, Any]:
    """Main request handler."""
    # Handle CORS preflight
    if event.get("httpMethod") == "OPTIONS":
        return {
            "statusCode": 200,
            "headers": build_headers(),
            "body": ""
        }
    
    # Handle MCP requests
    if event.get("httpMethod") == "POST":
        return handle_mcp_request(event)
    
    return build_error("METHOD_NOT_ALLOWED", "Only POST and OPTIONS methods are allowed", 405)

# AWS Lambda entrypoint
# def lambda_handler(event, context):
#     return handle_request(event) 

def lambda_handler(event, context):
    method, route_key = extract_method_and_route(event)

    # CORS preflight
    if method == "OPTIONS":
        return {
            "statusCode": 200,
            "headers": build_headers(),
            "body": ""
        }

    # Only allow POST on this route
    if route_key != "POST /insightbot-mcp-rag":
        return build_error("METHOD_NOT_ALLOWED", "Only POST and OPTIONS methods are allowed", 405)

    # Delegate POST to MCP handler
    return handle_mcp_request(event)