from contextlib import closing

from anyface import App
from anyface.web import WebApp


def test_open_run_is_marked_in_recent_runs():
    app = App()

    @app
    def greet(name: str):
        return name

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        boundary = "----anyface-test"
        body = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"name\"\r\n\r\nAda\r\n--{boundary}--\r\n"
        ).encode()
        response = web.handle_post("/run/greet", f"multipart/form-data; boundary={boundary}", body)
        headers = dict(response.headers)
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        page = web.handle_get(headers["Location"], cookie).body.decode()
        assert page.count('aria-current="page"') == 2  # the link and its style
        empty = web.handle_get("/run/greet", cookie).body.decode()
        assert empty.count('aria-current="page"') == 1  # only the style
