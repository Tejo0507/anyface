import asyncio

import httpx
import pytest

from anyface import App
from anyface.app import parse_server_options
from anyface.mcp_server import create_mcp_http
from anyface.server import bind_socket, start_uvicorn


def test_mcp_http_options():
    options = parse_server_options(["--mcp", "--http", "--token-env", "TOKEN"], "app")
    assert options.http and options.token_env == "TOKEN"
    for args in (["--http"], ["--api", "--http"], ["--mcp", "--token-env"], ["--mcp", "--http", "--open"]):
        with pytest.raises(SystemExit):
            parse_server_options(args, "app")


def test_mcp_http_auth_and_tool_call():
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    calls = []
    app = App()

    @app
    def count() -> int:
        calls.append(1)
        return len(calls)

    host = "127.0.0.1"
    token = "fixture-token-for-mcp"
    asgi = create_mcp_http(list(app.specs.values()), "Tools", host, token)
    sock = bind_socket(host, 0)
    url = f"http://{host}:{sock.getsockname()[1]}/mcp"

    async def exercise():
        async with httpx.AsyncClient() as http:
            payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "count", "arguments": {}}}
            for headers in ({}, {"Authorization": "Bearer wrong"}):
                response = await http.post(url, json=payload, headers=headers)
                assert response.status_code == 401
            assert (await http.post(url, headers={"Host": "foreign.example"})).status_code == 400
            assert not calls

        async with (
            httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as http,
            streamable_http_client(url, http_client=http) as streams,
            ClientSession(streams[0], streams[1]) as session,
        ):
            await session.initialize()
            assert [tool.name for tool in (await session.list_tools()).tools] == ["count"]
            await session.call_tool("count", {})
            assert calls == [1]

    with start_uvicorn(asgi, host, sock, url):
        asyncio.run(exercise())
