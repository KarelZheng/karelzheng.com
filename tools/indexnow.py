#!/usr/bin/env python3
"""Tell Bing, Seznam, Yandex and the other IndexNow search engines that the pages changed.

    python3 tools/indexnow.py          (run after a deploy; needs curl)

Bing's index also feeds ChatGPT search and Copilot. Google does not use IndexNow: for Google, request indexing
in Search Console. The key is the 32-character .txt file in the repo root, which must be live on the site.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "karelzheng.com"

keys = [f[:-4] for f in os.listdir(ROOT) if re.fullmatch(r"[0-9a-f]{32}\.txt", f)]
if not keys:
    sys.exit("No IndexNow key file (32 hex characters + .txt) in the repo root.")
urls = re.findall(r"<loc>([^<]+)</loc>", open(os.path.join(ROOT, "sitemap.xml")).read())
payload = {"host": HOST, "key": keys[0], "keyLocation": f"https://{HOST}/{keys[0]}.txt", "urlList": urls}
result = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "30", "-X", "POST",
                         "https://api.indexnow.org/indexnow", "-H", "Content-Type: application/json; charset=utf-8",
                         "--data", json.dumps(payload)], capture_output=True, text=True)
code = result.stdout.strip()
meaning = {"200": "accepted", "202": "accepted, key check pending", "400": "bad request", "403": "key not valid or not reachable",
           "422": "URLs do not match the host or key", "429": "too many requests"}.get(code, "unexpected response")
print(f"IndexNow: {code} {meaning} for {len(urls)} URLs: {', '.join(urls)}")
sys.exit(0 if code in ("200", "202") else 1)
