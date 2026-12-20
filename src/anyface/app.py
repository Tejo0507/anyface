from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, TypeVar

from anyface.reload import child_arguments, is_reload_child, run_reloader
from anyface.security import DEFAULT_TOKEN_ENV, read_token
from anyface.server import RunningServer
from anyface.spec import FunctionSpec, build_spec

F = TypeVar("F", bound=Callable[..., Any])

SERVER_FLAGS = ("--web", "--api", "--mcp")
RESERVED_NAMES = {"web", "api", "mcp", "help", "completion"}


class App:
    def __init__(self, title: str | None = None) -> None:
        self.title = title
        self.specs: dict[str, FunctionSpec] = {}

    def __call__(self, func: F) -> F:
        spec = build_spec(func)
        if spec.name in self.specs:
            raise ValueError(f"A function named '{spec.name}' is already registered.")
        clashing = RESERVED_NAMES & {param.name for param in spec.params}
        if clashing:
            raise ValueError(f"{spec.name}(): parameter names {sorted(clashing)} are reserved by anyface.")
        self.specs[spec.name] = spec
        return func

    def run(
        self,
        argv: Sequence[str] | None = None,
        prog: str | None = None,
        command: Sequence[str] | None = None,
        restart: Sequence[str] | None = None,
        script: Path | None = None,
    ) -> Any:
        argv = list(sys.argv[1:] if argv is None else argv)
        specs = list(self.specs.values())
        if not specs:
            raise RuntimeError("No functions registered. Decorate at least one function with @anyface.")

        prog = prog or Path(sys.argv[0]).name or "app"
        title = self.title or Path(sys.argv[0]).stem or "anyface"

        if argv[:1] == ["--completion"]:
            print(completion(specs, argv[1:], prog), end="")
            return None
        if not any(flag in argv for flag in SERVER_FLAGS):
            from anyface.cli import run_cli

            return run_cli(specs, argv, prog=prog)

        options = parse_server_options(argv, prog)
        if options.reload and not is_reload_child():
            script = script or (Path(sys.argv[0]) if sys.argv[0] else None)
            if script is None or not script.is_file():
                raise SystemExit("anyface: --reload needs a script file to watch.")
            restart = list(restart) if restart else [sys.executable, str(script)]
            if options.open:
                # Opened here, once, instead of by every restarted server.
                from anyface.browser import open_when_listening
                from anyface.web import dial_host

                open_when_listening(dial_host(options.host), options.port, page_url(options))
            run_reloader([*restart, *child_arguments(argv)], script)
            return None

        token = read_token(options.token_env) if options.token_env else None
        # The words that start this program again, for the commands shown under web form results.
        command = list(command) if command else (["python", sys.argv[0]] if sys.argv[0] else None)
        if options.web and options.api:
            from anyface.combined import serve_web_and_api

            serve_web_and_api(
                specs,
                title,
                options.host,
                options.port,
                token,
                command,
                options.token_env,
                options.open,
                options.cors_origin,
                options.root_path,
            )
        elif options.web:
            from anyface.web import serve_web

            serve_web(specs, title, options.host, options.port, token, command, options.open, options.root_path)
        elif options.api:
            from anyface.rest import serve_api

            serve_api(
                specs, title, options.host, options.port, token, options.open, options.cors_origin, options.root_path
            )
        else:
            from anyface.mcp_server import serve_mcp

            serve_mcp(specs, title)
        return None

    def serve(
        self,
        *,
        web: bool = False,
        api: bool = False,
        host: str = "127.0.0.1",
        port: int = 8000,
        token_env: str | bool | None = None,
    ) -> RunningServer:
        # The notebook form of run(["--web"]): returns at once instead of blocking the cell.
        specs = list(self.specs.values())
        if not specs:
            raise RuntimeError("No functions registered. Decorate at least one function with @anyface.")
        if not web and not api:
            raise ValueError("serve() needs web=True, api=True, or both.")
        if not 0 <= port <= 65535:
            raise ValueError(f"port must be between 0 and 65535, not {port}.")
        token_name = DEFAULT_TOKEN_ENV if token_env is True else token_env or None
        token = read_token(token_name) if token_name else None
        title = self.title or "anyface"
        if web and api:
            from anyface.combined import start_web_and_api

            return start_web_and_api(specs, title, host, port, token, token_env=token_name)
        if web:
            from anyface.web import start_web

            return start_web(specs, title, host, port, token)
        from anyface.rest import start_api

        return start_api(specs, title, host, port, token)


def page_url(options: argparse.Namespace) -> str:
    from anyface.web import local_url

    url = local_url(options.host, options.port)
    return url if options.web else url + "/docs"


def completion(specs: list[FunctionSpec], args: list[str], prog: str) -> str:
    from anyface.completion import SHELLS, completion_script

    if len(args) != 1 or args[0] not in SHELLS:
        raise SystemExit(f"usage: {prog} --completion {{{','.join(SHELLS)}}}")
    # The server's own options, read from its parser so the script never falls behind it.
    server_options = [flag for action in server_parser(prog)._actions for flag in action.option_strings if flag != "-h"]
    return completion_script(specs, prog, args[0], server_options)


def server_parser(prog: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=prog, description="Serve the registered functions.")
    parser.add_argument("--web", action="store_true", help="open a web form in the browser")
    parser.add_argument("--api", action="store_true", help="serve a REST API with OpenAPI docs (under /api with --web)")
    parser.add_argument("--mcp", action="store_true", help="serve an MCP server over stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--cors-origin",
        action="append",
        default=[],
        metavar="ORIGIN",
        help="allow browser apps on ORIGIN to call the REST API; repeat for several origins",
    )
    parser.add_argument(
        "--token-env",
        nargs="?",
        const=DEFAULT_TOKEN_ENV,
        metavar="NAME",
        help=f"require the token stored in environment variable NAME (default {DEFAULT_TOKEN_ENV})",
    )
    parser.add_argument(
        "--root-path",
        default="",
        metavar="PREFIX",
        help="start every link with PREFIX, for a reverse proxy that serves this under a sub-path such as /tools",
    )
    parser.add_argument("--reload", action="store_true", help="restart the server when the script changes")
    parser.add_argument("--open", action="store_true", help="open the web form, or the API docs, in your browser")
    return parser


def parse_server_options(argv: list[str], prog: str) -> argparse.Namespace:
    parser = server_parser(prog)
    options = parser.parse_args(argv)
    if options.open and options.mcp:
        parser.error("--open works with --web and --api; an MCP server has no page to open.")
    if options.reload and options.mcp:
        parser.error("--reload works with --web and --api; MCP clients restart a stdio server themselves.")
    if options.mcp and (options.web or options.api):
        parser.error("--mcp runs on its own; --web and --api can be combined.")
    if options.mcp and options.token_env:
        parser.error("--token-env protects --web and --api; an MCP server over stdio is already private.")
    if options.cors_origin and not options.api:
        parser.error("--cors-origin works with --api; the web form and MCP have no cross-origin callers.")
    if "*" in options.cors_origin and options.token_env:
        parser.error("--cors-origin '*' cannot be combined with --token-env; name each origin instead.")
    if options.root_path and options.mcp:
        parser.error("--root-path works with --web and --api; an MCP server over stdio has no links.")
    from anyface.web import clean_root_path

    try:
        options.root_path = clean_root_path(options.root_path)
    except ValueError as error:
        parser.error(str(error))
    return options
