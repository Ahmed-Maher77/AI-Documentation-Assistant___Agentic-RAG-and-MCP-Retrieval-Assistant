"""
MCP Server for AI Documentation Assistant
Allows external clients (Claude Desktop, Cursor, Antigravity, MCP Inspector)
to search indexed documentation, fetch live web docs, and query the RAG agent over Model Context Protocol (MCP).
"""

import json
import os

from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("langchain-doc-assistant")


def _indexed_collection():
    """Open the persisted Chroma collection without initializing embeddings."""
    import chromadb

    client = chromadb.PersistentClient(path="./chroma_db")
    return client.get_or_create_collection(
        os.getenv("PINECONE_INDEX_NAME", "langchain-docs-index")
    )


def _indexed_documents() -> list[dict]:
    if not os.path.isdir("./chroma_db"):
        return []
    collection = _indexed_collection()
    result = collection.get(include=["metadatas"])
    documents = []
    for document_id, metadata in zip(result["ids"], result["metadatas"]):
        documents.append({"id": document_id, "metadata": metadata or {}})
    return documents


@mcp.resource("docs://indexed")
def indexed_documents() -> str:
    """List IDs and metadata for documents in the local indexed collection."""
    return json.dumps(_indexed_documents(), ensure_ascii=False)


@mcp.resource("docs://indexed/{document_id}")
def indexed_document(document_id: str) -> str:
    """Read the text and metadata for one indexed chunk by its Chroma ID."""
    result = _indexed_collection().get(
        ids=[document_id], include=["documents", "metadatas"]
    )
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
    return indexed_documents()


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
