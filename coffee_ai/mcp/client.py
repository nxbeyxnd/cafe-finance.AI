"""MCP через HTTP или в памяти и необязательный прогноз."""
import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.memory import create_connected_server_and_client_session


async def request(name, args):
    url = os.getenv("MCP_URL")
    if url:
        async with streamable_http_client(url) as (reader, writer, _):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                result = await session.call_tool(name, args)
    else:
        from .server import server
        async with create_connected_server_and_client_session(server) as session:
            result = await session.call_tool(name, args)
    if result.isError:
        raise ValueError(result.content[0].text)
    return result.structuredContent or json.loads(result.content[0].text)


def call(name, **args):
    return asyncio.run(request(name, args))


async def forecast():
    """Внешнему серверу передаём только координаты кофейни в Москве."""
    command = os.getenv("WEATHER_COMMAND")
    params = StdioServerParameters(command=command or "npx",
                                  args=[] if command else ["-y", "@pipeworx/mcp-open-meteo@0.2.1"])
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            await session.list_tools()
            result = await session.call_tool("forecast", {
                "latitude": 55.75, "longitude": 37.62, "forecast_days": 1,
                "hourly": ["temperature_2m"], "timezone": "Europe/Moscow"})
            data = json.loads(result.content[0].text)
            return max(data["hourly"]["temperature_2m"])


def weather():
    if os.getenv("WEATHER") != "1":
        return None
    try:
        return asyncio.run(asyncio.wait_for(forecast(), timeout=8))
    except Exception:
        return None
