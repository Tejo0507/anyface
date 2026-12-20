from __future__ import annotations

import base64
import email.policy
import hashlib
import hmac
import json
import mimetypes
import re
import secrets
import socket
import sys
import tempfile
import threading
import time
import traceback
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from email.parser import BytesParser
from html import escape
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from string import Template
from typing import Any
from urllib.parse import parse_qs, quote, unquote

from anyface.commands import cli_command, curl_command
from anyface.output import to_jsonable, to_text
from anyface.progress import Progress, progress_text
from anyface.security import (
    DEFAULT_TOKEN_ENV,
    bearer_token,
    is_same_origin,
    is_trusted_host,
    tokens_match,
    trusted_hosts,
    warn_if_public,
)
from anyface.server import RunningServer, port_error
from anyface.spec import ConversionError, FunctionSpec, Param, choice_label

PAGE = Template(resources.files("anyface").joinpath("templates/page.html").read_text(encoding="utf-8"))
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"}
# The first bytes of common formats, so returned bytes get a name that previews and opens correctly.
FILE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
    (b"%PDF-", ".pdf"),
    (b"PK\x03\x04", ".zip"),
)
MAX_BODY_BYTES = 200 * 1024 * 1024
# A run that takes longer than this moves to a page that refreshes until it is done.
QUICK_RUN_SECONDS = 2.0
REFRESH_SECONDS = 1
# Finished runs kept for their result pages; the oldest go first.
MAX_JOBS = 100
SESSION_COOKIE = "anyface_session"
OPEN_PATHS = {"/login", "/favicon.ico", "/health"}
# A bigger table is slow to draw and hard to read; the full result is still in the JSON under it.
MAX_TABLE_ROWS = 500
ROOT_PATH_PART = re.compile(r"[A-Za-z0-9._~-]+")

# Ctrl+Enter submits the form from any field, and the Copy buttons on text results use the clipboard.
# The page allows this one script by its hash, so no other script can run.
PAGE_SCRIPT = """
(function () {
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" || !(event.ctrlKey || event.metaKey) || !event.target.form) return;
    event.preventDefault();
    event.target.form.requestSubmit();
  });

  function selectText(pre) {
    var range = document.createRange();
    range.selectNodeContents(pre);
    var selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  }

  function reportCopy(button, ok) {
    var status = button.closest(".output").querySelector(".copy-status");
    button.textContent = ok ? "Copied" : "Copy failed";
    status.textContent = ok
      ? "Copied to the clipboard."
      : "The text is selected. Press Ctrl+C, or Cmd+C on macOS, to copy it.";
    setTimeout(function () {
      button.textContent = "Copy";
      status.textContent = "";
    }, 2000);
  }

  document.querySelectorAll(".output button.copy").forEach(function (button) {
    button.hidden = false;
    button.addEventListener("click", function () {
      var pre = button.closest(".output").querySelector("pre");
      if (!navigator.clipboard) {
        selectText(pre);
        reportCopy(button, false);
        return;
      }
      navigator.clipboard.writeText(pre.textContent).then(
        function () { reportCopy(button, true); },
        function () { selectText(pre); reportCopy(button, false); }
      );
    });
  });
})();
"""
PAGE_SCRIPT_HASH = "sha256-" + base64.b64encode(hashlib.sha256(PAGE_SCRIPT.encode("utf-8")).digest()).decode("ascii")

SECURITY_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    # same-origin, not no-referrer: with no-referrer, browsers send "Origin: null" on the form's own posts.
    ("Referrer-Policy", "same-origin"),
    (
        "Content-Security-Policy",
        f"default-src 'none'; script-src '{PAGE_SCRIPT_HASH}'; style-src 'unsafe-inline'; img-src 'self'; "
        "form-action 'self'; frame-ancestors 'none'",
    ),
)

Fields = dict[str, list[str]]
Files = dict[str, list[tuple[str, bytes]]]


class FormServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second server bind a port that is already in use,
    # so a taken port would never be reported there. Elsewhere it only skips TIME_WAIT.
    allow_reuse_address = sys.platform != "win32"


@dataclass
class Response:
    status: int
    body: bytes
    content_type: str = "text/html; charset=utf-8"
    headers: tuple[tuple[str, str], ...] = ()


class Job:
    # One run of a function, in its own thread, so a slow run can be followed from another page.
    def __init__(self, token: str, spec: FunctionSpec, fields: Fields, values: dict[str, Any]) -> None:
        self.token = token
        self.spec = spec
        self.fields = fields
        self.values = values
        self.started = time.monotonic()
        self.finished = threading.Event()
        self.result: Any = None
        self.error: str | None = None
        self.progress: tuple[float, float | None, str] | None = None
        self.result_html: str | None = None

    def run(self) -> None:
        try:
            if self.spec.streams:
                # No live updates in the form: every item is shown once the function finishes.
                # Items produced before a failure are kept, so they can be shown above the error.
                self.result = []
                for item in self.spec.iterate(self.values, Progress(self.report)):
                    self.result.append(item)
            else:
                self.result = self.spec.call(self.values, Progress(self.report))
        except Exception as error:
            traceback.print_exc()
            self.error = f"{type(error).__name__}: {error}"
        finally:
            self.finished.set()

    def report(self, done: float, total: float | None, message: str) -> None:
        self.progress = (done, total, message)


class WebApp:
    def __init__(
        self,
        specs: list[FunctionSpec],
        title: str,
        bind_host: str = "127.0.0.1",
        token: str | None = None,
        command: Sequence[str] | None = None,
        api_url: str | None = None,
        token_env: str | None = None,
        root_path: str = "",
    ) -> None:
        self.specs = {spec.name: spec for spec in specs}
        self.title = title
        # The sub-path a reverse proxy serves the form under, such as "/tools"; every link starts with it.
        self.root = clean_root_path(root_path)
        # How to run the same call outside the browser; each line is shown only when it is set.
        self.command = list(command) if command else None
        self.api_url = api_url
        # The variable the token came from, so the curl line can read it instead of showing it.
        self.token_env = (token_env or DEFAULT_TOKEN_ENV) if token else None
        self.allowed_hosts = trusted_hosts(bind_host)
        self.token = token
        self.session = session_value(token) if token else None
        self.downloads: dict[str, Path] = {}
        self.jobs: dict[str, Job] = {}
        self.jobs_lock = threading.Lock()
        self.wait_seconds = QUICK_RUN_SECONDS
        self._upload_dir = tempfile.TemporaryDirectory(prefix="anyface-")
        self.upload_dir = Path(self._upload_dir.name)

    def close(self) -> None:
        self._upload_dir.cleanup()

    def guard(self, method: str, path: str, headers: Mapping[str, str]) -> Response | None:
        return self.check_request(method, headers) or self.require_login(method, path, headers)

    def check_request(self, method: str, headers: Mapping[str, str]) -> Response | None:
        if not is_trusted_host(headers.get("Host"), self.allowed_hosts):
            return message_page(400, "Bad request", "This server only answers requests addressed to localhost.")
        same_origin = is_same_origin(headers.get("Origin"), headers.get("Host"), headers.get("Sec-Fetch-Site"))
        if method == "POST" and not same_origin:
            return message_page(403, "Blocked", "This form can only be submitted from its own page.")
        return None

    def require_login(self, method: str, path: str, headers: Mapping[str, str]) -> Response | None:
        if self.token is None or self.local_path(path) in OPEN_PATHS or self.is_logged_in(headers):
            return None
        if method == "POST":
            return message_page(401, "Log in first", "Your session has ended. Log in again, then run the form.")
        return redirect(self.root + "/login")

    def local_path(self, path: str) -> str:
        # Most proxies strip the sub-path before passing a request on; one that keeps it works too.
        path = clean_path(path)
        if self.root and (path == self.root or path.startswith(self.root + "/")):
            return path[len(self.root) :] or "/"
        return path

    def is_logged_in(self, headers: Mapping[str, str]) -> bool:
        cookie = SimpleCookie(headers.get("Cookie") or "").get(SESSION_COOKIE)
        if cookie is not None and tokens_match(cookie.value, self.session):
            return True
        return tokens_match(bearer_token(headers.get("Authorization")), self.token)

    def log_in(self, fields: Fields) -> Response:
        if not tokens_match(first(fields, "token").strip(), self.token):
            return login_page("That token is not right.", status=401, root=self.root)
        # HttpOnly hides the cookie from scripts; SameSite=Strict keeps other sites from sending it.
        cookie = f"{SESSION_COOKIE}={self.session}; HttpOnly; SameSite=Strict; Path={self.root or '/'}"
        return redirect(self.root + "/", (("Set-Cookie", cookie),))

    def handle_get(self, path: str) -> Response:
        path = self.local_path(path)
        if path == "/health":
            return Response(200, b'{"status": "ok"}', content_type="application/json")
        if path == "/login":
            return login_page(root=self.root) if self.token else redirect(self.root + "/")
        if path == "/":
            if len(self.specs) == 1:
                return self.form_page(next(iter(self.specs.values())))
            return self.index_page()
        if path.startswith("/run/") and path[5:] in self.specs:
            return self.form_page(self.specs[path[5:]])
        if path.startswith("/download/"):
            return self.download(path[10:])
        if path.startswith("/jobs/"):
            return self.job_page(path[6:])
        if path == "/favicon.ico":
            return Response(204, b"")
        return not_found(self.root)

    def handle_post(self, path: str, content_type: str, body: bytes) -> Response:
        path = self.local_path(path)
        if path == "/login" and self.token:
            return self.log_in(parse_form(content_type, body)[0])
        spec = self.specs.get(path.removeprefix("/run/")) if path.startswith("/run/") else None
        if spec is None:
            return not_found(self.root)

        fields, files = parse_form(content_type, body)
        values, errors = self.collect_values(spec, fields, files)
        if errors:
            return self.form_page(spec, fields, errors=errors)

        job = self.start_job(spec, fields, values)
        # Quick runs answer this request as before; slow ones move to a page that follows their progress.
        if job.finished.wait(self.wait_seconds):
            return self.finished_page(job)
        return redirect(f"{self.root}/jobs/{job.token}")

    def start_job(self, spec: FunctionSpec, fields: Fields, values: dict[str, Any]) -> Job:
        job = Job(secrets.token_urlsafe(16), spec, fields, values)
        with self.jobs_lock:
            self.jobs[job.token] = job
            finished = [token for token, old in self.jobs.items() if old.finished.is_set()]
            for token in finished[: max(0, len(self.jobs) - MAX_JOBS)]:
                del self.jobs[token]
        threading.Thread(target=job.run, daemon=True).start()
        return job

    def job_page(self, token: str) -> Response:
        job = self.jobs.get(token)
        if job is None:
            return not_found(self.root)
        if job.finished.is_set():
            return self.finished_page(job)
        return running_page(job, back_link=len(self.specs) > 1, root=self.root)

    def finished_page(self, job: Job) -> Response:
        # Built once, so reloading a finished job's page shows the same result and download links.
        if job.result_html is None:
            if job.error is not None:
                partial = self.result_box(job.result) if job.result else ""
                job.result_html = partial + error_box(job.error)
            else:
                job.result_html = self.result_box(job.result, self.commands_html(job.spec, job.values))
        return self.form_page(job.spec, job.fields, result_html=job.result_html)

    def collect_values(self, spec: FunctionSpec, fields: Fields, files: Files) -> tuple[dict[str, Any], dict[str, str]]:
        values: dict[str, Any] = {}
        errors: dict[str, str] = {}

        for param in spec.params:
            if param.kind == "model":
                self.collect_model(param, fields, files, values, errors)
                continue
            if param.kind == "bool":
                values[param.name] = param.name in fields
                continue

            raw = self.raw_value(param, fields, files)
            if raw is None:
                if param.required:
                    errors[param.name] = "This field is required."
                continue

            try:
                values[param.name] = param.convert(raw)
            except ConversionError as error:
                errors[param.name] = str(error)

        return values, errors

    def collect_model(
        self, param: Param, fields: Fields, files: Files, values: dict[str, Any], errors: dict[str, str]
    ) -> None:
        given: dict[str, Any] = {}
        touched = False
        for field in param.fields:
            shown = form_field(field, param)
            if field.kind == "bool":
                given[field.name] = shown.name in fields
                touched = touched or given[field.name] != field.default
                continue
            raw = self.raw_value(shown, fields, files)
            if raw is None:
                continue
            touched = True
            try:
                given[field.name] = field.convert(raw)
            except ConversionError as error:
                errors[shown.name] = str(error)

        # An optional model left completely blank keeps its default instead of being built.
        if not param.required and not touched:
            values[param.name] = param.default
            return
        for field in param.fields:
            if field.required and field.name not in given:
                errors.setdefault(form_field(field, param).name, "This field is required.")
        if any(form_field(field, param).name in errors for field in param.fields):
            return
        try:
            values[param.name] = param.convert(given)
        except ConversionError as error:
            errors[param.name] = str(error)

    def raw_value(self, param: Param, fields: Fields, files: Files) -> Any:
        if is_file_input(param):
            saved = [self.save_upload(name, content) for name, content in files.get(param.name, [])]
            if not saved:
                return None
            return saved if param.kind == "list" else saved[0]

        if param.kind == "list" and param.item_kind == "choice":
            return fields.get(param.name) or None
        text = first(fields, param.name)
        if param.kind in ("list", "dict"):
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            return lines or None
        if not text.strip():
            return None
        # Text is passed on exactly as typed; only numbers, paths and choices are trimmed.
        return text if param.kind == "str" else text.strip()

    def save_upload(self, filename: str, content: bytes) -> Path:
        folder = self.upload_dir / secrets.token_hex(4)
        folder.mkdir()
        # Only the last part of the name is kept, so an upload can never escape its folder.
        target = folder / (Path(filename.replace("\\", "/")).name or "upload")
        target.write_bytes(content)
        return target

    def commands_html(self, spec: FunctionSpec, values: dict[str, Any]) -> str:
        # An uploaded file only exists on this server, so neither command could repeat the call.
        if uses_uploaded_file(spec, values):
            return ""
        parts = []
        line = cli_command(self.command, spec, values, subcommand=len(self.specs) > 1) if self.command else None
        if line:
            parts.append(f"<p>Command line</p><pre>{escape(line)}</pre>")
        if self.api_url:
            line = curl_command(self.api_url, spec, values, self.token_env)
            parts.append(f"<p>REST API</p><pre>{escape(line)}</pre>")
        if not parts:
            return ""
        return f'<div class="commands"><h3>Run it again</h3>{"".join(parts)}</div>'

    def result_box(self, result: Any, commands_html: str = "") -> str:
        if is_file_result(result):
            parts = [self.file_link(result)]
        elif isinstance(result, (list, tuple)) and any(is_file_result(item) for item in result):
            # Each file gets its own link; anything else in the list is still shown as text.
            parts = [self.file_link(item) if is_file_result(item) else text_block(item) for item in result]
        elif (rows := table_rows(result)) is not None:
            # The JSON stays one click away, so the Copy button still gives the exact data.
            parts = [table_block(rows), f"<details><summary>JSON</summary>{text_block(rows)}</details>"]
        else:
            parts = [text_block(result)]
        return f'<section class="card result"><h2>Result</h2>{"".join(parts)}{commands_html}</section>'

    def file_link(self, result: Path | bytes) -> str:
        file = result if isinstance(result, Path) else self.save_result_bytes(bytes(result))
        token = secrets.token_urlsafe(16)
        self.downloads[token] = file
        link = escape(f"{self.root}/download/{token}")
        name = escape(file.name)
        image = f'<img src="{link}" alt="{name}">' if file.suffix.lower() in IMAGE_SUFFIXES else ""
        return f'<div class="file">{image}<a href="{link}" download="{name}">Download {name}</a></div>'

    def save_result_bytes(self, content: bytes) -> Path:
        # Kept in the app's private folder next to uploads, and removed with it when the server stops.
        return self.save_upload("result" + guess_suffix(content), content)

    def form_page(
        self,
        spec: FunctionSpec,
        fields: Fields | None = None,
        errors: dict[str, str] | None = None,
        result_html: str = "",
    ) -> Response:
        submitted = fields is not None
        fields = fields or {}
        errors = errors or {}
        back = back_header(self.root) if len(self.specs) > 1 else ""
        description = f'<p class="description">{escape(spec.description)}</p>' if spec.description else ""
        focus = focus_target(spec, errors)
        inputs = "".join(render_input(param, fields, errors, submitted, focus) for param in spec.params)
        body = (
            f"{back}<h1>{escape(title_case(spec.name))}</h1>{description}"
            f'<form class="card" method="post" action="{escape(self.root)}/run/{quote(spec.name)}"'
            ' enctype="multipart/form-data">'
            f'{inputs}<button type="submit">Run</button></form>{result_html}<script>{PAGE_SCRIPT}</script>'
        )
        return page(title_case(spec.name), body)

    def index_page(self) -> Response:
        links = "".join(
            f'<a href="{escape(self.root)}/run/{quote(spec.name)}">'
            f"{escape(title_case(spec.name))}<span>{escape(spec.summary)}</span></a>"
            for spec in self.specs.values()
        )
        body = f'<h1>{escape(self.title)}</h1><nav class="card functions">{links}</nav>'
        return page(self.title, body)

    def download(self, token: str) -> Response:
        file = self.downloads.get(token)
        if file is None or not file.is_file():
            return not_found()
        content_type = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        # Always a download, never rendered as a page, so a returned HTML or SVG file can't run scripts here.
        disposition = f"attachment; filename*=UTF-8''{quote(file.name)}"
        return Response(200, file.read_bytes(), content_type, (("Content-Disposition", disposition),))


def is_file_input(param: Param) -> bool:
    return param.kind == "path" or (param.kind == "list" and param.item_kind == "path")


def uses_uploaded_file(spec: FunctionSpec, values: dict[str, Any]) -> bool:
    for param in spec.params:
        value = values.get(param.name)
        if value is None:
            continue
        if is_file_input(param):
            return True
        if param.kind == "model" and any(
            is_file_input(field) and getattr(value, field.name, None) is not None for field in param.fields
        ):
            return True
    return False


def is_file_result(value: Any) -> bool:
    return isinstance(value, (bytes, bytearray)) or (isinstance(value, Path) and value.is_file())


def guess_suffix(content: bytes) -> str:
    for signature, suffix in FILE_SIGNATURES:
        if content.startswith(signature):
            return suffix
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    return ".bin"


def table_rows(result: Any) -> list[dict[Any, Any]] | None:
    # A DataFrame is recognised by its to_dict method, so pandas stays optional.
    if not isinstance(result, (list, tuple, dict)) and callable(getattr(result, "to_dict", None)):
        try:
            result = result.to_dict(orient="records")
        except (TypeError, ValueError):
            return None
    if not isinstance(result, (list, tuple)) or not result or not all(isinstance(row, dict) for row in result):
        return None
    keys = list(result[0])
    if not keys or any(set(row) != set(keys) for row in result):
        return None
    return list(result)


def table_block(rows: list[dict[Any, Any]]) -> str:
    keys = list(rows[0])
    # A column of numbers is right-aligned, its heading included, so the digits line up.
    numeric = {key for key in keys if all(is_number(row[key]) or row[key] is None for row in rows)}
    number_class = ' class="number"'
    head = "".join(f'<th scope="col"{number_class if key in numeric else ""}>{escape(str(key))}</th>' for key in keys)
    body = "".join("<tr>" + "".join(table_cell(row[key]) for key in keys) + "</tr>" for row in rows[:MAX_TABLE_ROWS])
    note = ""
    if len(rows) > MAX_TABLE_ROWS:
        left_out = len(rows) - MAX_TABLE_ROWS
        note = (
            f'<p class="table-note">Showing the first {MAX_TABLE_ROWS} of {len(rows)} rows; '
            f"{left_out} more are in the JSON.</p>"
        )
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>{note}'


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def table_cell(value: Any) -> str:
    if is_number(value):
        return f'<td class="number">{escape(str(value))}</td>'
    if value is None:
        return "<td></td>"
    plain = to_jsonable(value)
    text = plain if isinstance(plain, str) else json.dumps(plain, ensure_ascii=False)
    return f"<td>{escape(text)}</td>"


def text_block(value: Any) -> str:
    text = to_text(value)
    if text is None:
        return "<p>Done.</p>"
    # The button starts hidden, so a page without scripts never shows a control that does nothing.
    return (
        f'<div class="output"><pre>{escape(text)}</pre>'
        '<button type="button" class="copy" hidden>Copy</button>'
        '<span class="copy-status sr-only" role="status"></span></div>'
    )


def focus_target(spec: FunctionSpec, errors: dict[str, str]) -> str | None:
    # The first control with an error gets focus after a rejected submit, otherwise the first control.
    controls = []
    for param in spec.params:
        if param.kind == "model":
            for field in param.fields:
                name = form_field(field, param).name
                controls.append((name, name in errors or param.name in errors))
        else:
            controls.append((param.name, param.name in errors))
    flagged = [name for name, has_error in controls if has_error]
    return (flagged or [name for name, _ in controls] or [None])[0]


def render_input(param: Param, fields: Fields, errors: dict[str, str], submitted: bool, focus: str | None) -> str:
    if param.kind != "model":
        return render_field(param, fields, errors.get(param.name), submitted, autofocus=param.name == focus)
    # A model's fields are grouped under its name, each named like "size.width" in the form.
    marker = ' <span class="required">*</span>' if param.required else ""
    help_html = f'<p class="help">{escape(param.help)}</p>' if param.help else ""
    inner = "".join(
        render_field(
            form_field(field, param),
            fields,
            errors.get(form_field(field, param).name),
            submitted,
            title_case(field.name),
            autofocus=form_field(field, param).name == focus,
        )
        for field in param.fields
    )
    error = errors.get(param.name)
    error_html = f'<p class="field-error" role="alert">{escape(error)}</p>' if error else ""
    legend = f"<legend>{escape(title_case(param.name))}{marker}</legend>"
    return f'<fieldset class="field model">{legend}{help_html}{inner}{error_html}</fieldset>'


def form_field(field: Param, model: Param) -> Param:
    # A field of an optional model is only needed once the model is filled in, so the form doesn't demand it.
    default = None if field.required and not model.required else field.default
    return replace(field, name=f"{model.name}.{field.name}", default=default)


def render_field(
    param: Param,
    fields: Fields,
    error: str | None,
    submitted: bool = False,
    label: str = "",
    autofocus: bool = False,
) -> str:
    label = escape(label or title_case(param.name))
    marker = ' <span class="required">*</span>' if param.required and param.kind != "bool" else ""
    name = escape(param.name)
    help_html = f'<p class="help" id="{name}-help">{escape(param.help)}</p>' if param.help else ""
    error_html = f'<p class="field-error" id="{name}-error">{escape(error)}</p>' if error else ""
    description_ids = [ident for ident, exists in ((f"{name}-help", param.help), (f"{name}-error", error)) if exists]
    accessibility = f' aria-describedby="{" ".join(description_ids)}"' if description_ids else ""
    if error:
        accessibility += ' aria-invalid="true"'
    if autofocus:
        accessibility += " autofocus"

    if param.kind == "bool":
        checked = param.name in fields if submitted else param.default is True
        control = f'<input type="checkbox" id="{name}" name="{name}"{accessibility}{" checked" if checked else ""}>'
        return f'<div class="field checkbox"><label for="{name}">{control} {label}</label>{help_html}{error_html}</div>'

    if param.kind == "list" and param.item_kind == "choice":
        control = render_choice_list(param, fields, submitted, accessibility)
        return (
            f'<div class="field"><span class="field-label">{label}{marker}</span>{help_html}{control}{error_html}</div>'
        )
    control = render_control(param, current_text(param, fields), accessibility)
    return f'<div class="field"><label for="{name}">{label}{marker}</label>{help_html}{control}{error_html}</div>'


def render_choice_list(param: Param, fields: Fields, submitted: bool, accessibility: str = "") -> str:
    # One checkbox per choice; after a failed submit the ticked boxes stay ticked.
    if submitted:
        selected = set(fields.get(param.name, []))
    elif isinstance(param.default, (list, tuple, set, frozenset)):
        selected = {choice_label(item) for item in param.default}
    else:
        selected = set()
    name = escape(param.name)
    boxes = []
    for label in param.choice_labels:
        box_id = escape(f"{param.name}-{label}")
        checked = " checked" if label in selected else ""
        boxes.append(
            f'<label class="choice" for="{box_id}"><input type="checkbox" id="{box_id}" name="{name}" '
            f'value="{escape(label)}"{accessibility}{checked}> {escape(label)}</label>'
        )
    return "".join(boxes)


def render_control(param: Param, text: str, accessibility: str = "") -> str:
    name = escape(param.name)
    attrs = f'id="{name}" name="{name}"{accessibility}'
    required = " required" if param.required else ""

    if is_file_input(param):
        multiple = " multiple" if param.kind == "list" else ""
        return f'<input type="file" {attrs}{multiple}{required}>'
    if param.kind == "choice":
        blank = "" if param.required or param.default is not None else '<option value="">(none)</option>'
        options = "".join(
            f"<option{' selected' if label == text else ''}>{escape(label)}</option>" for label in param.choice_labels
        )
        return f"<select {attrs}>{blank}{options}</select>"
    if param.kind == "list":
        return f'<textarea {attrs} placeholder="One item per line"{required}>{escape(text)}</textarea>'
    if param.kind == "dict":
        return f'<textarea {attrs} placeholder="One key=value per line"{required}>{escape(text)}</textarea>'
    if param.kind in ("int", "float"):
        step = "1" if param.kind == "int" else "any"
        return f'<input type="number" step="{step}" {attrs} value="{escape(text)}"{required}>'
    if param.kind == "date":
        return f'<input type="date" {attrs} value="{escape(text)}"{required}>'
    if param.kind == "datetime":
        return f'<input type="datetime-local" step="any" {attrs} value="{escape(text)}"{required}>'
    return f'<input type="text" {attrs} value="{escape(text)}"{required}>'


def current_text(param: Param, fields: Fields) -> str:
    if param.name in fields:
        return first(fields, param.name)
    if param.required or param.default is None:
        return ""
    if param.kind == "list":
        return "\n".join(
            item.isoformat() if hasattr(item, "isoformat") else choice_label(item) for item in param.default
        )
    if param.kind == "dict":
        return "\n".join(f"{key}={item}" for key, item in param.default.items())
    if param.kind in ("date", "datetime") and isinstance(param.default, param.base_type):
        if param.kind == "datetime":
            if param.default.utcoffset() is not None or param.default.microsecond % 1000:
                return ""
            timespec = "milliseconds" if param.default.microsecond else "seconds"
            return param.default.isoformat(timespec=timespec)
        return param.default.isoformat()
    return choice_label(param.default)


def running_page(job: Job, back_link: bool, root: str = "") -> Response:
    spec = job.spec
    elapsed = f"{time.monotonic() - job.started:.0f} seconds so far."
    if job.progress is None:
        bar, status = "<progress></progress>", "Working on it."
    else:
        done, total, message = job.progress
        bar = f'<progress value="{done:g}" max="{total:g}"></progress>' if total else "<progress></progress>"
        status = progress_text(done, total, message)
    back = back_header(root) if back_link else ""
    body = (
        f"{back}<h1>{escape(title_case(spec.name))}</h1>"
        f'<section class="card result running" aria-live="polite"><h2>Running</h2>{bar}'
        f'<p>{escape(status)}</p><p class="help">{elapsed} This page updates every second.</p></section>'
    )
    # A refresh tag, not a script: the page's content security policy allows no JavaScript.
    return page(title_case(spec.name), body, head=f'<meta http-equiv="refresh" content="{REFRESH_SECONDS}">')


def error_box(message: str) -> str:
    return f'<section class="card result error"><h2>Error</h2><pre>{escape(message)}</pre></section>'


def page(title: str, body: str, status: int = 200, head: str = "") -> Response:
    html = PAGE.safe_substitute(title=escape(title), body=body, head=head)
    return Response(status, html.encode("utf-8"))


def message_page(status: int, title: str, message: str) -> Response:
    return page(title, f"<h1>{escape(title)}</h1><p>{escape(message)}</p>", status=status)


def back_header(root: str) -> str:
    return f'<header><a href="{escape(root)}/">&larr; All functions</a></header>'


def login_page(error: str = "", status: int = 200, root: str = "") -> Response:
    error_html = f'<p class="field-error" id="token-error">{escape(error)}</p>' if error else ""
    accessibility = ' aria-describedby="token-error" aria-invalid="true"' if error else ""
    body = (
        "<h1>Log in</h1><p>This server asks for a token before it runs anything.</p>"
        f'<form class="card" method="post" action="{escape(root)}/login">'
        '<div class="field"><label for="token">Token</label>'
        f'<input type="password" id="token" name="token"{accessibility}'
        ' autocomplete="current-password" required autofocus>'
        f'{error_html}</div><button type="submit">Log in</button></form>'
    )
    return page("Log in", body, status=status)


def session_value(token: str) -> str:
    # The cookie holds a value derived from the token, so the token itself never sits in the browser.
    return hmac.new(token.encode(), b"anyface web session", hashlib.sha256).hexdigest()


def redirect(location: str, headers: tuple[tuple[str, str], ...] = ()) -> Response:
    return Response(303, b"", headers=(("Location", location), *headers))


def clean_path(path: str) -> str:
    return unquote(path.split("?")[0])


def not_found(root: str = "") -> Response:
    return page("Not found", f'<h1>Not found</h1><p><a href="{escape(root)}/">Back to the start</a></p>', status=404)


def proxy_note(root: str) -> str:
    return f"\nanyface: links start with {root}, for a reverse proxy that serves this under that path" if root else ""


def clean_root_path(text: str | None) -> str:
    # "/tools", "tools" and "/tools/" all mean the same sub-path; "/" or nothing means none.
    parts = [part for part in (text or "").split("/") if part]
    for part in parts:
        if not ROOT_PATH_PART.fullmatch(part) or part in (".", ".."):
            raise ValueError(f"--root-path can only hold letters, digits and - . _ ~ between slashes, not {text!r}.")
    return "".join(f"/{part}" for part in parts)


def title_case(name: str) -> str:
    return name.replace("_", " ").strip().capitalize()


def first(fields: Fields, name: str) -> str:
    values = fields.get(name) or [""]
    return values[0]


def parse_form(content_type: str, body: bytes) -> tuple[Fields, Files]:
    if content_type.startswith("application/x-www-form-urlencoded"):
        return parse_qs(body.decode("utf-8", errors="replace"), keep_blank_values=True), {}
    if not content_type.startswith("multipart/form-data"):
        return {}, {}

    header = f"Content-Type: {content_type}\r\n\r\n".encode()
    message = BytesParser(policy=email.policy.HTTP).parsebytes(header + body)
    fields: Fields = {}
    files: Files = {}
    if not message.is_multipart():
        return fields, files

    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        content = part.get_payload(decode=True) or b""
        if filename is None:
            fields.setdefault(name, []).append(content.decode("utf-8", errors="replace"))
        elif filename:
            files.setdefault(name, []).append((filename, content))
    return fields, files


def make_handler(app: WebApp) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send(app.guard("GET", self.path, self.headers) or app.handle_get(self.path))

        def do_HEAD(self) -> None:
            # Link checkers and uptime monitors use HEAD: same headers as GET, no body.
            self.send(app.guard("GET", self.path, self.headers) or app.handle_get(self.path), with_body=False)

        def do_POST(self) -> None:
            rejected = app.guard("POST", self.path, self.headers)
            if rejected:
                self.send(rejected)
                return

            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self.send(message_page(400, "Bad request", "The request had an invalid Content-Length."))
                return
            if length > MAX_BODY_BYTES:
                limit = MAX_BODY_BYTES // (1024 * 1024)
                self.send(message_page(413, "Too large", f"Uploads are limited to {limit} MB per request."))
                self.close_connection = True
                return

            body = self.rfile.read(length)
            self.send(app.handle_post(self.path, self.headers.get("Content-Type", ""), body))

        def send(self, response: Response, with_body: bool = True) -> None:
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(response.body)))
            for key, value in SECURITY_HEADERS + response.headers:
                self.send_header(key, value)
            self.end_headers()
            if with_body:
                self.wfile.write(response.body)

    return Handler


def serve_web(
    specs: list[FunctionSpec],
    title: str,
    host: str,
    port: int,
    token: str | None = None,
    command: Sequence[str] | None = None,
    open_browser: bool = False,
    root_path: str = "",
) -> None:
    app = WebApp(specs, title, bind_host=host, token=token, command=command, root_path=root_path)
    try:
        server = FormServer((host, port), make_handler(app))
    except OSError as error:
        app.close()
        raise SystemExit(port_message(port, error)) from None

    warn_if_public(host, "web form", protected=token is not None)
    print(f"anyface: web form running at http://{display_host(host)}:{port}  (Ctrl+C to stop){proxy_note(app.root)}")
    if open_browser:
        from anyface.browser import open_browser as open_page

        # The socket is already listening, so the page can open before serve_forever starts.
        open_page(local_url(host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()


def check_port_free(host: str, port: int) -> None:
    # uvicorn prints a raw bind error, and only after the "running at" line, so the API modes check first.
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            if sys.platform != "win32":
                # Like uvicorn, so a port left in TIME_WAIT by a restart still counts as free.
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind((host, port))
    except OSError as error:
        raise SystemExit(port_message(port, error)) from None


def port_message(port: int, error: OSError) -> str:
    return f"anyface: can't use port {port} ({error.strerror}). Pick another one with --port."


def start_web(
    specs: list[FunctionSpec],
    title: str,
    host: str,
    port: int,
    token: str | None = None,
    command: Sequence[str] | None = None,
) -> RunningServer:
    app = WebApp(specs, title, bind_host=host, token=token, command=command)
    try:
        server = FormServer((host, port), make_handler(app))
    except OSError as error:
        app.close()
        raise port_error(port, error) from None

    warn_if_public(host, "web form", protected=token is not None)
    url = local_url(host, server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
    thread.start()
    print(f"anyface: web form running at {url}")

    def stop() -> None:
        server.shutdown()
        server.server_close()
        thread.join()
        app.close()

    return RunningServer(url, stop)


def local_url(host: str, port: int) -> str:
    return f"http://{display_host(dial_host(host))}:{port}"


def dial_host(host: str) -> str:
    # A wildcard bind can't be dialled on every system, so links and commands point at this machine instead.
    return "127.0.0.1" if host in ("", "0.0.0.0", "::") else host  # noqa: S104


def display_host(host: str) -> str:
    return f"[{host}]" if ":" in host else host
