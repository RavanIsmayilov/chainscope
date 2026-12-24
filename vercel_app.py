"""Entry point for the public demo on Vercel."""

from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from chainscope.api.app import app as api

# Every request comes through Vercel's proxy, and the rate limits need the visitor's own address.
app = ProxyHeadersMiddleware(api, trusted_hosts="*")
