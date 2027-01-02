from __future__ import annotations

import errno
import socket

import pytest

from anyface import network, server, web
from anyface.options import ServerOptions


class BindFailure:
    def __init__(self, error: OSError) -> None:
        self.error = error
        self.closed = False

    def setsockopt(self, *args: object) -> None:
        pass

    def bind(self, address: object) -> None:
        raise self.error

    def close(self) -> None:
        self.closed = True

    def __enter__(self) -> BindFailure:
        return self

    def __exit__(self, *args: object) -> bool:
        self.close()
        return False


def assert_host_error(message: str, host: str) -> None:
    assert f"can't use host {host!r}" in message
    assert "--host" in message
    assert "--port" not in message


def assert_programmatic_host_error(message: str, host: str) -> None:
    assert f"can't use host {host!r}" in message
    assert "Pick another host." in message
    assert "--host" not in message
    assert "--port" not in message


@pytest.mark.parametrize(
    ("host", "error"),
    [
        ("nope.invalid", socket.gaierror(socket.EAI_NONAME, "Name or service not known")),
        ("192.0.2.25", OSError(errno.EADDRNOTAVAIL, "Cannot assign requested address")),
    ],
)
def test_check_port_free_explains_host_errors(monkeypatch, host, error):
    probe = BindFailure(error)
    monkeypatch.setattr(network.socket, "socket", lambda *args, **kwargs: probe)

    with pytest.raises(SystemExit) as caught:
        network.check_port_free(host, 8123)

    assert_host_error(str(caught.value), host)
    assert probe.closed


def test_check_port_free_keeps_port_in_use_message(monkeypatch):
    error = OSError(errno.EADDRINUSE, "Address already in use")
    monkeypatch.setattr(network.socket, "socket", lambda *args, **kwargs: BindFailure(error))

    with pytest.raises(SystemExit) as caught:
        network.check_port_free("127.0.0.1", 8123)

    assert "can't use port 8123" in str(caught.value)
    assert "--port" in str(caught.value)
    assert "--host" not in str(caught.value)


def test_bind_socket_explains_a_hostname_resolution_error(monkeypatch):
    error = socket.gaierror(socket.EAI_NONAME, "Name or service not known")

    def fail_lookup(*args, **kwargs):
        raise error

    monkeypatch.setattr(server.socket, "getaddrinfo", fail_lookup)

    with pytest.raises(RuntimeError) as caught:
        server.bind_socket("nope.invalid", 8123)

    assert_programmatic_host_error(str(caught.value), "nope.invalid")


def test_bind_socket_explains_an_address_not_assigned_to_this_computer(monkeypatch):
    error = OSError(errno.EADDRNOTAVAIL, "Cannot assign requested address")
    probe = BindFailure(error)
    monkeypatch.setattr(
        server.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("192.0.2.25", 8123))],
    )
    monkeypatch.setattr(server.socket, "socket", lambda *args, **kwargs: probe)

    with pytest.raises(RuntimeError) as caught:
        server.bind_socket("192.0.2.25", 8123)

    assert_programmatic_host_error(str(caught.value), "192.0.2.25")
    assert probe.closed


@pytest.mark.parametrize(
    ("host", "error"),
    [
        ("nope.invalid", socket.gaierror(socket.EAI_NONAME, "Name or service not known")),
        ("192.0.2.25", OSError(errno.EADDRNOTAVAIL, "Cannot assign requested address")),
    ],
)
@pytest.mark.parametrize(
    ("start_server", "exception"),
    [(web.serve_web, SystemExit), (web.start_web, RuntimeError)],
)
def test_web_start_paths_explain_host_errors(monkeypatch, start_server, exception, host, error):
    class App:
        closed = False

        def close(self):
            self.closed = True

    app = App()
    monkeypatch.setattr(web, "app_from", lambda *args, **kwargs: app)

    def fail_bind(*args, **kwargs):
        raise error

    monkeypatch.setattr(web, "FormServer", fail_bind)

    with pytest.raises(exception) as caught:
        start_server([], "Tools", ServerOptions(host=host, port=8123))

    if exception is SystemExit:
        assert_host_error(str(caught.value), host)
    else:
        assert_programmatic_host_error(str(caught.value), host)
    assert app.closed


def test_bind_socket_explains_socket_creation_errors(monkeypatch):
    error = OSError(errno.EAFNOSUPPORT, "Address family not supported by protocol")
    monkeypatch.setattr(
        server.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET6, socket.SOCK_STREAM, 0, "", ("::1", 8123, 0, 0))],
    )

    def fail_socket(*args, **kwargs):
        raise error

    monkeypatch.setattr(server.socket, "socket", fail_socket)

    with pytest.raises(RuntimeError) as caught:
        server.bind_socket("::1", 8123)

    assert "can't use port 8123" in str(caught.value)
    assert "Pick another port" in str(caught.value)
    assert "--host" not in str(caught.value)


def test_bind_socket_keeps_port_in_use_message(monkeypatch):
    error = OSError(errno.EADDRINUSE, "Address already in use")
    probe = BindFailure(error)
    monkeypatch.setattr(
        server.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("127.0.0.1", 8123))],
    )
    monkeypatch.setattr(server.socket, "socket", lambda *args, **kwargs: probe)

    with pytest.raises(RuntimeError) as caught:
        server.bind_socket("127.0.0.1", 8123)

    assert "can't use port 8123" in str(caught.value)
    assert "Pick another port" in str(caught.value)
    assert "--host" not in str(caught.value)
    assert probe.closed


@pytest.mark.parametrize(
    ("start_server", "exception", "port_advice"),
    [(web.serve_web, SystemExit, "--port"), (web.start_web, RuntimeError, "Pick another port")],
)
def test_web_start_paths_keep_port_in_use_message(monkeypatch, start_server, exception, port_advice):
    class App:
        closed = False

        def close(self):
            self.closed = True

    app = App()
    error = OSError(errno.EADDRINUSE, "Address already in use")
    monkeypatch.setattr(web, "app_from", lambda *args, **kwargs: app)

    def fail_bind(*args, **kwargs):
        raise error

    monkeypatch.setattr(web, "FormServer", fail_bind)

    with pytest.raises(exception) as caught:
        start_server([], "Tools", ServerOptions(host="127.0.0.1", port=8123))

    assert "can't use port 8123" in str(caught.value)
    assert port_advice in str(caught.value)
    assert "--host" not in str(caught.value)
    assert app.closed
