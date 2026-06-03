# DOE Science Explorer

An agentic AI application that lets you query the DOE Office of Scientific and Technical Information (OSTI) database through natural language. Built with a Python MCP server, a FastAPI backend wired to Claude, and a React frontend that shows the agent's tool calls in real time.

Data is pulled live from the [OSTI public API](https://www.osti.gov/api/v1) — no API key required for the research data.

## What it demonstrates

- **MCP server** exposing DOE research tools (search by keyword, by national lab site, by recency)
- **Agentic AI loop** using Claude to decide which tools to call, interpret results, and synthesize answers
- **Streaming SSE** from a FastAPI backend to a React frontend
- **Live tool call visualization** so you can watch the agent query OSTI in real time

## Stack

| Layer | Technology |
|-------|-----------|
| MCP Server | Python, `mcp` SDK |
| Backend | Python, FastAPI, Anthropic SDK |
| AI | Claude (Anthropic API) |
| Frontend | React, Vite |
| Data | DOE OSTI public API |

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/yourusername/doe-science-explorer.git
cd doe-science-explorer
```

### 2. Backend

```bash
cd backend
pip install -r requirements.txt
```

Create a `.env` file in the `backend/` directory:

```
ANTHROPIC_API_KEY=your_key_here
```

Start the server:

```bash
uvicorn main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173).

### 4. MCP Server (optional — for Claude Desktop)

The `mcp_server/` directory contains a standalone MCP server you can connect to Claude Desktop.

```bash
cd mcp_server
pip install -r requirements.txt
python server.py
```

Add to your Claude Desktop config (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "doe-science-explorer": {
      "command": "python",
      "args": ["/path/to/doe-science-explorer/mcp_server/server.py"]
    }
  }
}
```

## Example queries

- *What is ORNL researching in artificial intelligence?*
- *Show me recent fusion energy publications from DOE*
- *What battery storage research has Argonne National Lab published?*
- *Find the most recent publications from Los Alamos on neutron science*

## Project structure

```
doe-science-explorer/
├── mcp_server/
│   ├── server.py          # MCP server exposing DOE OSTI tools
│   └── requirements.txt
├── backend/
│   ├── main.py            # FastAPI server with SSE streaming
│   ├── tools.py           # DOE OSTI tool implementations
│   └── requirements.txt
└── frontend/
    └── src/
        ├── App.jsx        # Chat interface with tool call visualization
        └── App.css
```
