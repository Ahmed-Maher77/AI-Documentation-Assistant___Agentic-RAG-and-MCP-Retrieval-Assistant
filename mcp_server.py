"""
MCP Server for AI Documentation Assistant
Allows external clients (Claude Desktop, Cursor, Antigravity, MCP Inspector)
to search indexed documentation, fetch live web docs, and query the RAG agent over Model Context Protocol (MCP).

The index location comes from CHROMA_DB_PATH (default ./chroma_db) and the
collection name from PINECONE_INDEX_NAME (default langchain-docs-index).
The docs://indexed resources and list_indexed_documents read Chroma directly
and have no side effects (they never create a missing index); they need no
Ollama or network. search_langchain_docs, fetch_up_to_date_documentation and
ask_documentation_assistant still need embeddings/Ollama/Tavily at call time.
Document ids are single URI path segments (Chroma UUIDs), so ids containing "/"
cannot be read through docs://indexed/{document_id}.
"""

import json

from mcp.server.fastmcp import FastMCP

from chroma_config import missing_index_message, open_existing_collection

# Initialize FastMCP Server
mcp = FastMCP("langchain-doc-assistant")


def _indexed_documents() -> list[dict]:
    collection = open_existing_collection()
    if collection is None:
        return []
    result = collection.get(include=["metadatas"])
    return [
        {"id": document_id, "metadata": metadata or {}}
        for document_id, metadata in zip(result["ids"], result["metadatas"])
    ]


def _list_json() -> str:
    return json.dumps(_indexed_documents(), ensure_ascii=False)


@mcp.resource("docs://indexed")
def indexed_documents() -> str:
    """List IDs and metadata for documents in the local indexed collection."""
    return _list_json()


@mcp.resource("docs://indexed/{document_id}")
def indexed_document(document_id: str) -> str:
    """Read the text and metadata for one indexed chunk by its Chroma ID."""
    collection = open_existing_collection()
    if collection is None:
        raise ValueError(missing_index_message())
    result = collection.get(ids=[document_id], include=["documents", "metadatas"])
    if not result["ids"]:
        raise ValueError(f"No indexed document found with ID {document_id!r}")
    return json.dumps(
        {
            "id": result["ids"][0],
            "text": (result["documents"] or [""])[0],
            "metadata": (result["metadatas"] or [{}])[0] or {},
        },
        ensure_ascii=False,
    )


@mcp.tool()
def list_indexed_documents() -> str:
    """List IDs and metadata for chunks in the local indexed documentation."""
    return _list_json()


@mcp.tool()
def search_langchain_docs(query: str) -> str:
    """Search the local indexed Chroma vector database for LangChain documentation chunks matching the query."""
    from tools import retrieve_relevant_chunks

    return retrieve_relevant_chunks.invoke({"user_query": query})


@mcp.tool()
def fetch_langchain_llms_txt_index(section: str = "python") -> str:
    """Fetch official LangChain llms.txt documentation index (sections: master, python, langgraph, deepagents). Preferred live lookup tool."""
    from tools import fetch_llms_txt_index

    return fetch_llms_txt_index.invoke({"section": section})


@mcp.tool()
def fetch_up_to_date_documentation(query: str) -> str:
    """Search and fetch real-time, up-to-date documentation and web results using Tavily Search."""
    from tools import fetch_up_to_date_doc

    return fetch_up_to_date_doc.invoke({"query": query})


@mcp.tool()
def ask_documentation_assistant(user_question: str) -> str:
    """Query the full LangChain RAG agent with a question to get a synthesized answer based on documentation."""
    from langchain_agent import ask_agent

    messages = [{"role": "user", "content": user_question}]
    return ask_agent(messages)


if __name__ == "__main__":
    mcp.run()
