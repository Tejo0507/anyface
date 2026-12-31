"""Every web form page must be valid HTML with balanced tags and unique ids (issue #265)."""

from __future__ import annotations

from contextlib import closing
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Annotated, Literal

from anyface import App
from anyface.web import WebApp

VOID = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
     "meta", "param", "source", "track", "wbr"}
)


class HtmlValidator(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, tuple[int, int]]] = []
        self.ids: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id" and value is not None:
                self.ids.append(value)
        if tag not in VOID:
            self.stack.append((tag, self.getpos()))

    def handle_startendtag(self, tag, attrs):
        for key, value in attrs:
            if key == "id" and value is not None:
                self.ids.append(value)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.errors.append(f"unexpected </{tag}> at {self.getpos()}")
            return
        top, pos = self.stack[-1]
        if top != tag:
            self.errors.append(f"unclosed <{top}> at {pos} before </{tag}> at {self.getpos()}")
            for index in range(len(self.stack) - 1, -1, -1):
                if self.stack[index][0] == tag:
                    del self.stack[index:]
                    return
            return
        self.stack.pop()

    def validate(self, html: str) -> list[str]:
        self.feed(html)
        self.close()
        for tag, pos in self.stack:
            self.errors.append(f"unclosed <{tag}> at {pos}")
        seen: set[str] = set()
        for ident in self.ids:
            if ident in seen:
                self.errors.append(f"duplicate id {ident!r}")
            seen.add(ident)
        return self.errors


def _all_fields_app() -> App:
    app = App(title="Fields")

    @app
    def everything(
        text: Annotated[str, "Free text."],
        count: int = 1,
        flag: bool = False,
        mode: Literal["short", "long"] = "short",
        day: date | None = None,
        starts_at: datetime | None = None,
        file: Path | None = None,
        tags: list[str] | None = None,
        score: float = 0.5,
    ) -> list[dict]:
        return [{"text": text, "count": count}]

    @app
    def failing(value: int) -> str:
        return str(value)

    return app


def test_every_web_form_page_is_valid_html():
    def check(name: str, html: str) -> None:
        errors = HtmlValidator().validate(html)
        assert not errors, f"{name}: {errors}"

    app = _all_fields_app()
    specs = list(app.specs.values())
    host = "127.0.0.1:8080"
    with closing(WebApp(specs, "Fields")) as web:
        check("start", web.handle_get("/").body.decode())
        check("form with every field", web.handle_get("/run/everything").body.decode())
        check(
            "rejected form",
            web.handle_post("/run/everything", "application/x-www-form-urlencoded", b"").body.decode(),
        )
        check(
            "table result",
            web.handle_post(
                "/run/everything",
                "application/x-www-form-urlencoded",
                b"text=hello&count=2",
            ).body.decode(),
        )
        check("file upload form", web.handle_get("/run/failing").body.decode())
        check("error page", web.handle_get("/missing").body.decode())

    token = "secret"
    with closing(WebApp(specs, "Fields", token=token)) as locked:
        check("login page", locked.handle_get("/login").body.decode())
        check(
            "login error page",
            locked.handle_post("/login", "application/x-www-form-urlencoded", b"token=wrong").body.decode(),
        )
        assert locked.guard("GET", "/", {"Host": host}).headers == (("Location", "/login"),)


def test_validator_catches_unclosed_tags_and_duplicate_ids():
    assert HtmlValidator().validate("<div><p>hi</div>")
    assert HtmlValidator().validate('<div id="x"></div><span id="x"></span>')
    assert HtmlValidator().validate("<div><p>ok</p></div>") == []
