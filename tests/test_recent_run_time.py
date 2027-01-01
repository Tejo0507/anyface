import re
from contextlib import closing

from anyface import App
from anyface.web import WebApp


def test_recent_run_time_has_exact_datetime():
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
        cookie = dict(response.headers)["Set-Cookie"].split(";", 1)[0]
        page = web.handle_get("/run/greet", cookie).body.decode()
    match = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)">([^<]+ UTC)</time>', page)
    assert match
    assert match.group(1).replace("T", " ").replace("Z", " UTC") == match.group(2)
    assert "localizeRecentTimes" in page
    assert "toLocaleString()" in page
