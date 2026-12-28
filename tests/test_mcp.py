import asyncio
import base64
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import pytest

from anyface import App, Limits

pytest.importorskip("mcp")

from anyface.mcp_server import create_mcp  # noqa: E402

SERVER = """
from anyface import anyface, Progress


@anyface(read_only=True)
def noisy(count: int) -> int:
    print("printed by the function", flush=True)
    return count + 1


@anyface(timeout=0.2)
def slow():
    import time

    time.sleep(1)


anyface.run()
"""


@dataclass
class Report:
    title: str
    scores: list[int]


def tools_of(*funcs, **options):
    app = App()
    for func in funcs:
        app(**options)(func)
    server = create_mcp(list(app.specs.values()), "Tool")
    return server, {tool.name: tool for tool in asyncio.run(server.list_tools())}


def field(value, *names):
    return next(getattr(value, name) for name in names if hasattr(value, name))


def call(server, name: str, arguments: dict):
    return asyncio.run(server.call_tool(name, arguments))


def test_tools_describe_and_return_structured_results():
    def report(title: str) -> Report:
        return Report(title, [1, 2])

    def untyped():
        return "text"

    server, tools = tools_of(report, untyped)
    schema = field(tools["report"], "output_schema", "outputSchema")
    assert schema["properties"]["result"]["properties"]["scores"] == {
        "type": "array",
        "items": {"type": "integer"},
        "title": "Scores",
    }
    assert field(tools["untyped"], "output_schema", "outputSchema") is None
    result = call(server, "report", {"title": "a"})
    if hasattr(result, "content"):
        assert field(result, "structured_content", "structuredContent") == {"result": {"title": "a", "scores": [1, 2]}}


def test_input_and_function_errors_reach_the_model():
    def divide(by: Annotated[int, Limits(le=100)]) -> float:
        return 1 / by

    server, _ = tools_of(divide)
    for arguments, message in [
        ({"by": 0}, "ZeroDivisionError: division by zero"),
        ({"by": "x"}, "by: 'x' is not a whole number"),
        ({"by": 101}, "by: must be at most 100"),
    ]:
        with pytest.raises(Exception, match=message):
            call(server, "divide", arguments)


def test_images_are_sent_as_images():
    def picture() -> bytes:
        return b"\x89PNG\r\n\x1a\npixels"

    server, _ = tools_of(picture)
    result = call(server, "picture", {})
    content = getattr(result, "content", None) or result
    assert content[0].type == "image" and field(content[0], "mime_type", "mimeType") == "image/png"


PNG, JPEG = b"\x89PNG\r\n\x1a\npixels", b"\xff\xd8\xffpixels"
GIF, WEBP = b"GIF89apixels", b"RIFF\x00\x00\x00\x00WEBPpixels"


def shown(result) -> list[tuple[str, object]]:
    blocks = getattr(result, "content", None) or result
    return [
        ("text", block.text)
        if block.type == "text"
        else (field(block, "mime_type", "mimeType"), base64.b64decode(block.data))
        for block in blocks
    ]


def test_image_files_are_sent_as_their_path_and_an_image(tmp_path: Path):
    kinds = {"image/png": PNG, "image/jpeg": JPEG, "image/gif": GIF, "image/webp": WEBP}
    files = [tmp_path / f"file{number}" for number in range(len(kinds))]
    for file, content in zip(files, kinds.values(), strict=True):
        file.write_bytes(content)
    notes, missing = tmp_path / "notes.txt", tmp_path / "missing.png"
    notes.write_text("notes", encoding="utf-8")

    def one(number: int) -> Path:
        return files[number]

    def several() -> list[Path]:
        return [files[0], notes, missing, tmp_path, files[1]]

    def mixed():
        return "first", files[2], PNG

    server, _ = tools_of(one, several, mixed)
    for number, (mime, content) in enumerate(kinds.items()):
        result = call(server, "one", {"number": number})
        assert shown(result) == [("text", str(files[number])), (mime, content)]
        if hasattr(result, "content"):
            assert field(result, "structured_content", "structuredContent") == {"result": str(files[number])}
    assert shown(call(server, "several", {})) == [
        ("text", str(files[0])),
        ("image/png", PNG),
        ("text", str(notes)),
        ("text", str(missing)),
        ("text", str(tmp_path)),
        ("text", str(files[1])),
        ("image/jpeg", JPEG),
    ]
    assert shown(call(server, "mixed", {})) == [
        ("text", "first"),
        ("text", str(files[2])),
        ("image/gif", GIF),
        ("image/png", PNG),
    ]


def test_image_files_over_the_limit_of_an_answer_are_sent_as_their_path(tmp_path: Path):
    limit = 5 * 1024 * 1024
    small, rest, large = (tmp_path / name for name in ("small.png", "rest.png", "large.png"))
    for file, size in ((small, 1024), (rest, limit - 1024), (large, limit + 1)):
        file.write_bytes(PNG.ljust(size, b"\0"))

    def pictures(names: list[str]) -> list[Path]:
        return [tmp_path / name for name in names]

    server, _ = tools_of(pictures)
    for files, sent in (([large], []), ([large, small, rest], [small, rest]), ([rest, small, small], [rest, small])):
        result = shown(call(server, "pictures", {"names": [file.name for file in files]}))
        assert [text for kind, text in result if kind == "text"] == (
            [str(file) for file in files] if sent else [json.dumps([str(file) for file in files])]
        )
        assert [content for kind, content in result if kind != "text"] == [file.read_bytes() for file in sent]


def test_hints_about_a_tool_are_passed_on_only_when_given():
    def look():
        pass

    _, tools = tools_of(look, read_only=True, idempotent=True)
    hints = tools["look"].annotations
    assert field(hints, "read_only_hint", "readOnlyHint") is True
    assert field(hints, "destructive_hint", "destructiveHint") is None
    _, tools = tools_of(look)
    assert tools["look"].annotations is None


@pytest.mark.parametrize("name", ["_private", "model_config", "model_dump", "schema", "copy"])
def test_any_parameter_name_reaches_the_function(name):
    space: dict = {}
    exec(f"def tool({name}: int = 1) -> int:\n    return {name}", space)
    server, tools = tools_of(space["tool"])
    assert name in field(tools["tool"], "input_schema", "inputSchema")["properties"]
    assert "5" in str(call(server, "tool", {name: 5}))


def test_a_real_client_talks_to_the_server_even_if_functions_print(tmp_path: Path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    script = tmp_path / "server.py"
    script.write_text(SERVER, encoding="utf-8")
    parameters = StdioServerParameters(command=sys.executable, args=[str(script), "--mcp"])

    async def talk():
        async with stdio_client(parameters) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            return [await session.call_tool("noisy", {"count": 1}), await session.call_tool("slow", {})]

    noisy, slow = asyncio.run(asyncio.wait_for(talk(), 60))
    assert field(noisy, "structured_content", "structuredContent") == {"result": 2}
    assert field(slow, "is_error", "isError") and "took longer than 0.2 seconds" in slow.content[0].text
