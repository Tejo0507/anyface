from __future__ import annotations

import re
import secrets
import shutil
import tempfile
import threading
from email.message import Message
from pathlib import Path
from typing import IO, Any
from urllib.parse import parse_qs

Fields = dict[str, list[str]]
Files = dict[str, list[Path]]

MAX_FIELDS = 1000
MAX_HEADER_BYTES = 16 * 1024
MAX_NAME_LENGTH = 150
MAX_NAME_BYTES = 255
UNSAFE_CHARACTERS = re.compile(r'[\x00-\x1f\x7f<>:"|?*]')
RESERVED_NAMES = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", re.IGNORECASE)


class FormError(ValueError):
    pass


def safe_filename(name: str) -> str:
    name = UNSAFE_CHARACTERS.sub("_", name.replace("\\", "/").rpartition("/")[2]).strip().rstrip(".")
    if len(name) > MAX_NAME_LENGTH:
        stem, dot, suffix = name.rpartition(".")
        keep = MAX_NAME_LENGTH - len(suffix) - 1
        name = f"{stem[:keep]}.{suffix}" if dot and len(suffix) <= 20 else name[:MAX_NAME_LENGTH]
    if len(name.encode()) > MAX_NAME_BYTES:
        stem, dot, suffix = name.rpartition(".")
        ending = f".{suffix}" if dot and len(suffix) <= 20 else ""
        room = MAX_NAME_BYTES - len(ending.encode())
        name = (stem if ending else name).encode()[:room].decode(errors="ignore") + ending
    if RESERVED_NAMES.match(name):
        name = f"_{name}"
    return name or "upload"


class Folder:
    def __init__(self, parent: Path | None = None, holders: int = 1) -> None:
        self.parent = parent
        self.holders = holders
        self.path: Path | None = None
        self.lock = threading.Lock()

    def new_file(self, filename: str) -> Path:
        if self.path is None:
            self.path = Path(tempfile.mkdtemp(prefix="anyface-", dir=self.parent))
        inner = self.path / secrets.token_hex(4)
        inner.mkdir()
        return inner / safe_filename(filename)

    def save(self, filename: str, content: bytes) -> Path:
        target = self.new_file(filename)
        target.write_bytes(content)
        return target

    def release(self) -> None:
        with self.lock:
            self.holders -= 1
            if self.holders > 0 or self.path is None:
                return
            path, self.path = self.path, None
        shutil.rmtree(path, ignore_errors=True)


class FormReader:
    def __init__(self, content_type: str, folder: Folder) -> None:
        header = Message()
        header["Content-Type"] = content_type
        self.kind = header.get_content_type()
        self.fields: Fields = {}
        self.files: Files = {}
        self.body = bytearray()
        self.parts: MultipartParser | None = None
        if self.kind == "multipart/form-data":
            boundary = header.get_param("boundary")
            if not isinstance(boundary, str) or not 1 <= len(boundary) <= 200:
                raise FormError("The form data has no valid boundary.")
            self.parts = MultipartParser(boundary.encode("latin-1", "replace"), folder, self.fields, self.files)

    def feed(self, data: bytes) -> None:
        if self.parts is not None:
            self.parts.feed(data)
        else:
            self.body += data

    def finish(self) -> tuple[Fields, Files]:
        if self.parts is not None:
            self.parts.finish()
        elif self.kind == "application/x-www-form-urlencoded":
            try:
                text = self.body.decode("utf-8", errors="replace")
                self.fields.update(parse_qs(text, keep_blank_values=True, max_num_fields=MAX_FIELDS))
            except ValueError:
                raise FormError(f"The form has more than {MAX_FIELDS} fields.") from None
        return self.fields, self.files

    def abandon(self) -> None:
        if self.parts is not None:
            self.parts.close_file()


class MultipartParser:
    def __init__(self, boundary: bytes, folder: Folder, fields: Fields, files: Files) -> None:
        self.delimiter = b"\r\n--" + boundary
        self.folder = folder
        self.fields = fields
        self.files = files
        self.buffer = bytearray(b"\r\n")
        self.state = "preamble"
        self.count = 0
        self.name = ""
        self.text: bytearray | None = None
        self.file: IO[Any] | None = None

    def feed(self, data: bytes) -> None:
        self.buffer += data
        while self.step():
            pass

    def step(self) -> bool:
        if self.state == "done":
            self.buffer.clear()
            return False
        if self.state == "headers":
            return self.read_headers()
        if self.state == "delimiter":
            return self.read_delimiter_end()

        found = self.buffer.find(self.delimiter)
        if found >= 0:
            self.write(bytes(self.buffer[:found]))
            self.end_part()
            del self.buffer[: found + len(self.delimiter)]
            self.state = "delimiter"
            return True
        ready = len(self.buffer) - len(self.delimiter) + 1
        if ready > 0:
            self.write(bytes(self.buffer[:ready]))
            del self.buffer[:ready]
        return False

    def read_delimiter_end(self) -> bool:
        if len(self.buffer) < 2:
            return False
        if self.buffer[:2] == b"--":
            self.state = "done"
            return True
        end = self.buffer.find(b"\r\n")
        if end < 0:
            if len(self.buffer) > MAX_HEADER_BYTES:
                raise FormError("The form data is malformed.")
            return False
        del self.buffer[:end]
        self.state = "headers"
        return True

    def read_headers(self) -> bool:
        end = self.buffer.find(b"\r\n\r\n")
        if end < 0:
            if len(self.buffer) > MAX_HEADER_BYTES:
                raise FormError("A form field's headers are too long.")
            return False
        self.count += 1
        if self.count > MAX_FIELDS:
            raise FormError(f"The form has more than {MAX_FIELDS} fields.")
        self.start_part(bytes(self.buffer[:end]).decode("utf-8", errors="replace"))
        del self.buffer[: end + 4]
        self.state = "body"
        return True

    def start_part(self, headers: str) -> None:
        self.name, self.text, self.file = "", None, None
        for line in headers.split("\r\n"):
            label, _, value = line.partition(":")
            if label.strip().lower() != "content-disposition":
                continue
            message = Message()
            message["Content-Disposition"] = value.strip()
            name = message.get_param("name", header="content-disposition")
            self.name = unescape_name(name) if isinstance(name, str) else ""
            filename = message.get_filename()
            if not self.name:
                return
            if filename is None:
                self.text = bytearray()
            elif filename:
                target = self.folder.new_file(unescape_name(filename))
                self.file = target.open("wb")
                self.files.setdefault(self.name, []).append(target)
            return

    def write(self, data: bytes) -> None:
        if self.file is not None:
            self.file.write(data)
        elif self.text is not None:
            self.text += data

    def end_part(self) -> None:
        if self.text is not None:
            self.fields.setdefault(self.name, []).append(self.text.decode("utf-8", errors="replace"))
            self.text = None
        self.close_file()

    def close_file(self) -> None:
        if self.file is not None:
            self.file.close()
            self.file = None

    def finish(self) -> None:
        self.close_file()
        if self.state != "done":
            raise FormError("The form data ended too early.")


def unescape_name(name: str) -> str:
    return name.replace("%22", '"').replace("%0D", "\r").replace("%0A", "\n")
