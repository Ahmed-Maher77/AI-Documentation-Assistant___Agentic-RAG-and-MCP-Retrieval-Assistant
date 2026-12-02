# Task evidence

| Part ID | Status | Implementation and proof |
| --- | --- | --- |
| S11-P1 | Covered | `mcp_server.py` registers `docs://indexed` and `docs://indexed/{document_id}` resources and the `list_indexed_documents` tool; the index location comes from `CHROMA_DB_PATH` / `PINECONE_INDEX_NAME` via the shared `chroma_config.py`, and reads never create a missing index. `tests/test_mcp_stdio.py` seeds a temporary Chroma DB (2 documents, explicit ids and embeddings, no Ollama/network), starts the server over stdio with `mcp.ClientSession`, and checks tool/resource/template discovery, the list resource, a by-id read, an unknown-id error, the list tool, and that a missing DB or collection returns `[]`/a not-found error without creating anything. Verified with `uv sync --group dev` then `uv run pytest -q` (3 passed). `search_langchain_docs` still needs embeddings/Ollama/Tavily at call time and is not exercised. |
