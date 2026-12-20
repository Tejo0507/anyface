# MCP

```bash
pip install "anyface-py[mcp]"
python app.py --mcp
```

`--mcp` runs an MCP server over stdio. Each function becomes a tool, with a JSON schema built from its type hints and help text, so an assistant knows what every parameter means. It works with MCP SDK 1.x and 2.x.

- A `Progress` parameter sends progress notifications.
- A generator sends each item as a progress notification, and the full list as the result.
- An exception becomes a tool error with its message.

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
