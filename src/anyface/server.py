from __future__ import annotations

import os
import socket
import threading
import time
from collections.abc import Callable
from typing import Any

from anyface.network import host_message, is_host_error

START_TIMEOUT_SECONDS = 10.0
STOP_TIMEOUT_SECONDS = 5.0


class RunningServer:
    def __init__(self, url: str, stop: Callable[[], None]) -> None:
        self.url = url
        self._stop = stop
        self._stopped = False
        self._lock = threading.Lock()

    def stop(self) -> None:
        with self._lock:
            if self._stopped:
                return
            self._stopped = True
        self._stop()

    def __enter__(self) -> RunningServer:
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()

    def __repr__(self) -> str:
        return f"RunningServer(url={self.url!r})"


def port_error(port: int, error: OSError | None = None) -> RuntimeError:
    reason = f" ({error.strerror})" if error is not None and error.strerror else ""
    return RuntimeError(f"anyface: can't use port {port}{reason}. Pick another port, or stop what is using it.")


def server_error(host: str, port: int, error: OSError) -> RuntimeError:
    if is_host_error(error):
        reason = error.strerror or str(error)
        return RuntimeError(f"anyface: can't use host {host!r} ({reason}). Pick another host.")
    return port_error(port, error)


def bind_socket(host: str, port: int) -> socket.socket:
    sock: socket.socket | None = None
    try:
        infos = socket.getaddrinfo(host or None, port, type=socket.SOCK_STREAM)
        family, socktype, proto, _, sockaddr = infos[0]
        sock = socket.socket(family, socktype, proto)
        if os.name != "nt":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(sockaddr)
    except OSError as error:
        if sock is not None:
            sock.close()
        raise server_error(host, port, error) from None
    return sock


def start_uvicorn(
    app: Any,
    host: str,
    sock: socket.socket,
    url: str,
    on_stop: Callable[[], None] | None = None,
) -> RunningServer:
    try:
        import uvicorn
    except ImportError as error:
        sock.close()
        from anyface.rest import INSTALL_HINT

        raise SystemExit(INSTALL_HINT) from error

    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning"))
    failures: list[BaseException] = []

    def run() -> None:
        try:
            server.run(sockets=[sock])
        except BaseException as error:
            failures.append(error)

    def give_up() -> None:
        sock.close()
        if on_stop is not None:
            on_stop()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    deadline = time.monotonic() + START_TIMEOUT_SECONDS
    while not server.started:
        if failures or not thread.is_alive():
            give_up()
            raise port_error(port) from None
        if time.monotonic() > deadline:
            server.should_exit = True
            thread.join(STOP_TIMEOUT_SECONDS)
            give_up()
            raise RuntimeError(f"anyface: the server on port {port} did not start in time.") from None
        time.sleep(0.02)

    def stop() -> None:
        server.should_exit = True
        thread.join(STOP_TIMEOUT_SECONDS)
        if thread.is_alive():
            server.force_exit = True
            thread.join(STOP_TIMEOUT_SECONDS)
        if on_stop is not None:
            on_stop()

    return RunningServer(url, stop)
