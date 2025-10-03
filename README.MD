### 📘 local_mcp – PostgreSQL MCP Agent & Server
local_mcp is a Model Context Protocol (MCP) project that provides an AI-driven natural language interface for interacting with a PostgreSQL database.

- It is composed of:
- An MCP Server (server.py) that exposes PostgreSQL database operations as tools.
- An MCP Agent (agent.py) that interprets user queries in natural language and executes them via the server.
- A custom system prompt (prompt.py) to ensure accurate, schema-aware, and safe database interactions.
- Environment configurations (.env) for API and database connections.
- Logs (mcp_pg_server.log) for debugging server execution and tool calls.
- This project allows you to query, insert, delete, and explore PostgreSQL databases using natural language, powered by         LiteLlm   and ADK’s LlmAgent.

### 📂 Project Structure & File Explanations
```
local_mcp/
│── __init__.py
│── agent.py
│── prompt.py
│── server.py
│── mcp_pg_server.log
│── .env
```

### ⚙️ Setup Instructions

### 1. Clone Repository
```
git clone <your-repo-url>
cd local_mcp
```

### 2.Create Virtual Environment (Recommended):
```
- python -m venv venv
- Activate it:
- venv\Scripts\activate                #### Windows (PowerShell)
- source venv/bin/activate             ### Linux/Mac
- pip install -r requirements.txt
```

### 3. Install Dependencies
```
pip install psycopg2-binary
python-dotenv
 litellm 
 google-adk 
 mcp
 ```
### 4. Configure .env
- Set your OpenAI API key and PostgreSQL credentials.

### 5. Start MCP Server
```
d:/adk_mcp/local_mcp/agent.py
adk web
```
- This starts the PostgreSQL MCP server.
- Logs stored in mcp_pg_server.log

### 6. Run MCP Agent
- The agent connects to MCP server.
- You can now pass natural language queries to the agent.



### 1. `.env – Environment Variables`
- Stores critical credentials and connection info.
```
OPENAI_API_KEY=""   # API key for LiteLlm model (OpenAI)
PG_HOST=""       # PostgreSQL host (default local)
PG_PORT=              # PostgreSQL port
PG_NAME=""        # Database name
PG_USER=""        # Database user
PG_PASSWORD=""    # Database password
```
- agent.py → requires OPENAI_API_KEY for AI model (LiteLlm).
- server.py → uses PG_* variables to establish PostgreSQL connection via psycopg2.

### 2. `__init__.py` – Module Initialization
- Makes sure that the agent is imported when the package is loaded.
- Keeps local_mcp modular (so you can import local_mcp directly).

### 3. `agent.py` – MCP Client Agent
- Defines the database MCP client agent that connects to the MCP server.
- Environment Loading → Ensures OPENAI_API_KEY is available.
- Model Setup → Uses OpenAI-powered LiteLlm model for reasoning.
- MCP Toolset Connection → Launches server.py as a subprocess (MCP Server) via stdio.
- Root Agent → Defines the MCP-powered client agent with a specific system prompt.
📌 Purpose:
- The agent.py is the client-facing layer that listens to user queries, interprets them, and then calls MCP tools provided by the server.

### 4. `prompt.py` – System Prompt
- Defines DB_MCP_PROMPT, a long, structured instruction that tells the agent how to behave.

- 🧠 Key Behaviors Defined:

- Generic queries: respond politely without database calls.
- Schema exploration first: always call list_db_tables → get_table_schema.
-----------------Query execution:
- Default to SELECT * if columns unspecified.
- Use JOINs and nested queries when needed.
- Strict schema adherence: never invent table/column names.
- Verification-first: always check actual DB data before answering.
- Error handling: friendly explanation (no raw tracebacks).
------------------Available Tools:
- list_db_tables(dummy_param)
- get_table_schema(table_name)
- query_db_table(table, columns, condition)
- insert_data(table, {col: value})
- update_data(table, {col: value}, condition)
- delete_data(table, condition)

📌 Purpose:
- Ensures the AI behaves as a safe, schema-aware database assistant, never hallucinating or assuming.

### 5. `server.py`  – PostgreSQL MCP Server
- The heart of the project. Exposes PostgreSQL operations as MCP tools.

🔧 Key Components:
1. Environment Loading & Logging
    Loads .env.
    Logs everything to mcp_pg_server.log.
2. Database Connection → Creates PostgreSQL connection using psycopg2.
3. Tool Functions
- list_db_tables(dummy_param) → lists all public tables.
- get_table_schema(table_name) → fetches column info for a table.
- query_db_table(table, columns, condition) → executes SELECT.
- insert_data(table, data) → inserts new row.
- delete_data(table, condition) → deletes rows safely.
4. MCP Tool Registration
5. MCP Server Setup
6. MCP Execution
- Runs as an stdio MCP server.
- Accepts tool requests from the agent.
- Executes SQL → returns results in JSON.

📌 Purpose:
Acts as the tool provider. Without server.py, the agent cannot execute database queries.

 ### 6. `mcp_pg_server.log` – Log File
 - Logs tool registration.
  - Logs MCP server lifecycle (start, run, shutdown).
  - Logs tool execution calls.

📌 Purpose:
Used for debugging and tracing MCP server behavior.

### 🔄 Workflow

- User Query: "Show me today's admitted patients"
- Agent (client) interprets → decides it needs DB schema.
- Calls list_db_tables → finds admissions.
- Calls get_table_schema('admissions') → checks for admissiondate.
- Runs query_db_table("admissions", "*", "admissiondate = CURRENT_DATE").
- Server executes SQL → returns results.
- Agent responds.

### ✅ Key Features

- Natural Language → SQL Execution via MCP.
- Schema-Aware & Safe (no hallucinated tables).
- Supports PostgreSQL CRUD operations.
- Detailed logging (mcp_pg_server.log).
- Extensible toolset (easily add new functions).






