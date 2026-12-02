import asyncio
import json
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import chromadb
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError

ROOT = Path(__file__).resolve().parents[1]
COLLECTION = "test-docs-index"
DOCS = {
    "11111111-1111-1111-1111-111111111111": ("Alpha text about chains.", {"source": "a.md"}),
    "22222222-2222-2222-2222-222222222222": ("Beta text about agents.", {"source": "b.md"}),
}


SEED_SCRIPT = """
import json, sys, chromadb
path, name, docs = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
collection = chromadb.PersistentClient(path=path).create_collection(name)
ids = list(docs)
collection.add(
    ids=ids,
    documents=[docs[i][0] for i in ids],
    metadatas=[docs[i][1] for i in ids],
    embeddings=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
)
"""


def seed_db(path: Path, name: str = COLLECTION, docs: dict = DOCS) -> None:
    """Seed Chroma in a child process so no handle stays open in the test process."""
    subprocess.run(
        [sys.executable, "-c", SEED_SCRIPT, str(path), name, json.dumps(docs)],
        check=True,
    )


@asynccontextmanager
async def server_session(db_path: Path):
    env = {
        **os.environ,
        "CHROMA_DB_PATH": str(db_path),
        "PINECONE_INDEX_NAME": COLLECTION,
    }
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(ROOT / "mcp_server.py")],
        cwd=str(ROOT),
        env=env,
    )
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            yield session


def test_stdio_session_reads_seeded_index(tmp_path):
    db_path = tmp_path / "chroma"
    seed_db(db_path)
    real_id = next(iter(DOCS))

    async def exercise():
        async with server_session(db_path) as session:
            tools = {t.name for t in (await session.list_tools()).tools}
            assert {"list_indexed_documents", "search_langchain_docs"} <= tools

            uris = {str(r.uri) for r in (await session.list_resources()).resources}
            assert "docs://indexed" in uris
            templates = await session.list_resource_templates()
            assert "docs://indexed/{document_id}" in {
                t.uriTemplate for t in templates.resourceTemplates
            }

            listed = json.loads(
                (await session.read_resource("docs://indexed")).contents[0].text
            )
            assert {d["id"] for d in listed} == set(DOCS)
            assert {d["id"]: d["metadata"] for d in listed} == {
                i: DOCS[i][1] for i in DOCS
            }

            one = json.loads(
                (await session.read_resource(f"docs://indexed/{real_id}")).contents[0].text
            )
            assert one == {"id": real_id, "text": DOCS[real_id][0], "metadata": DOCS[real_id][1]}

            with pytest.raises(McpError, match="No indexed document found"):
                await session.read_resource("docs://indexed/does-not-exist")

            result = await session.call_tool("list_indexed_documents", {})
            assert not result.isError
            assert json.loads(result.content[0].text) == listed

    asyncio.run(exercise())


def test_missing_db_lists_empty_and_creates_nothing(tmp_path):
    db_path = tmp_path / "missing_chroma"

    async def exercise():
        async with server_session(db_path) as session:
            listed = await session.read_resource("docs://indexed")
            assert json.loads(listed.contents[0].text) == []
            result = await session.call_tool("list_indexed_documents", {})
            assert json.loads(result.content[0].text) == []
            with pytest.raises(McpError, match="No indexed collection"):
                await session.read_resource("docs://indexed/some-id")

    asyncio.run(exercise())
    assert not db_path.exists()


def test_missing_collection_in_existing_db_is_not_created(tmp_path):
    db_path = tmp_path / "chroma"
    seed_db(db_path, name="other-collection")

    async def exercise():
        async with server_session(db_path) as session:
            listed = await session.read_resource("docs://indexed")
            assert json.loads(listed.contents[0].text) == []
            with pytest.raises(McpError, match="No indexed collection"):
                await session.read_resource("docs://indexed/some-id")

    asyncio.run(exercise())
    names = [c.name for c in chromadb.PersistentClient(path=str(db_path)).list_collections()]
    assert names == ["other-collection"]
