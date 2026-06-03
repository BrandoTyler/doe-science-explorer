"""
DOE Science Explorer - FastAPI Backend

Wires an agentic loop to the DOE OSTI public research database and streams
responses to the React frontend via Server-Sent Events.

Set ANTHROPIC_API_KEY in .env to use Claude as the agent.
Leave it unset to run in mock mode — real OSTI data, rule-based tool selection.

Run with: uvicorn main:app --reload --port 8000
"""

import json
import os
import asyncio
import re
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from tools import TOOL_DEFINITIONS, run_tool

app = FastAPI(title="DOE Science Explorer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = os.environ.get("ANTHROPIC_API_KEY")
USE_CLAUDE = bool(API_KEY)

if USE_CLAUDE:
    import anthropic
    client = anthropic.Anthropic(api_key=API_KEY)

SYSTEM_PROMPT = """You are a research assistant with access to the DOE Office of Scientific
and Technical Information (OSTI) database, which indexes hundreds of thousands of scientific
publications from DOE national laboratories including Oak Ridge, Argonne, Lawrence Berkeley,
Los Alamos, Sandia, and others.

When a user asks about DOE research, energy science, or national lab work, use your tools
to find real publications and answer with specific titles, authors, dates, and findings.
Do not summarize from training data when you can retrieve current, real results."""

# Site code map for mock agent
SITE_CODES = {
    "ornl": "ORNL", "oak ridge": "ORNL",
    "anl": "ANL", "argonne": "ANL",
    "lbnl": "LBNL", "lawrence berkeley": "LBNL", "berkeley": "LBNL",
    "lanl": "LANL", "los alamos": "LANL",
    "snl": "SNL", "sandia": "SNL",
    "nrel": "NREL", "renewable energy": "NREL",
    "pnnl": "PNNL", "pacific northwest": "PNNL",
}


def mock_decide_tool(message: str) -> tuple[str, dict]:
    """
    Rule-based tool selection for demo mode.
    Reads the user message and returns (tool_name, arguments).
    """
    msg = message.lower()

    # Check for a specific site mention
    matched_site = None
    for keyword, code in SITE_CODES.items():
        if keyword in msg:
            matched_site = code
            break

    # Strip stop words, site names, and punctuation to isolate the topic
    topic = re.sub(
        r'\b(ornl|oak ridge|argonne|anl|lbnl|lawrence berkeley|berkeley|lanl|los alamos|'
        r'sandia|snl|nrel|renewable energy|pnnl|pacific northwest|national lab|'
        r'doe|department of energy|publications?|researching|research|from|at|the|show|find|'
        r'what|is|are|recent|latest|tell|me|about|give|in|on|for|by|has|have|'
        r'published|any|some|can|you|please|get|list)\b',
        '', msg, flags=re.IGNORECASE
    ).strip()
    topic = re.sub(r'[?!.,]+', '', topic)       # strip punctuation
    topic = re.sub(r'\s+', ' ', topic).strip()  # collapse spaces

    # "recent" without a specific topic → get_recent_publications
    recent_words = ["recent", "latest", "new", "current"]
    wants_recent = any(w in msg for w in recent_words)

    if wants_recent and not topic:
        args = {"limit": 5}
        if matched_site:
            args["site_code"] = matched_site
        return "get_recent_publications", args

    if matched_site and topic:
        return "search_by_site", {"site_code": matched_site, "query": topic, "limit": 5}

    if matched_site:
        return "search_by_site", {"site_code": matched_site, "limit": 5}

    if topic:
        return "search_publications", {"query": topic, "limit": 5}

    return "get_recent_publications", {"limit": 5}


def format_mock_response(records: list, tool_name: str, tool_args: dict) -> str:
    """Build a readable summary from raw OSTI records."""
    if not records:
        return "No publications found for that query. Try different search terms or a different national lab."

    import json
    parsed = json.loads(records) if isinstance(records, str) else records

    site = tool_args.get("site_code", "")
    query = tool_args.get("query") or tool_args.get("topic", "")

    if site and query:
        intro = f"Here are {len(parsed)} publications from {site} on {query}:"
    elif site:
        intro = f"Here are recent publications from {site}:"
    elif query:
        intro = f"Here are DOE publications on {query}:"
    else:
        intro = f"Here are {len(parsed)} recent DOE publications:"

    lines = [intro, ""]
    for i, pub in enumerate(parsed, 1):
        title = pub.get("title", "Untitled")
        authors = pub.get("authors", [])
        first = authors[0] if authors else ""
        # Strip affiliation in brackets: "Smith, J [Lab...]" -> "Smith, J"
        author_str = re.sub(r'\s*\[.*?\].*$', '', first).strip()
        if len(authors) > 1:
            author_str += " et al."
        date = pub.get("date", "")[:4] if pub.get("date") else ""
        site_code = pub.get("site", "")
        desc = pub.get("description", "")
        url = pub.get("url", "")

        lines.append(f"{i}. {title}")
        if author_str or date or site_code:
            meta = " | ".join(filter(None, [author_str, date, site_code]))
            lines.append(f"   {meta}")
        if desc:
            lines.append(f"   {desc[:200]}{'...' if len(desc) > 200 else ''}")
        if url:
            lines.append(f"   {url}")
        lines.append("")

    lines.append(
        "Data sourced live from the DOE Office of Scientific and Technical Information (OSTI) public database."
    )
    return "\n".join(lines)


async def stream_mock_agent(message: str):
    """Mock agentic loop using real OSTI data, no Claude API required."""
    yield f"data: {json.dumps({'type': 'start'})}\n\n"

    tool_name, tool_args = mock_decide_tool(message)

    # Show the tool call in the UI
    yield f"data: {json.dumps({'type': 'tool_call', 'tool': tool_name, 'input': tool_args})}\n\n"
    await asyncio.sleep(0.3)

    # Call real OSTI
    result = await asyncio.to_thread(run_tool, tool_name, tool_args)

    # Show the raw result in the UI
    yield f"data: {json.dumps({'type': 'tool_result', 'tool': tool_name, 'result': result})}\n\n"
    await asyncio.sleep(0.2)

    # Format and stream the response text word by word for effect
    response_text = format_mock_response(result, tool_name, tool_args)
    words = response_text.split(" ")
    chunk = ""
    for i, word in enumerate(words):
        chunk += word + " "
        if len(chunk) > 40 or i == len(words) - 1:
            yield f"data: {json.dumps({'type': 'text', 'content': chunk})}\n\n"
            chunk = ""
            await asyncio.sleep(0.02)

    yield f"data: {json.dumps({'type': 'done'})}\n\n"


async def stream_claude_agent(message: str, history: list):
    """Full agentic loop using Claude API."""
    messages = history + [{"role": "user", "content": message}]
    yield f"data: {json.dumps({'type': 'start'})}\n\n"

    while True:
        response = client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
        )

        # Stream any text blocks first
        for block in response.content:
            if block.type == "text":
                yield f"data: {json.dumps({'type': 'text', 'content': block.text})}\n\n"

        # Collect ALL tool_use blocks from this response
        tool_calls = [b for b in response.content if b.type == "tool_use"]

        if not tool_calls:
            # No tools called — Claude is done
            break

        # Run every tool call and collect results
        tool_results = []
        for block in tool_calls:
            yield f"data: {json.dumps({'type': 'tool_call', 'tool': block.name, 'input': block.input})}\n\n"
            result = await asyncio.to_thread(run_tool, block.name, block.input)
            yield f"data: {json.dumps({'type': 'tool_result', 'tool': block.name, 'result': result})}\n\n"
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result
            })

        # Add assistant turn and ALL tool results in one message
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

        if response.stop_reason == "end_turn":
            break

    yield f"data: {json.dumps({'type': 'done'})}\n\n"


class ChatRequest(BaseModel):
    message: str
    history: list = []


@app.post("/api/chat")
async def chat(req: ChatRequest):
    if USE_CLAUDE:
        generator = stream_claude_agent(req.message, req.history)
    else:
        generator = stream_mock_agent(req.message)

    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/health")
async def health():
    return {"status": "ok", "mode": "claude" if USE_CLAUDE else "mock"}
