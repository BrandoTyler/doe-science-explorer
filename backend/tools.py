"""
DOE OSTI tool implementations shared by the FastAPI backend.
Same logic as the MCP server, importable directly.
"""

import json
import urllib.request
import urllib.parse

OSTI_BASE = "https://www.osti.gov/api/v1/records"


def fetch_osti(params: dict) -> list:
    url = OSTI_BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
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


TOOL_DEFINITIONS = [
    {
        "name": "search_publications",
        "description": (
            "Search DOE OSTI for scientific publications by keyword. "
            "Returns titles, authors, dates, abstracts, and links."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search terms"},
                "limit": {"type": "integer", "description": "Results to return (1-10)", "default": 5}
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_by_site",
        "description": (
            "Search DOE publications from a specific national lab. "
            "Site codes: ORNL, ANL, LBNL, LANL, SNL, NREL."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "site_code": {"type": "string", "description": "DOE site code, e.g. ORNL"},
                "query": {"type": "string", "description": "Optional keyword filter"},
                "limit": {"type": "integer", "description": "Results to return (1-10)", "default": 5}
            },
            "required": ["site_code"]
        }
    },
    {
        "name": "get_publication",
        "description": "Get full details for a DOE publication by its OSTI ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "osti_id": {"type": "string", "description": "The OSTI publication ID"}
            },
            "required": ["osti_id"]
        }
    },
    {
        "name": "get_recent_publications",
        "description": "Get the most recent DOE publications, optionally filtered by topic or site.",
        "input_schema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Optional topic filter"},
                "site_code": {"type": "string", "description": "Optional DOE site code"},
                "limit": {"type": "integer", "description": "Results to return (1-10)", "default": 5}
            }
        }
    },
]


def run_tool(name: str, arguments: dict) -> str:
    if name == "search_publications":
        records = fetch_osti({
            "q": arguments["query"],
            "rows": min(arguments.get("limit", 5), 10),
            "sort": "score desc"
        })
        return json.dumps([format_record(r) for r in records], indent=2)

    elif name == "search_by_site":
        params = {
            "site_ownership_code": arguments["site_code"].upper(),
            "rows": min(arguments.get("limit", 5), 10),
            "sort": "publication_date desc"
        }
        if arguments.get("query"):
            params["q"] = arguments["query"]
        records = fetch_osti(params)
        return json.dumps([format_record(r) for r in records], indent=2)

    elif name == "get_publication":
        records = fetch_osti({"osti_id": arguments["osti_id"], "rows": 1})
        if not records:
            return "Publication not found."
        return json.dumps(format_record(records[0]), indent=2)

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
        return json.dumps([format_record(r) for r in records], indent=2)

    return f"Unknown tool: {name}"
