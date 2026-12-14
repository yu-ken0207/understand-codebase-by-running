"""A fake server with scripted answers, plugged into httpx's own MockTransport (the same stand-in httpx's tests use); no network.

Routes:
  GET /users        200 with JSON
  GET /protected    401 with a Digest challenge without Authorization; 200 with it
  GET /old          302 to /new
  GET /new          404
"""
import httpx

CHALLENGE = 'Digest realm="tour@example.com", qop="auth", nonce="abc123", opaque="xyz"'


def handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/users":
        page = request.url.params.get("page", "1")
        return httpx.Response(200, json={"page": int(page), "users": ["ada", "linus"]})
    if path == "/protected":
        if "authorization" not in request.headers:
            return httpx.Response(401, headers={"WWW-Authenticate": CHALLENGE})
        return httpx.Response(200, json={"secret": 42})
    if path == "/old":
        return httpx.Response(302, headers={"Location": "/new"})
    return httpx.Response(404, text="not found")


def make_client(**kwargs) -> httpx.Client:
    log = []
    hooks = {"request": [lambda r: log.append(f"sent {r.method} {r.url.path}")],
             "response": [lambda r: log.append(f"got {r.status_code}")]}
    client = httpx.Client(base_url="https://api.example.com", transport=httpx.MockTransport(handler),
                          event_hooks=hooks, **kwargs)
    client.tour_log = log
    return client
