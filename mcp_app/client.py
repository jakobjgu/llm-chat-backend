import asyncio
import json
from contextlib import AsyncExitStack
from typing import Any, Dict, List
import os
import sys
from datetime import datetime, timezone

import nest_asyncio
from dotenv import load_dotenv, find_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import AsyncOpenAI

# Dynamically resolve repo root based on current file location
current_dir = os.path.dirname(os.path.abspath(__file__))
repo_root = os.path.abspath(os.path.join(current_dir, ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

DATA_DIR = os.path.join(repo_root, "data", "logs")

def current_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()

# Load .env
load_dotenv(find_dotenv())

# Global variables to store session state
session = None
exit_stack = AsyncExitStack()
openai_client = AsyncOpenAI()
model = "gpt-4o"
stdio = None
write = None

# Apply nest_asyncio to allow nested event loops (needed for Jupyter/IPython)
nest_asyncio.apply()


async def connect_to_server(server_script_path: str = "server.py"):
    """Connect to an MCP server.

    Args:
        server_script_path: Path to the server script.
    """
    global session, stdio, write, exit_stack

    # Server configuration
    server_params = StdioServerParameters(
        command="python",
        args=[server_script_path],
    )

    # Connect to the server
    stdio_transport = await exit_stack.enter_async_context(stdio_client(server_params))
    stdio, write = stdio_transport
    session = await exit_stack.enter_async_context(ClientSession(stdio, write))

    # Initialize the connection
    await session.initialize()

    # # List available tools
    # tools_result = await session.list_tools()
    # print("\nConnected to server with tools:")
    # for tool in tools_result.tools:
    #     print(f"  - {tool.name}: {tool.description}")

async def get_mcp_tools() -> List[Dict[str, Any]]:
    """Get available tools from the MCP server in OpenAI format.

    Returns:
        A list of tools in OpenAI format.
    """
    global session

    tools_result = await session.list_tools()
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.inputSchema,
            },
        }
        for tool in tools_result.tools
    ]

async def call_tool(tool_name: str, **kwargs):
    if not session:
        raise RuntimeError("MCP session is not initialized. Call connect_to_server first.")
    
    result = await session.call_tool(tool_name, arguments=kwargs)
    return result.content[0].text  # Assuming single text content


async def process_query(query: str, max_iterations: int = 5) -> str:
    """Process a query using OpenAI + MCP tools, with structured logging and fallback summarization."""
    global session, openai_client, model

    tools = await get_mcp_tools()
    messages = [{"role": "user", "content": query}]
    iteration = 0
    total_tool_calls = 0

    log = {
        "timestamp": current_timestamp(),
        "original_query": query,
        "model": model,
        "max_iterations": max_iterations,
        "iteration_count": 0,
        "tool_call_count": 0,
        "steps": [],
        "final_answer": None,
        "status": None
    }

    while iteration < max_iterations:
        iteration += 1
        step_log = {
            "iteration": iteration,
            "timestamp": current_timestamp(),
            "model_response": None,
            "tool_calls": []
        }

        # Ask the LLM for the next step (potential tool calls)
        response = await openai_client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        assistant_message = response.choices[0].message
        step_log["model_response"] = {
            "content": assistant_message.content,
            "timestamp": current_timestamp()
        }
        messages.append(assistant_message)

        if assistant_message.tool_calls:
            for tool_call in assistant_message.tool_calls:
                total_tool_calls += 1
                tool_name = tool_call.function.name
                arguments = json.loads(tool_call.function.arguments)

                result = await session.call_tool(tool_name, arguments=arguments)
                tool_result = result.content[0].text

                if "DEBUG_EXIT" in tool_result:
                    log["status"] = "debug_exit"
                    log["final_answer"] = tool_result
                    return tool_result

                # Log tool call details
                step_log["tool_calls"].append({
                    "tool_name": tool_name,
                    "arguments": arguments,
                    "result": tool_result,
                    "timestamp": current_timestamp()
                })

                # Feed the tool result back to the model
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": tool_result,
                })

        else:
            # No tool calls suggested → treat as final answer
            log["steps"].append(step_log)
            log.update({
                "final_answer": assistant_message.content or "",
                "status": "success"
            })
            break

        log["steps"].append(step_log)

    # If max iterations reached without a final answer
    if log["status"] is None:
        log["status"] = "max_iterations_reached"

        messages.insert(0, {
            "role": "system",
            "content": "You have reached the tool call limit. Based on prior tool responses, summarize your best possible answer to the user's original question."
        })

        final_response = await openai_client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice="none",
        )
        final_answer = final_response.choices[0].message.content or ""
        log["final_answer"] = final_answer

    # Update meta
    log["iteration_count"] = iteration
    log["tool_call_count"] = total_tool_calls

    await save_log(log)

    return log["final_answer"]


async def save_log(log: dict):
    """Save a structured log to a daily JSONL file."""
    os.makedirs(DATA_DIR, exist_ok=True)
    day_string = datetime.now(timezone.utc).strftime("%Y%m%d")
    filename = f"query_logs_{day_string}.jsonl"
    filepath = os.path.join(DATA_DIR, filename)

    with open(filepath, "a") as f:
        f.write(json.dumps(log) + "\n")

    print(f"Appended log to: {filepath}")


async def cleanup():
    """Clean up resources."""
    await exit_stack.aclose()

async def main():
    """Main entry point for the client."""
    server_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "server.py"))
    await connect_to_server(server_path)

    try:
        print("\n--- Available Tools ---")
        tools = await get_mcp_tools()
        for tool in tools:
            func = tool['function']
            print(f"- {func['name']}: {func['description'].strip()}")

        # query = "Our business currently has no anti-corruption policies and procedures in place. What can we do to change that and how will it benefit sustainability?"
        query = "Our business works in the coffee sector in Kenya with an annual export volume of about 200 60kg bags of green unroasted beans. How does that compare to the Kenyan domestic overall export, and the regional coffee production volume?"
        print(f"\nQuery: {query}")
        response = await process_query(query)
        print(f"\nResponse: {response}")


    finally:
        await cleanup()


if __name__ == "__main__":
    asyncio.run(main())
