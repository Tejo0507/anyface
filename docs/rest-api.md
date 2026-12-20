# REST API

```bash
pip install "anyface-py[api]"
python app.py --api
```

Each function becomes `POST /<function>` with a JSON body, and interactive docs are at `/docs`. The JSON schema comes from the type hints and help text, so the docs show every parameter with its type, default and description.

```bash
curl -X POST http://127.0.0.1:8000/resize \
     -H "Content-Type: application/json" \
     -d '{"image": "photo.jpg", "width": 400}'
# {"result": "photo-400px.jpg"}
```

- Invalid input gets status 422 with a message naming the parameter.
- `bytes` results are sent as base64. `Path`, `date`, `datetime`, `Decimal`, `UUID` and `Enum` values travel as strings.
- A dataclass or Pydantic model parameter takes a nested object, such as `{"size": {"width": 800}}`.
- With `--web --api`, the API lives under `/api`, with its docs at `/api/docs`.

## Streaming

A generator function streams newline-delimited JSON (`application/x-ndjson`), one `{"result": ...}` object per item, sent as each item is produced. If the function raises halfway through, the stream ends with an `{"error": ...}` line.

## Calling it from a browser app

A browser app on another origin, such as a React app on `localhost:5173`, can call the API when you name its origin:

```bash
python app.py --api --cors-origin http://localhost:5173 --cors-origin https://myapp.example
```

Only the named origins get CORS headers, and `Authorization` and `Content-Type` are allowed, so `--token-env` keeps working from the browser. Without the option no CORS headers are sent. A wildcard `*` is accepted only when no token is set.

## Tokens

With `--token-env`, every call needs `Authorization: Bearer <token>`. The **Authorize** button in `/docs` fills it in for you. See [Security](security.md).

## Health check

`GET /health` returns `{"status": "ok"}`, with or without a token, and never calls one of your functions.
