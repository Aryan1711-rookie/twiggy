import json

from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.config import settings


@asynccontextmanager
async def connect_mcp(token):

    async with streamablehttp_client(
        settings.mcp_url,
        headers={
            "Authorization": f"Bearer {token}"
        }
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            yield session


async def execute_tool(session, name, arguments):

    result = await session.call_tool(
        name,
        arguments=arguments
    )

    content = "\n".join(
        getattr(item, "text", "")
        for item in result.content
    )

    if result.isError:

        return {
            "ok": False,
            "error": content
        }

    data = result.structuredContent

    if data is None:

        try:
            data = json.loads(content)

        except json.JSONDecodeError:
            data = content

    if isinstance(data, dict) and set(data) == {"result"}:
        data = data["result"]

    return {
        "ok": True,
        "data": data
    }