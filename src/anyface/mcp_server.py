from __future__ import annotations

import asyncio
import contextlib
import inspect
from collections.abc import Callable
from typing import Any

from anyface.output import to_jsonable, to_line
from anyface.progress import Progress
from anyface.security import bearer_token, is_trusted_host, tokens_match, trusted_hosts, warn_if_public
from anyface.spec import FunctionSpec

INSTALL_HINT = 'The MCP server needs extra packages. Install them with: pip install "anyface-py[mcp]"'


def create_mcp(specs: list[FunctionSpec], title: str, **options: Any) -> Any:
    server = server_class()(title, **options)
    for spec in specs:
        server.add_tool(make_tool(spec), name=spec.name, description=spec.description or spec.name)
    return server


def server_class() -> Any:
    # The MCP SDK renamed FastMCP to MCPServer in version 2.
    try:
        from mcp.server.mcpserver import MCPServer

        return MCPServer
    except ImportError:
        pass
    try:
        from mcp.server.fastmcp import FastMCP

        return FastMCP
    except ImportError as error:
        raise SystemExit(INSTALL_HINT) from error


def context_class() -> Any:
    try:
        from mcp.server.mcpserver import Context

        return Context
    except ImportError:
        from mcp.server.fastmcp import Context

        return Context


def make_tool(spec: FunctionSpec) -> Callable[..., Any]:
    from anyface.schema import convert_arguments, json_default, json_field

    context_name = context_param_name(spec)

    async def tool(**arguments: Any) -> Any:
        context = arguments.pop(context_name, None) if context_name else None
        values = convert_arguments(spec, arguments)
        progress = mcp_progress(context, asyncio.get_running_loop()) if context is not None else None
        # Runs in a thread so slow or async user functions never block the MCP event loop.
        if spec.streams:
            result = await asyncio.to_thread(collect_stream, spec, values, progress)
        else:
            result = await asyncio.to_thread(spec.call, values, progress)
        return to_jsonable(result)

    parameters = []
    for param in spec.params:
        default = json_default(param)
        parameters.append(
            inspect.Parameter(
                param.name,
                inspect.Parameter.KEYWORD_ONLY,
                default=inspect.Parameter.empty if default is ... else default,
                annotation=json_field(param),
            )
        )

    tool.__name__ = spec.name
    if context_name:
        context_type = context_class()
        parameters.append(inspect.Parameter(context_name, inspect.Parameter.KEYWORD_ONLY, annotation=context_type))
        tool.__annotations__ = {context_name: context_type}
    tool.__signature__ = inspect.Signature(parameters)
    return tool


def collect_stream(spec: FunctionSpec, values: dict[str, Any], progress: Progress | None) -> list[Any]:
    # Each item goes out as a progress notification as it is produced; the full list is the result.
    # An exception halfway propagates, so the client gets a tool error after the items already sent.
    items: list[Any] = []
    try:
        for item in spec.iterate(values, progress):
            items.append(item)
            if progress is not None:
                progress(len(items), None, to_line(item))
    except Exception as error:
        # The SDK hides unexpected exceptions behind a generic message, so name the real one.
        raise tool_error(f"{spec.name} failed after {len(items)} item(s): {type(error).__name__}: {error}") from error
    return items


def tool_error(message: str) -> Exception:
    try:
        from mcp.server.mcpserver.exceptions import ToolError
    except ImportError:
        from mcp.server.fastmcp.exceptions import ToolError

    return ToolError(message)


def context_param_name(spec: FunctionSpec) -> str | None:
    # The MCP SDK hands its request context to the parameter typed Context. It is only asked for when the
    # function reports progress or streams, so other tools stay as they were, and its name stays clear of inputs.
    if not spec.progress_param and not spec.streams:
        return None
    taken = {param.name for param in spec.params}
    name = "anyface_context"
    while name in taken:
        name += "_"
    return name


def mcp_progress(context: Any, loop: asyncio.AbstractEventLoop) -> Progress:
    async def send(done: float, total: float | None, message: str) -> None:
        # Progress is best effort: a client that can't take it must never stop the function.
        with contextlib.suppress(Exception):
            await context.report_progress(done, total, message or None)

    def report(done: float, total: float | None, message: str) -> None:
        # The function runs in a worker thread, so the notification is handed to the server's event loop.
        asyncio.run_coroutine_threadsafe(send(done, total, message), loop)

    return Progress(report)


def serve_mcp(specs: list[FunctionSpec], title: str) -> None:
    # stdout carries the MCP protocol, so nothing else may be printed here.
    create_mcp(specs, title).run()


def create_mcp_http(specs: list[FunctionSpec], title: str, host: str, token: str | None) -> Any:
    cls = server_class()
    if not hasattr(cls, "streamable_http_app"):
        raise SystemExit("Streamable HTTP needs a newer MCP SDK. Run: pip install --upgrade mcp")
    from starlette.datastructures import Headers
    from starlette.responses import JSONResponse

    # SDK 1 configures its bind host on FastMCP, SDK 2 on the HTTP app.
    if "host" in inspect.signature(cls.streamable_http_app).parameters:
        app = create_mcp(specs, title).streamable_http_app(host=host)
    else:
        app = create_mcp(specs, title, host=host).streamable_http_app()
    allowed = trusted_hosts(host)

    async def guarded(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            headers = Headers(scope=scope)
            if not is_trusted_host(headers.get("host"), allowed):
                await JSONResponse({"detail": "Untrusted host."}, 400)(scope, receive, send)
                return
            if token is not None and not tokens_match(bearer_token(headers.get("authorization")), token):
                response = JSONResponse({"detail": "Bearer token required."}, 401, {"WWW-Authenticate": "Bearer"})
                await response(scope, receive, send)
                return
        await app(scope, receive, send)

    return guarded


def serve_mcp_http(specs: list[FunctionSpec], title: str, host: str, port: int, token: str | None) -> None:
    from anyface.rest import run_server
    from anyface.web import check_port_free, display_host

    check_port_free(host, port)
    app = create_mcp_http(specs, title, host, token)
    warn_if_public(host, "MCP server", protected=token is not None)
    print(f"anyface: MCP server running at http://{display_host(host)}:{port}/mcp")
    run_server(app, host, port)
