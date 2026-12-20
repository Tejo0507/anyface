# Using anyface from code

## Your own App

`anyface` is a ready-made `App`. Create your own when you want a separate set of functions or a custom title:

```python
from anyface import App

app = App(title="Image tools")

@app
def resize(image: Path, width: int = 800) -> Path: ...

app.run(["--web", "--port", "9000"])
```

`app.run()` reads `sys.argv` when you give it no arguments, so `python app.py --web` and `app.run(["--web"])` do the same thing. Without a server flag it runs the command line and returns the function's result.

Each function needs a unique name, and the parameter names `web`, `api`, `mcp`, `help` and `completion` are reserved.

## In a notebook

`app.run(["--web"])` blocks until you stop it. In Jupyter, use `serve()` instead: it starts the server in the background, prints the address and returns at once.

```python
server = app.serve(web=True, port=8000)
server.url          # 'http://127.0.0.1:8000'
# ... keep working in the notebook ...
server.stop()       # frees the port, so serve() can be called again
```

`serve(api=True)` serves the REST API instead, and `serve(web=True, api=True)` serves both on one port, with the API under `/api`. The handle also works as a context manager, which stops the server when the block ends.

The same safety applies as on the command line: the server listens on `127.0.0.1` unless you pass `host=`, a public bind prints a warning, and `token_env="ANYFACE_TOKEN"` (or `token_env=True` for that default name) requires the token from that environment variable. A port that is already taken raises a clear error.

## Reading a function's inputs

`build_spec(function)` returns the `FunctionSpec` that every interface is built from: the function's name, summary, description, and one `Param` per input with its kind, default, help text and choices. It raises `UnsupportedTypeError` for a parameter type anyface can't handle, which is a quick way to check a function before serving it.

```python
from anyface import build_spec

spec = build_spec(resize)
[(param.name, param.kind, param.required) for param in spec.params]
# [('image', 'path', True), ('width', 'int', False)]
```

`Param.convert(value)` turns text or JSON into the type the function expects, and raises `ConversionError` with a message naming the parameter when it can't.
