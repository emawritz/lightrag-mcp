# Contributing

Thanks for your interest in `lightrag-mcp`. This is a small project; contributions are very welcome.

## Local setup

Prereqs: Python 3.13+ and [uv](https://github.com/astral-sh/uv).

```bash
git clone https://github.com/emanuelcejas/lightrag-mcp.git
cd lightrag-mcp
uv sync
cp .env.example .env
# add ANTHROPIC_API_KEY and OPENAI_API_KEY
```

## Running locally

```bash
uv run python server.py
```

The server uses MCP's stdio transport. It will sit idle waiting for an MCP client to connect. To exercise it interactively, wire it into Claude Code as documented in the [README](./README.md#configure-claude-code) and point Claude at a directory of markdown files.

## Manual smoke test

A quick end-to-end check from inside Claude Code after registering the server:

1. `insert_text` with a paragraph that mentions a few named entities.
2. `get_knowledge_graph_stats` — confirm `document_count` increments.
3. `query` with a question targeting one of those entities in `mix` mode.

If all three return without errors, the wiring is good.

## Code style

- PEP 8, type annotations on public functions.
- Keep `server.py` small. If a tool grows beyond ~40 lines, split it.
- No mutation of shared state outside the `get_rag()` singleton.

## Reporting issues

Open a GitHub issue with:

- What you tried (exact MCP tool call + arguments if possible).
- What you expected.
- What happened (full error / traceback).
- Your Python version, uv version, and OS.

## Pull requests

- One concern per PR.
- Include a short description of the change and why.
- If you're touching `server.py`, please run it locally against Claude Code first.

## Roadmap ideas

See the "Known limitations / TODO" section of the [README](./README.md#known-limitations--todo). Good first issues:

- Wire up a Voyage embedding adapter behind an env flag.
- Add a `clear_knowledge_graph` MCP tool.
- Parallelize `insert_directory`.
