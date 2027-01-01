from contextlib import closing

from anyface import App
from anyface.web import WebApp


def run(web, name):
    boundary = "----anyface-test"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"name\"\r\n\r\nAda\r\n--{boundary}--\r\n"
    ).encode()
    response = web.handle_post(f"/run/{name}", f"multipart/form-data; boundary={boundary}", body)
    cookie = dict(response.headers)["Set-Cookie"]
    return cookie.split(";", 1)[0]


def recent(web, cookie):
    response = web.handle_get("/", cookie)
    body = response.body.decode()
    return response, body.split("Recent runs", 1)[1] if "Recent runs" in body else ""


def test_start_page_shows_only_this_browsers_recent_runs():
    app = App()

    @app
    def greet(name: str):
        return name

    @app
    def shout(name: str):
        return name.upper()

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        assert "Recent runs" not in web.handle_get("/").body.decode()
        first = run(web, "greet")
        second = run(web, "shout")
        response, mine = recent(web, first)
        assert "Greet" in mine
        assert "Shout" not in mine
        assert ("Cache-Control", "private, no-store") in response.headers
        _, theirs = recent(web, second)
        assert "Shout" in theirs
        assert "Greet" not in theirs
