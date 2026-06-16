# lightrag-mcp

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.13%2B-blue.svg)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-server-8A2BE2.svg)](https://modelcontextprotocol.io/)

An [MCP](https://modelcontextprotocol.io/) server that exposes [LightRAG](https://github.com/HKUDS/LightRAG) — a graph-based RAG combining a knowledge graph with dense retrieval — to Claude Code and any other MCP-compatible client.

Built by [Emanuel Cejas](https://emanuelcejas.vercel.app) because using LightRAG from Claude Code shouldn't require running a separate HTTP server.

## Why

[LightRAG](https://github.com/HKUDS/LightRAG) (HKU) is one of the strongest open-source RAG implementations: it extracts entities and relationships into a knowledge graph during ingestion, then blends KG traversal with vector retrieval at query time. It outperforms naive vector RAG on multi-hop and global questions.

LightRAG ships a FastAPI server, but if you live inside Claude Code you don't want yet another HTTP service to babysit. MCP is the right transport: stdio, lifecycle managed by the client, tools discoverable by the LLM.

This server wraps LightRAG as five MCP tools:

| Tool | What it does |
| --- | --- |
| `query` | Ask a question against the KG. Supports `local`, `global`, `hybrid`, `naive`, `mix` modes. |
| `insert_text` | Index a string of text. |
| `insert_file` | Index a single file by absolute path. |
| `insert_directory` | Index all files in a directory matching a glob pattern. |
| `get_knowledge_graph_stats` | Inspect storage location, models, doc count. |

## Stack

- **Python** 3.13+
- **[LightRAG-HKU](https://github.com/HKUDS/LightRAG)** `1.4.14` — the RAG engine
- **[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)** `1.27.0` — FastMCP wrapper
- **Anthropic** SDK `0.95.0` — LLM for entity extraction + answer synthesis (default: `claude-sonnet-4`)
- **OpenAI** SDK `2.32.0` — embeddings (default: `text-embedding-3-small`, 1536 dim)
- **[uv](https://github.com/astral-sh/uv)** for env + dependency management

## Install

Requires Python 3.13 and [uv](https://github.com/astral-sh/uv).

```bash
git clone https://github.com/emanuelcejas/lightrag-mcp.git
cd lightrag-mcp
uv sync
cp .env.example .env
# edit .env and fill in ANTHROPIC_API_KEY + OPENAI_API_KEY
```

Smoke-test the server starts:

```bash
uv run python server.py
# Ctrl+C to exit — MCP servers communicate over stdio and stay idle until a client connects.
```

## Configure Claude Code

Add the server to your Claude Code MCP config (`~/.claude/mcp.json` or the `mcpServers` block of your project's `.mcp.json`):

```json
{
  "mcpServers": {
    "lightrag": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/lightrag-mcp",
        "run",
        "python",
        "server.py"
      ],
      "env": {
        "ANTHROPIC_API_KEY": "sk-ant-...",
        "OPENAI_API_KEY": "sk-..."
      }
    }
  }
}
```

Then restart Claude Code. The `lightrag` tools should appear in `/mcp`.

> Tip: instead of putting keys in the MCP config you can let the server read them from a `.env` next to `server.py`. If you do that, drop the `env` block above.

## Usage from Claude Code

Once configured, you can prompt naturally:

> "Index every markdown file under `~/dev/myproject/docs` into LightRAG."
>
> Claude will call `insert_directory` with `directory_path="~/dev/myproject/docs"` and `pattern="**/*.md"`.

> "Using LightRAG, what are the main architectural decisions in this codebase?"
>
> Claude will call `query` in `mix` mode.

### Query modes

LightRAG exposes five retrieval modes — exposed as the `mode` argument on `query`:

- `local` — entity-focused, best for "what is X?" style questions.
- `global` — relationship-focused, best for thematic / multi-hop questions.
- `hybrid` — local + global.
- `naive` — pure vector retrieval (no KG).
- `mix` — KG + vector. **Recommended default.**

## Configuration

All env vars (with defaults):

| Variable | Default | Purpose |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | _required_ | Anthropic key for LLM calls. |
| `OPENAI_API_KEY` | _required_ | OpenAI key for embeddings. |
| `LIGHTRAG_STORAGE` | `~/dev/lightrag-mcp/storage` | Where the KG + vectors are persisted. |
| `LIGHTRAG_LLM_MODEL` | `claude-sonnet-4-20250514` | Anthropic model for KG extraction + synthesis. |
| `LIGHTRAG_EMBEDDING_MODEL` | `text-embedding-3-small` | OpenAI embedding model. |
| `LIGHTRAG_EMBEDDING_DIM` | `1536` | Must match the embedding model. |
| `LIGHTRAG_MAX_TOKENS` | `8192` | Max tokens per Anthropic completion. |

## Design decisions

- **stdio over HTTP.** This is a single-user dev tool. MCP stdio is simpler and gets lifecycle right.
- **Anthropic for the LLM, OpenAI for embeddings.** Anthropic models are stronger for the structured extraction LightRAG runs during ingestion; `text-embedding-3-small` is the cheap, fast default for retrieval. Both are swappable via env vars.
- **Singleton `LightRAG` instance.** Lazy-initialized on first tool call so server startup stays fast and storage init is deferred until actually needed.
- **Storage lives outside the repo.** Default storage directory is `~/dev/lightrag-mcp/storage` and is gitignored — the KG is per-user runtime data, not source.

## Known limitations / TODO

This is a lab project. Things that work, things that don't, things to do next:

- `voyageai` is a **required** dependency even though embeddings use OpenAI: `lightrag.llm.anthropic` (which provides `anthropic_complete`) does an unconditional module-level `import voyageai`, so the server won't start without it. It cannot be dropped without patching upstream `lightrag-hku`. A Voyage embedding adapter behind an env flag remains a possible future addition.
- [ ] No `delete` / `clear KG` tool. To reset, delete `$LIGHTRAG_STORAGE` and restart the server.
- [ ] No streaming back to the MCP client — long queries block until LightRAG finishes synthesizing.
- [ ] No tests yet.
- [ ] `insert_directory` is sequential. Fine for a few dozen files, slow for thousands.

PRs welcome — see [CONTRIBUTING.md](./CONTRIBUTING.md).

## License

MIT — see [LICENSE](./LICENSE).

## Author

[Emanuel Cejas](https://emanuelcejas.vercel.app) — building tools at the intersection of LLM tooling, RAG, and developer ergonomics.
