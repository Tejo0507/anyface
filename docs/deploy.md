# Docker and Caddy

This guide puts an anyface tool on a small server of your own: the tool runs in a Docker container with token login, and [Caddy](https://caddyserver.com) sits in front of it for HTTPS. anyface serves plain HTTP, so the HTTPS part matters: without it, the token can be read in transit.

The files live in [`examples/deploy`](https://github.com/Tejo0507/anyface/tree/main/examples/deploy), and CI builds and checks them on every change, so they stay in step with anyface.

## The tool

Any anyface script works. The example counts words:

```python title="app.py"
--8<-- "examples/deploy/app.py"
```

## The container

```dockerfile title="Dockerfile"
--8<-- "examples/deploy/Dockerfile"
```

- `--host 0.0.0.0` makes the server reachable from outside the container. A public bind turns off the localhost-only host check, so the token is what keeps strangers out.
- `--web --api` serves the form at `/` and the API under `/api`, on one port.
- `--token-env` reads the token from the `ANYFACE_TOKEN` environment variable when the container starts. Pass it in with `--env`, never with `ENV` in the Dockerfile, or it ends up in the image for anyone who can pull it.

Build and try it on its own:

```bash
docker build --tag word-count examples/deploy
export ANYFACE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe())')"
docker run --rm --publish 8000:8000 --env ANYFACE_TOKEN word-count
```

Open `http://localhost:8000`, and log in with the token. `--env ANYFACE_TOKEN` with no value copies the variable from your shell, so the token never appears on the command line.

## HTTPS with Caddy

Caddy gets a certificate from Let's Encrypt and renews it by itself. It needs a domain whose DNS points at the server, and ports 80 and 443 open.

```caddyfile title="Caddyfile"
--8<-- "examples/deploy/Caddyfile"
```

Docker Compose starts both containers and joins them on one network, where Caddy reaches the app as `app:8000`. Only Caddy publishes ports, so the plain HTTP port is never exposed.

```yaml title="docker-compose.yml"
--8<-- "examples/deploy/docker-compose.yml"
```

```bash
cd examples/deploy
export ANYFACE_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe())')"
export DOMAIN=tools.example.com
docker compose up --build --detach
```

Open `https://tools.example.com` and log in with the token. The API takes the same token in a header:

```bash
curl -X POST https://tools.example.com/api/word_count \
     -H "Authorization: Bearer $ANYFACE_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"text": "one two three"}'
# {"result":{"words":3,"characters":13}}
```

Left unset, `DOMAIN` is `localhost`, and Caddy serves `https://localhost` with a certificate from its own local authority. Browsers warn about it, but it is a quick way to try the whole setup on your own machine.

Keep the token somewhere safe, such as a password manager or your server's secret store, since anyone who has it can run the tool.

## Health checks

`GET /health` answers `{"status": "ok"}` without a token, so Docker, a load balancer or an uptime monitor can check the app without logging in. The Dockerfile's `HEALTHCHECK` uses it, and `docker compose ps` shows the result.

## Under a sub-path

To serve the tool under a path such as `https://example.com/tools/` next to other sites, let Caddy strip the prefix and tell anyface about it:

```caddyfile
example.com {
	handle_path /tools/* {
		reverse_proxy app:8000
	}
}
```

Then add `"--root-path", "/tools"` to the `CMD` in the Dockerfile, so every link, redirect and form action starts with `/tools`.

## Tested on

The CI job builds these files with Docker Compose on Ubuntu and checks three things through Caddy over HTTPS: the health check, the redirect to the login page without a token, and an API call with the token.
