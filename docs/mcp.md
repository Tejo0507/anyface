# MCP

```bash
pip install "anyface-py[mcp]"
python app.py --mcp
```

`--mcp` runs an MCP server over stdio. Each function becomes a tool, with a JSON schema built from its type hints and help text, so an assistant knows what every parameter means. It works with MCP SDK 1.x and 2.x.

- A `Progress` parameter sends progress notifications.
- A generator sends each item as a progress notification, and the full list as the result.
- A return type hint becomes the tool's output schema, and the result is sent as structured content (`{"result": ...}`) next to its text. A result that doesn't match the hint is a tool error.
- Returned image `bytes` are sent as images the assistant can look at.
- A returned `Path` is sent as text. If it names a PNG, JPEG, GIF or WebP file, the image follows the path. This also holds for each `Path` in a returned list. Images travel inside the answer, so the files in one answer may take 5 MiB together. Of a file that doesn't fit, only the path is sent.
- An exception or a wrong argument becomes a tool error with its message, so the assistant can correct itself.
- Text that a function prints goes to stderr and can't disturb the connection.

## Telling the assistant what a tool does

Hints about a tool's effect help a client decide when to ask you first. anyface only passes on what you state:

```python
@anyface(read_only=True)
def find_order(number: int) -> dict: ...

@anyface(destructive=True, idempotent=True)
def cancel_order(number: int) -> str: ...
```

They are hints and not a protection: a client may ignore them. To keep a function away from assistants, leave MCP out of its interfaces, as in `@anyface(interfaces=["cli", "web"])`.

`--timeout` and `--max-runs` limit how long a call may take and how many may run at once.

## Connecting a client

The client starts the server itself, so you register a command rather than running one. Use absolute paths, and make sure the `anyface` command is on the `PATH` that the client starts with. If it isn't, give the full path to it in `command`.

**Claude Desktop**, in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "image-tools": {
      "command": "anyface",
      "args": ["/path/to/tools.py", "--mcp"]
    }
  }
}
```

**Claude Code** ([docs](https://code.claude.com/docs/en/mcp)) registers the server from the command line:

```bash
claude mcp add image-tools -- anyface /path/to/tools.py --mcp
```

**Cursor** ([docs](https://docs.cursor.com/context/model-context-protocol)) reads the same `mcpServers` block as Claude Desktop. Put it in `.cursor/mcp.json` in your project, or in `~/.cursor/mcp.json` to use it everywhere.

**VS Code** ([docs](https://code.visualstudio.com/docs/copilot/customization/mcp-servers)) uses a `servers` key instead, in `.vscode/mcp.json`:

```json
{
  "servers": {
    "image-tools": {
      "type": "stdio",
      "command": "anyface",
      "args": ["/path/to/tools.py", "--mcp"]
    }
  }
}
```

!!! note
    `--mcp` runs on its own. `--token-env`, `--open`, `--reload` and `--root-path` don't apply to it, because a stdio server is private to the client that started it.

## Sharing one server over HTTP

Add `--http` to serve MCP over Streamable HTTP, so several clients can use one running server:

```bash
anyface /path/to/tools.py --mcp --http --port 8000 --token-env
```

Point the client at `http://127.0.0.1:8000/mcp`, and send the token from `ANYFACE_TOKEN` in the header `Authorization: Bearer <token>`. Leave `--token-env` out to run on your own machine without a token. The server listens on `127.0.0.1` unless you pass `--host`, and answers only requests addressed to localhost, as described in [Security](security.md).

On a public address, name yours with `--allow-host tools.example.com`. Clients there can't name files on the server for `Path` parameters unless you pass `--allow-server-paths`, and a function's error is printed in the server's terminal instead of being sent.
