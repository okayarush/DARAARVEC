# Vercel entrypoint (Vercel requires functions under /api). All app code lives in src/.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from urllib.parse import parse_qs, urlencode

from server.app import app as _fastapi_app


async def app(scope, receive, send):
    if scope["type"] == "http":
        qs = parse_qs(scope.get("query_string", b"").decode("utf-8"), keep_blank_values=True)
        if "__path" in qs:
            sub = qs.pop("__path")[0]
            scope = dict(scope)
            scope["path"] = f"/api/{sub}"
            scope["raw_path"] = scope["path"].encode("utf-8")
            scope["query_string"] = urlencode(qs, doseq=True).encode("utf-8")
    await _fastapi_app(scope, receive, send)
