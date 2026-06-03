"""
DOE Science Explorer - MCP Server

Exposes tools for querying the DOE Office of Scientific and Technical
Information (OSTI) public research database. No API key required.

Run with: python server.py
Connect via Claude Desktop or any MCP-compatible client.
"""

import asyncio
import json
import urllib.request
import urllib.parse
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

OSTI_BASE = "https://www.osti.gov/api/v1/records"

app = Server("doe-science-explorer")


def fetch_osti(params: dict) -> list:
    url = OSTI_BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def format_record(rec: dict) -> dict:
    return {
        "id": rec.get("osti_id"),
        "title": rec.get("title", "").strip(),
        "authors": rec.get("authors", []),
        "date": rec.get("publication_date", ""),
        "site": rec.get("site_ownership_code", ""),
        "description": (rec.get("description") or "")[:400].strip(),
        "doi": rec.get("doi", ""),
        "url": f"https://www.osti.gov/biblio/{rec.get('osti_id')}",
        "research_org": rec.get("research_organization_name", ""),
    }


@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="search_publications",
            description=(
                "Search DOE OSTI for scientific publications by keyword. "
                "Returns titles, authors, dates, abstracts, and links."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search terms, e.g. 'fusion energy', 'climate modeling', 'neutron scattering'"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Number of results to return (1-10, default 5)",
                        "default": 5
                    }
                },
                "required": ["query"]
            }
        ),
        types.Tool(
            name="search_by_site",
            description=(
                "Search DOE publications from a specific national laboratory or site. "
                "Common site codes: ORNL (Oak Ridge), ANL (Argonne), LBNL (Lawrence Berkeley), "
                "LANL (Los Alamos), SNL (Sandia), NREL (National Renewable Energy Lab)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "site_code": {
                        "type": "string",
                        "description": "DOE site code, e.g. 'ORNL', 'ANL', 'LBNL'"
                    },
                    "query": {
                        "type": "string",
                        "description": "Optional keyword filter within that site's publications"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Number of results (1-10, default 5)",
                        "default": 5
                    }
                },
                "required": ["site_code"]
            }
        ),
        types.Tool(
            name="get_publication",
            description="Get full details for a specific DOE publication by its OSTI ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "osti_id": {
                        "type": "string",
                        "description": "The OSTI publication ID"
                    }
                },
                "required": ["osti_id"]
            }
        ),
        types.Tool(
            name="get_recent_publications",
            description=(
                "Get the most recent DOE publications, optionally filtered by topic or site. "
                "Useful for seeing what research is active right now."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "Optional topic filter, e.g. 'artificial intelligence', 'battery storage'"
                    },
                    "site_code": {
                        "type": "string",
                        "description": "Optional DOE site code to filter by lab"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Number of results (1-10, default 5)",
                        "default": 5
                    }
                }
            }
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    try:
        if name == "search_publications":
            records = fetch_osti({
                "q": arguments["query"],
                "rows": min(arguments.get("limit", 5), 10),
                "sort": "score desc"
            })
            results = [format_record(r) for r in records]
            return [types.TextContent(type="text", text=json.dumps(results, indent=2))]

        elif name == "search_by_site":
            params = {
                "site_ownership_code": arguments["site_code"].upper(),
                "rows": min(arguments.get("limit", 5), 10),
                "sort": "publication_date desc"
            }
            if arguments.get("query"):
                params["q"] = arguments["query"]
            records = fetch_osti(params)
            results = [format_record(r) for r in records]
            return [types.TextContent(type="text", text=json.dumps(results, indent=2))]

        elif name == "get_publication":
            records = fetch_osti({"osti_id": arguments["osti_id"], "rows": 1})
            if not records:
                return [types.TextContent(type="text", text="Publication not found.")]
            return [types.TextContent(type="text", text=json.dumps(format_record(records[0]), indent=2))]

        elif name == "get_recent_publications":
            params = {
                "rows": min(arguments.get("limit", 5), 10),
                "sort": "publication_date desc"
            }
            if arguments.get("topic"):
                params["q"] = arguments["topic"]
            if arguments.get("site_code"):
                params["site_ownership_code"] = arguments["site_code"].upper()
            records = fetch_osti(params)
            results = [format_record(r) for r in records]
            return [types.TextContent(type="text", text=json.dumps(results, indent=2))]

        else:
            return [types.TextContent(type="text", text=f"Unknown tool: {name}")]

    except Exception as e:
        return [types.TextContent(type="text", text=f"Error: {str(e)}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
