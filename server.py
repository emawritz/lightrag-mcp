"""LightRAG MCP Server - Knowledge graph RAG for Claude Code."""

import asyncio
import os
import json
from pathlib import Path
from functools import partial

from mcp.server.fastmcp import FastMCP
from lightrag import LightRAG, QueryParam
from lightrag.llm.anthropic import anthropic_complete
from lightrag.llm.openai import openai_embed
from lightrag.utils import EmbeddingFunc

# --- Config ---
STORAGE_DIR = os.environ.get("LIGHTRAG_STORAGE", os.path.expanduser("~/dev/lightrag-mcp/storage"))
LLM_MODEL = os.environ.get("LIGHTRAG_LLM_MODEL", "claude-sonnet-4-20250514")
EMBEDDING_MODEL = os.environ.get("LIGHTRAG_EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIM = int(os.environ.get("LIGHTRAG_EMBEDDING_DIM", "1536"))
MAX_TOKENS = int(os.environ.get("LIGHTRAG_MAX_TOKENS", "8192"))

# --- LightRAG instance ---
_rag: LightRAG | None = None


async def get_rag() -> LightRAG:
    global _rag
    if _rag is not None:
        return _rag

    Path(STORAGE_DIR).mkdir(parents=True, exist_ok=True)

    _rag = LightRAG(
        working_dir=STORAGE_DIR,
        llm_model_func=anthropic_complete,
        llm_model_name=LLM_MODEL,
        llm_model_max_async=4,
        llm_model_kwargs={"max_tokens": MAX_TOKENS},
        embedding_func=EmbeddingFunc(
            embedding_dim=EMBEDDING_DIM,
            max_token_size=8192,
            func=partial(openai_embed, model=EMBEDDING_MODEL),
        ),
    )
    await _rag.initialize_storages()
    return _rag


# --- MCP Server ---
mcp = FastMCP(
    "lightrag",
    instructions="Knowledge graph RAG system. Insert documents to build a knowledge graph, then query it.",
)


@mcp.tool()
async def query(
    question: str,
    mode: str = "mix",
    top_k: int = 10,
    only_context: bool = False,
) -> str:
    """Query the knowledge graph.

    Args:
        question: Natural language question to ask.
        mode: Retrieval mode - "local" (entity-focused), "global" (relationship-focused),
              "hybrid" (both), "naive" (vector only), "mix" (KG + vector, recommended).
        top_k: Number of results to retrieve.
        only_context: If True, return raw context without LLM synthesis.
    """
    rag = await get_rag()
    param = QueryParam(
        mode=mode,
        top_k=top_k,
        only_need_context=only_context,
    )
    result = await rag.aquery(question, param=param)

    # Handle streaming response
    if hasattr(result, "__aiter__"):
        chunks = []
        async for chunk in result:
            chunks.append(chunk)
        return "".join(chunks)
    return str(result)


@mcp.tool()
async def insert_text(text: str, description: str = "") -> str:
    """Insert text into the knowledge graph for indexing.

    Args:
        text: The text content to index.
        description: Optional description of what this text is about.
    """
    rag = await get_rag()
    content = f"# {description}\n\n{text}" if description else text
    track_id = await rag.ainsert(content)
    return f"Inserted. Track ID: {track_id}"


@mcp.tool()
async def insert_file(file_path: str) -> str:
    """Insert a file's contents into the knowledge graph.

    Args:
        file_path: Absolute path to the file to index.
    """
    path = Path(file_path).expanduser()
    if not path.exists():
        return f"Error: File not found: {file_path}"
    if not path.is_file():
        return f"Error: Not a file: {file_path}"

    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return f"Error: File is empty: {file_path}"

    rag = await get_rag()
    track_id = await rag.ainsert(text, file_paths=[str(path)])
    return f"Inserted {path.name} ({len(text)} chars). Track ID: {track_id}"


@mcp.tool()
async def insert_directory(
    directory_path: str,
    pattern: str = "**/*.md",
    max_files: int = 50,
) -> str:
    """Insert all matching files from a directory into the knowledge graph.

    Args:
        directory_path: Absolute path to the directory.
        pattern: Glob pattern for files to include (default: all markdown).
        max_files: Maximum number of files to process.
    """
    dir_path = Path(directory_path).expanduser()
    if not dir_path.is_dir():
        return f"Error: Not a directory: {directory_path}"

    files = sorted(dir_path.glob(pattern))[:max_files]
    if not files:
        return f"No files matching '{pattern}' in {directory_path}"

    rag = await get_rag()
    results = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
            if text.strip():
                await rag.ainsert(text, file_paths=[str(f)])
                results.append(f"OK: {f.name}")
            else:
                results.append(f"SKIP (empty): {f.name}")
        except Exception as e:
            results.append(f"ERR: {f.name} - {e}")

    return f"Processed {len(files)} files:\n" + "\n".join(results)


@mcp.tool()
async def get_knowledge_graph_stats() -> str:
    """Get statistics about the current knowledge graph."""
    rag = await get_rag()

    storage_path = Path(STORAGE_DIR)
    stats = {
        "storage_dir": str(storage_path),
        "llm_model": LLM_MODEL,
        "embedding_model": EMBEDDING_MODEL,
        "storage_files": [f.name for f in storage_path.iterdir() if f.is_file()],
    }

    # Check document count from status storage
    try:
        doc_status = rag.doc_status
        if hasattr(doc_status, "get_all"):
            docs = await doc_status.get_all()
            stats["document_count"] = len(docs) if docs else 0
    except Exception:
        stats["document_count"] = "unknown"

    return json.dumps(stats, indent=2, default=str)


if __name__ == "__main__":
    mcp.run()
