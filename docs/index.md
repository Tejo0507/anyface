# anyface

**Write a Python function once. Get a CLI, a web form, a REST API and an MCP tool.**

![anyface turning one function into a CLI, a web form, a REST API and an MCP tool](demo.gif)

anyface reads a function's type hints, defaults and help text, and builds four interfaces from them: a command line, a web form for people, a REST API with OpenAPI docs, and an MCP server that AI assistants can call. There is no UI code, routing or schema to write, and the interfaces can't drift apart, because they all come from the same function.

## Install

anyface needs Python 3.10 or newer.

```bash
pip install anyface-py             # command line and web form, no dependencies
pip install "anyface-py[api]"      # adds the REST API (FastAPI and Uvicorn)
pip install "anyface-py[mcp]"      # adds the MCP server
pip install "anyface-py[all]"      # everything
```

!!! note
    The package is called **`anyface-py`** on PyPI, because PyPI treats `anyface` as too close to an unrelated package. Everything else is `anyface`: you write `from anyface import anyface`, and the command is `anyface`.

## Your first tool

```python
# app.py
from pathlib import Path
from typing import Annotated

from anyface import anyface


@anyface
def resize(
    image: Annotated[Path, "The picture to resize."],
    width: Annotated[int, "New width in pixels."] = 800,
    grayscale: bool = False,
) -> Path:
    ...


if __name__ == "__main__":
    anyface.run()
```

```bash
python app.py photo.jpg --width 400 --grayscale   # command line
python app.py --web                               # web form in the browser
python app.py --api                               # REST API, docs at /docs
python app.py --web --api                         # both on one port, API under /api
python app.py --web --reload                      # restart the server when the script changes
python app.py --mcp                               # MCP server for AI assistants
```

`@anyface` registers the function and returns it unchanged, so it stays an ordinary function you can import, test and call.

## Serving a script you don't want to edit

The `anyface` command serves functions from an existing file or module:

```bash
anyface tools.py --web                     # every public function in tools.py
anyface tools.py:resize photo.jpg          # one function, on the command line
anyface tools.py:resize,crop --api         # several functions
anyface mypackage.images:resize --mcp      # a function from an installed module
```

Functions with parameter types anyface doesn't support yet are skipped with a short note.

## Where to go next

- [Command line](cli.md), [web form](web-form.md), [REST API](rest-api.md) and [MCP](mcp.md): what each interface does.
- [Supported types](types.md): which type hints become which inputs.
- [Security](security.md): the defaults, and how to require a token.
- [Docker and Caddy](deploy.md) or [Hugging Face Spaces](huggingface-spaces.md): putting a tool online.
