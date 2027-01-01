from contextlib import closing

from anyface import App
from anyface.web import WebApp


def test_result_page_script_copies_its_link():
    app = App()

    @app
    def greet(name: str):
        return name

    with closing(WebApp(list(app.specs.values()), "Tools")) as web:
        body = web.handle_get("/run/greet").body.decode()
    assert "setupCopyLinkButton" in body
    assert 'location.pathname.indexOf("/jobs/")' in body
    assert 'button.textContent = "Copy link to this result"' in body
    assert "navigator.clipboard.writeText(location.href)" in body
    assert "Link copied. It works until the server stops." in body
    assert 'status.setAttribute("aria-live", "polite")' in body
