# Security

anyface is built for running your own functions on your own machine, and the defaults reflect that.

| Protection | What it prevents |
| --- | --- |
| Listens on `127.0.0.1` only | Other machines on the network reaching your functions |
| Rejects requests not addressed to localhost | DNS rebinding, where a malicious site points its domain at your machine |
| Same-origin check on form submissions | Cross-site request forgery from other websites |
| Optional token with `--token-env` | Strangers running your functions on a shared network |
| JSON-only REST API | HTML forms on other sites calling the API |
| Private upload folder, deleted on shutdown | Uploads escaping their folder, and leftover files |
| 200 MB request limit | A single request exhausting memory |
| Download-only files, strict CSP, `nosniff`, no framing | Returned HTML or SVG files running scripts, and clickjacking |

## Requiring a token

On a local address no login is needed. Before you listen on another address, put a token in an environment variable and pass `--token-env`:

```bash
export ANYFACE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe())')"
python app.py --web --host 0.0.0.0 --token-env
python app.py --api --host 0.0.0.0 --token-env ANYFACE_TOKEN
```

- The web form shows a login page and keeps you logged in with an `HttpOnly`, `SameSite=Strict` cookie that never contains the token itself.
- The REST API wants `Authorization: Bearer <token>` on every call. The **Authorize** button in `/docs` fills it in for you.
- The token is read only from the environment, never from the command line, where it would show up in shell history and process lists. Tokens shorter than 16 characters are refused, and comparisons run in constant time.

!!! warning
    Without `--token-env`, anyone who can reach a server on `--host 0.0.0.0` can run your functions, and anyface prints a warning when you do this. anyface serves plain HTTP, so on an untrusted network put a TLS proxy such as Caddy in front, or the token can be read in transit. `Path` parameters are real file paths, so through the REST API and MCP, the caller chooses which file your function reads.

[Docker and Caddy](deploy.md) walks through a full setup with a token and HTTPS.

## Behind a reverse proxy on a sub-path

When a proxy serves anyface under a sub-path such as `https://example.com/tools/`, pass the same path with `--root-path`, so every link, redirect and form action starts with it, and the API docs fetch their schema from the right place:

```bash
python app.py --web --api --root-path /tools
```

The proxy should strip the prefix before passing a request on, as Caddy's `handle_path /tools/*` and nginx's `proxy_pass http://127.0.0.1:8000/;` do. The web form also accepts requests that still carry it. In Git Bash on Windows, write `--root-path tools`, since Git Bash turns an argument like `/tools` into a Windows path.

## Reporting a vulnerability

The full policy, and how to report a vulnerability privately, are in [SECURITY.md](https://github.com/Tejo0507/anyface/blob/main/SECURITY.md).
