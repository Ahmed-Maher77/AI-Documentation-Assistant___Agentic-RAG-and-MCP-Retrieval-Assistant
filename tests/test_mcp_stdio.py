import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


ROOT = Path(__file__).resolve().parents[1]


def test_stdio_session_lists_tools_resources_and_calls_tool():
    async def exercise_client():
        server = StdioServerParameters(
            command=sys.executable,
            args=[str(ROOT / "mcp_server.py")],
            cwd=str(ROOT),
        )
        async with stdio_client(server) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                tools = await session.list_tools()
                tool_names = {tool.name for tool in tools.tools}
                assert "list_indexed_documents" in tool_names
                assert "search_langchain_docs" in tool_names

                resources = await session.list_resources()
                resource_uris = {str(resource.uri) for resource in resources.resources}
                assert "docs://indexed" in resource_uris
                resource = await session.read_resource("docs://indexed")
                assert json.loads(resource.contents[0].text) == []

                templates = await session.list_resource_templates()
                template_uris = {template.uriTemplate for template in templates.resourceTemplates}
                assert "docs://indexed/{document_id}" in template_uris

                result = await session.call_tool("list_indexed_documents", {})
                assert not result.isError
                assert json.loads(result.content[0].text) == []

    asyncio.run(exercise_client())
