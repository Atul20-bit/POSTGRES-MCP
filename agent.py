import os, sys
from dotenv import load_dotenv
from litellm import completion
from pathlib import Path
from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from mcp import  StdioServerParameters
from local_mcp.prompt import DB_MCP_PROMPT
from google.adk.models.lite_llm import LiteLlm

# Load environment variables from .env file
load_dotenv(override = True)
openai_key = os.getenv("OPENAI_API_KEY")
if not openai_key:
    raise ValueError("OPENAI_API_KEY not found in .env file")
os.environ["OPENAI_API_KEY"] = openai_key

# Get absolute path to server.py
PATH_TO_YOUR_MCP_SERVER_SCRIPT = str((Path(__file__).parent / "server.py").resolve())

model =LiteLlm(model="gpt-4o-mini")
# Set up root agent
root_agent = LlmAgent(
        model=model,
        name="db_mcp_client_agent",
        instruction=DB_MCP_PROMPT,
        tools=[
            MCPToolset(
                connection_params=StdioServerParameters(
                    command="python",
                    client_session_timeout_seconds=120,
                    args=[PATH_TO_YOUR_MCP_SERVER_SCRIPT],
                )
                # Optional: Filter which tools from the MCP server are exposed
                # tool_filter=['list_directory', 'read_file']
            )
        ],
    )









# agent.py (modify get_tools_async and other parts as needed)
# ./adk_agent_samples/mcp_agent/agent.py
# import os
# import asyncio
# from pathlib import Path
# import sys
# from dotenv import load_dotenv
# from google.genai import types
# from google.adk.agents.llm_agent import LlmAgent
# from google.adk.runners import Runner
# from google.adk.sessions import InMemorySessionService
# from google.adk.artifacts.in_memory_artifact_service import InMemoryArtifactService # Optional
# from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, StdioServerParameters,StdioConnectionParams
# from google.adk.models.lite_llm import LiteLlm

# from local_mcp.prompt import DB_MCP_PROMPT
# # Load environment variables from .env file in the parent directory
# # Place this near the top, before using env vars like API keys
# load_dotenv()

# # Ensure TARGET_FOLDER_PATH is an absolute path for the MCP server.
# TARGET_FOLDER_PATH = str(Path(__file__).parent / "local_mcp" / "server.py")

# # Step 2: Define agent async
# async def get_agent_async():
#     toolset = MCPToolset(
#         connection_params=StdioConnectionParams(
            
#             server_params=StdioServerParameters(
#                command=sys.executable,  # launches Python
#                args=[TARGET_FOLDER_PATH]  # your MCP server
#             )  # This is the ONLY correct usage
#         ),
#         tool_filter=["list_db_tables", "get_table_schema", "query_db_table"]
#     )

#     model = LiteLlm(model="gpt-4o")

#     root_agent = LlmAgent(
#         model=model,
#         name='db_mcp_client_agent',
#         instruction=DB_MCP_PROMPT,
#         tools=[toolset],
#         output_key='db_mcp_output'
#     )

#     return root_agent, toolset

# # --- Step 2: Main Execution Logic ---
# async def async_main():
#   session_service = InMemorySessionService()

#   session = session_service.create_session_sync(
#       state={}, app_name='mcp_filesystem_app', user_id='user_fs'
#   )

#   # TODO: Change the query to be relevant to YOUR specified folder.
#   # e.g., "list files in the 'documents' subfolder" or "read the file 'notes.txt'"
#   query = "tell me db names in the database"
#   print(f"User Query: '{query}'")
#   content = types.Content(role='user', parts=[types.Part(text=query)])

#   root_agent, toolset = await get_agent_async()

#   runner = Runner(
#       app_name='mcp_filesystem_app',
#       agent=root_agent,
#       session_service=session_service,
#   )

#   print("Running agent...")
# #   events_async = runner.run(
# #       session_id=session.id, user_id=session.user_id, new_message=content
# #   )
# #   print("Agent is running...",events_async)
#   for event in runner.run(session_id=session.id, user_id=session.user_id, new_message=content):
#         pass  # Wait for completion
#   updated_session = session_service.get_session_sync(app_name="mcp_filesystem_app", user_id=session.user_id, session_id=session.id)
#   analysis_result_str = updated_session.state.get(root_agent.output_key, None)
#   # Cleanup is handled automatically by the agent framework
#   # But you can also manually close if needed:
#   print("Closing MCP server connection...",analysis_result_str)
#   await toolset.close()
#   print("Cleanup complete.")

# if __name__ == '__main__':
#   try:
#     asyncio.run(async_main())
#   except Exception as e:
#     print(f"An error occurred: {e}")