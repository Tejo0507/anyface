# Web form

```bash
python app.py --web
python app.py --web --open      # and open it in your browser
```

The form uses only the standard library, so it works with a plain `pip install anyface-py`. It follows the light or dark theme of the system.

## Inputs

Every parameter becomes a field, labelled with its name and help text:

- `Path` becomes a file upload, and `list[Path]` a multi-file upload.
- `Literal` and `Enum` become a dropdown, and a list of them becomes one checkbox per choice.
- `date` and `datetime` become date pickers.
- Lists take one item per line, and `dict[str, X]` one `key=value` per line.
- A dataclass or Pydantic model groups its fields under the parameter's name.

A rejected submit keeps what was typed, shows the error under the field, and moves the focus to the first field with an error. Ctrl+Enter (Cmd+Enter on macOS) submits the form from any field.

## Results

- Text is shown with a Copy button.
- A list of dicts with the same keys, or a pandas DataFrame, is shown as a table with one column per key. The first 500 rows are shown, and the full JSON sits in a collapsed section under the table.
- A returned `Path` or `bytes` can be downloaded, and images show inline. Each file in a returned list gets its own link.
- A generator's items are shown once the function finishes. If it raised halfway through, the items produced before the error are shown above it.

Under each result, the form shows the same call as a command line, and as a `curl` request when the API is served too, so a run that worked in the browser can go straight into a script. With `--token-env`, the `curl` line reads the token from `$ANYFACE_TOKEN` and never shows it. Runs that uploaded a file skip both lines, because the file only exists on the server.

## Slow functions

A run that takes more than two seconds moves to a page that refreshes every second until the result is ready. To show real progress, give the function a parameter typed `Progress` and call it as the work goes on:

```python
from anyface import Progress, anyface

@anyface
def resize_all(folder: Path, width: int = 800, progress: Progress = Progress()) -> int:
    images = sorted(folder.glob("*.jpg"))
    for done, image in enumerate(images, start=1):
        ...
        progress(done, len(images), image.name)
    return len(images)
```

anyface fills the parameter in, and it never shows up as an input. The web form shows a progress bar, the command line prints each update to stderr, and MCP clients get progress notifications. A plain `Progress()` default reports nowhere, so the function still works when you call it yourself.

## Several functions

With more than one function, the form starts with a page that links to each of them.

## The form and the API together

`python app.py --web --api` serves both from one process on one port. The form stays at `/`, and the API moves under `/api`, with its docs at `/api/docs`. `--token-env` protects both.

## Health check

`GET /health` returns `{"status": "ok"}` with status 200, for Docker, Kubernetes and load balancer checks. It works with or without a token and never calls one of your functions.
