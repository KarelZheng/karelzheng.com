#!/usr/bin/env python3
"""Serve the site locally the way Vercel does: clean URLs, the custom 404 page and the headers from vercel.json.

    python3 tools/serve.py [port]        then open http://localhost:8000
"""
import http.server
import json
import mimetypes
import os
import re
import sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = json.load(open(os.path.join(ROOT, "vercel.json")))
IGNORED = {line.strip() for line in open(os.path.join(ROOT, ".vercelignore")) if line.strip()}
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("application/manifest+json", ".webmanifest")


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        for rule in CONFIG.get("redirects", []):
            if "has" not in rule and re.fullmatch(rule["source"], path):
                self.send_response(308)
                self.send_header("Location", rule["destination"])
                self.end_headers()
                return
        if path.endswith(".html"):
            self.send_response(308)
            self.send_header("Location", path[:-5] if path != "/index.html" else "/")
            self.end_headers()
            return
        rel = path.lstrip("/") or "index.html"
        status, target = 200, None
        if rel.split("/")[0] not in IGNORED and ".." not in rel:
            for candidate in (rel, rel + ".html"):
                full = os.path.join(ROOT, candidate)
                if os.path.isfile(full) and not candidate.startswith("."):
                    target = full
                    break
        if target is None:
            status, target = 404, os.path.join(ROOT, "404.html")
        body = open(target, "rb").read()
        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith(("json", "xml")):
            ctype += "; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for rule in CONFIG.get("headers", []):
            if re.fullmatch(rule["source"], path):
                for h in rule["headers"]:
                    self.send_header(h["key"], h["value"])
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"http://localhost:{port}")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
