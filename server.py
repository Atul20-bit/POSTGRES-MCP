import asyncio
import json
import logging
import os
import sys
import signal
from datetime import datetime, date
from dotenv import load_dotenv
import psycopg2
import psycopg2.extras
import decimal

from contextlib import AsyncExitStack

import mcp.server.stdio
from google.adk.tools.function_tool import FunctionTool
from google.adk.tools.mcp_tool.conversion_utils import adk_to_mcp_tool_type
from mcp import types as mcp_types
from mcp.server.lowlevel import NotificationOptions, Server
from mcp.server.models import InitializationOptions

# Load .env
load_dotenv()

# Logging setup
LOG_FILE_PATH = os.path.join(os.path.dirname(__file__), "mcp_pg_server.log")
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s",
    handlers=[logging.FileHandler(LOG_FILE_PATH, mode="w")],
)

# JSON Encoder
class DateTimeEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        elif isinstance(obj, decimal.Decimal):
            return float(obj)
        return super().default(obj)

# DB Connect
def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("PG_HOST"),
        port=os.getenv("PG_PORT", 5432),
        dbname=os.getenv("PG_NAME"),
        user=os.getenv("PG_USER"),
        password=os.getenv("PG_PASSWORD"),
        cursor_factory=psycopg2.extras.RealDictCursor,
    )

# Tool: List Tables
def list_db_tables(dummy_param: str) -> dict:
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';")
        tables = [row["table_name"] for row in cursor.fetchall()]
        return {"success": True, "message": "Tables listed successfully.", "tables": tables}
    except Exception as e:
        logging.error(f"Error listing tables: {e}", exc_info=True)
        return {"success": False, "message": f"Error listing tables: {e}", "tables": []}
    finally:
        conn.close()

# Tool: Table Schema
def get_table_schema(table_name: str) -> dict:
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = %s
        """, (table_name,))
        schema_info = cursor.fetchall()
        if not schema_info:
            raise ValueError(f"Table '{table_name}' not found.")
        columns = [{"name": row["column_name"], "type": row["data_type"]} for row in schema_info]
        return {"table_name": table_name, "columns": columns}
    except Exception as e:
        logging.error(f"Error getting schema for table {table_name}: {e}", exc_info=True)
        return {"success": False, "message": f"Schema error: {e}"}
    finally:
        conn.close()

# Tool: Query Table
def query_db_table(table_name: str, columns: str, condition: str) -> list[dict]:
    logging.info(f"Querying table through agent: {table_name}, columns: {columns}, condition: {condition}")
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        query = f"SELECT {columns} FROM {table_name}"
        if condition:
            query += f" WHERE {condition}"
        query += ";"
        logging.debug(f"Executing query: {query}")
        cursor.execute(query)
        results = cursor.fetchall()
        return results
    except Exception as e:
        logging.error(f"Query execution failed: {e}", exc_info=True)
        raise ValueError(f"Query error: {e}")
    finally:
        if conn:
            try:
                conn.close()
            except Exception as e:
                logging.warning(f"Error closing database connection: {e}")

# Tool: Insert
def insert_data(table_name: str, data: dict) -> dict:
    if not data:
        return {"success": False, "message": "No data provided for insertion."}
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        columns = ", ".join(data.keys())
        placeholders = ", ".join(["%s"] * len(data))
        values = tuple(data.values())
        query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders}) RETURNING id"
        logging.debug(f"Insert Query: {query} with values {values}")
        cursor.execute(query, values)
        inserted_id = cursor.fetchone()["id"]
        conn.commit()
        return {"success": True, "message": f"Inserted. Row ID: {inserted_id}", "row_id": inserted_id}
    except Exception as e:
        conn.rollback()
        logging.error(f"Insertion error: {e}", exc_info=True)
        return {"success": False, "message": f"Insertion error: {e}"}
    finally:
        conn.close()

# Tool: Delete
def delete_data(table_name: str, condition: str) -> dict:
    if not condition.strip():
        return {"success": False, "message": "Condition required for safety."}
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        query = f"DELETE FROM {table_name} WHERE {condition}"
        logging.debug(f"Delete Query: {query}")
        cursor.execute(query)
        rows_deleted = cursor.rowcount
        conn.commit()
        return {"success": True, "message": f"{rows_deleted} row(s) deleted.", "rows_deleted": rows_deleted}
    except Exception as e:
        conn.rollback()
        logging.error(f"Deletion error: {e}", exc_info=True)
        return {"success": False, "message": f"Deletion error: {e}"}
    finally:
        conn.close()

# MCP Server Setup
app = Server("postgresql-db-mcp-server")

ADK_DB_TOOLS = {
    "list_db_tables": FunctionTool(func=list_db_tables),
    "get_table_schema": FunctionTool(func=get_table_schema),
    "query_db_table": FunctionTool(func=query_db_table),
    "insert_data": FunctionTool(func=insert_data),
    "delete_data": FunctionTool(func=delete_data),
}

@app.list_tools()
async def list_mcp_tools() -> list[mcp_types.Tool]:
    logging.info("MCP: Received list_tools request.")
    tools = []
    for name, tool in ADK_DB_TOOLS.items():
        tool.name = tool.name or name
        tools.append(adk_to_mcp_tool_type(tool))
    return tools

@app.call_tool()
async def call_mcp_tool(name: str, arguments: dict, session_id: str = None):
    logging.info(f"[Session Check] Tool: {name}, Session ID: {session_id}")
    logging.info(f"MCP: Tool call - {name}, args: {arguments}")
    print(f"[DEBUG] Tool call: {name}, args: {arguments}", file=sys.stderr, flush=True)
    
    try:
        if name not in ADK_DB_TOOLS:
            error_msg = f"Tool '{name}' not found."
            logging.error(error_msg)
            return [mcp_types.TextContent(type="text", text=json.dumps({"success": False, "message": error_msg}))]
        
        # Add timeout protection for tool execution
        try:
            result = await asyncio.wait_for(
                ADK_DB_TOOLS[name].run_async(args=arguments, tool_context=None),
                timeout=30.0  # 30 second timeout
            )
            logging.info(f"Tool '{name}' executed successfully")
            return [mcp_types.TextContent(type="text", text=json.dumps(result, indent=2, cls=DateTimeEncoder))]
        except asyncio.TimeoutError:
            error_msg = f"Tool '{name}' execution timed out after 30 seconds"
            logging.error(error_msg)
            return [mcp_types.TextContent(type="text", text=json.dumps({"success": False, "message": error_msg}))]
        except Exception as tool_error:
            error_msg = f"Tool '{name}' execution failed: {str(tool_error)}"
            logging.error(error_msg, exc_info=True)
            return [mcp_types.TextContent(type="text", text=json.dumps({"success": False, "message": error_msg}))]
            
    except Exception as e:
        error_msg = f"Tool execution error: {str(e)}"
        logging.error(error_msg, exc_info=True)
        return [mcp_types.TextContent(type="text", text=json.dumps({"success": False, "message": error_msg}))]

#Refactored MCP Server Entry using AsyncExitStack
async def run_mcp_stdio_server():
    logging.info("MCP stdio server: initializing...")
    read_stream = None
    write_stream = None
    
    try:
        async with AsyncExitStack() as stack:
            # Create stdio streams with proper error handling
            try:
                read_stream, write_stream = await stack.enter_async_context(
                    mcp.server.stdio.stdio_server() 
                )
                logging.info(f"MCP stdio server started with read_stream: {read_stream}, write_stream: {write_stream}")
            except Exception as e:
                logging.critical(f"Failed to create stdio streams: {e}", exc_info=True)
                return

            try:
                logging.info("Running MCP server...")
                # Check for shutdown signal before starting
                if shutdown_event.is_set():
                    logging.info("Shutdown signal received before server start")
                    return
                    
                await app.run(
                    read_stream,
                    write_stream,
                    InitializationOptions(
                        server_name=app.name,
                        server_version="0.1.0",
                        capabilities=app.get_capabilities(
                            notification_options=NotificationOptions(),
                            experimental_capabilities={},
                        ),
                    ),
                )
                logging.info("MCP server run completed successfully.")
            except* Exception as e:
                logging.critical(f"MCP server run failed: {e}", exc_info=True)
                # Don't re-raise here to allow proper cleanup
            except* Exception as eg:
                for ex in eg.exceptions:
                    logging.critical(f"[MCP TaskGroup Error] {type(ex).__name__}: {ex}", exc_info=True)
                # Don't re-raise here to allow proper cleanup
                
    except Exception as e:
        logging.critical(f"MCP stdio server failed to start or crashed: {e}", exc_info=True)
    finally:
        # Ensure streams are properly closed
        if read_stream:
            try:
                await read_stream.aclose()
                logging.info("Read stream closed successfully")
            except Exception as e:
                logging.warning(f"Error closing read stream: {e}")
        
        if write_stream:
            try:
                await write_stream.aclose()
                logging.info("Write stream closed successfully")
            except Exception as e:
                logging.warning(f"Error closing write stream: {e}")
        
        logging.info("MCP stdio server shutting down.")

# Global flag for graceful shutdown
shutdown_event = asyncio.Event()

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully"""
    logging.info(f"Received signal {signum}, initiating graceful shutdown...")
    shutdown_event.set()

# Main Entry
if __name__ == "__main__":
    logging.info("Launching PostgreSQL MCP Server...")
    print("MCP PostgreSQL stdio server started.", file=sys.stderr, flush=True)
    
    # Set up signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        asyncio.run(run_mcp_stdio_server())
    except KeyboardInterrupt:
        logging.info("MCP Server stopped by user.")
    except Exception as e:
        logging.critical(f"Unhandled server error: {e}", exc_info=True)
    finally:
        logging.info("MCP Server exiting.")

