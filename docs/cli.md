# Command line

Run the script with no server flag and you get a command line built on `argparse`.

```bash
python app.py photo.jpg --width 400 --grayscale
python app.py --help
```

- Required parameters are positional, and the rest are `--options`.
- Booleans become `--flag` and `--no-flag`.
- A `Literal` or `Enum` parameter accepts one of its choices, and `--help` lists them.
- Lists take several values: `--tags a b c`.
- A `dict[str, X]` parameter takes `key=value` pairs: `--labels env=prod team=data`.
- A dataclass or Pydantic model parameter gets one option per field, such as `--size-width 800`.

The result is printed to stdout: text as it is, everything else as JSON. Returned `bytes` are written as they are when the output is redirected (`python app.py > out.png`). Progress updates and errors go to stderr, so stdout holds only the result.

## Several functions in one file

Each function becomes a subcommand, named with dashes:

```bash
python text_tools.py word-count "the quick brown fox"
python text_tools.py slugify "Hello World" --separator _
```

## Streaming output

A generator function (`def ... yield`, or `async def ... yield`) prints each item on its own line as soon as it is produced. If it raises halfway through, the lines already printed stay, the error goes to stderr, and the exit status is 1.

```python
@anyface
def process(folder: Path):
    for file in sorted(folder.iterdir()):
        yield f"done: {file.name}"
```

## Shell completion

`--completion bash`, `zsh` or `powershell` prints a completion script for function names, `--options`, the choices of a `Literal` or `Enum`, and the server options after `--web`, `--api` or `--mcp`. It needs no extra package.

```bash
source <(./text_tools.py --completion bash)                                 # in ~/.bashrc
source <(./text_tools.py --completion zsh)                                  # in ~/.zshrc, after compinit
./text_tools.py --completion powershell | Out-String | Invoke-Expression    # in $PROFILE
```

The script completes the program by its own name. Use it when you run the tool as `./text_tools.py`, with `chmod +x` and a `#!/usr/bin/env python3` line, or as a command installed with your package, not as `python text_tools.py`. Choices with spaces or quotes are left out.

## Server options

Every server flag (`--web`, `--api`, `--mcp`) takes these options:

| Option | What it does |
| --- | --- |
| `--host HOST`, `--port PORT` | Where to listen. The default is `127.0.0.1:8000`. |
| `--token-env [NAME]` | Require the token stored in environment variable `NAME` (default `ANYFACE_TOKEN`). See [Security](security.md). |
| `--open` | Open the web form, or the API docs for `--api` alone, in your browser. |
| `--reload` | Restart the server whenever the script, or a `.py` file next to it, is saved. |
| `--cors-origin ORIGIN` | Let a browser app on `ORIGIN` call the REST API. Repeat it for several origins. |
| `--root-path PREFIX` | Start every link with `PREFIX`, for a reverse proxy that serves anyface under a sub-path. |
