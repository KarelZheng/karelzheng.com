#!/usr/bin/env python3
"""Audit karelzheng.com for technical SEO, answer-engine readiness, speed and hygiene.

Usage:  python3 tools/audit.py [base_url]        (default https://karelzheng.com)

Only needs Python 3 and curl. Pillow is used for image dimensions when installed.
Every check prints PASS, WARN or FAIL with the evidence it was decided on.
"""
import concurrent.futures as cf
import datetime as dt
import html
import html.parser
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse

BASE = (sys.argv[1] if len(sys.argv) > 1 else "https://karelzheng.com").rstrip("/")
HOST = urlparse(BASE).netloc
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
PAGES = {"/": "home", "/about": "about"}
LOADING_RELS = {"stylesheet", "preload", "modulepreload", "prefetch", "preconnect", "dns-prefetch", "icon", "apple-touch-icon", "manifest"}
BOT_WALLED = ("linkedin.com", "x.com", "twitter.com", "instagram.com", "strava.com", "crunchbase.com")
_cache = {}
results = []


def fetch(url, method="GET"):
    """Return dict(status, headers, body, size, redirect) for one request, no redirect following."""
    key = (url, method)
    if key in _cache:
        return _cache[key]
    with tempfile.TemporaryDirectory() as d:
        hp, bp = os.path.join(d, "h"), os.path.join(d, "b")
        cmd = ["curl", "-s", "--compressed", "--max-time", "25", "-A", UA, "-D", hp, "-o", bp,
               "-w", "%{http_code} %{size_download} %{redirect_url}", url]
        if method == "HEAD":
            cmd.insert(1, "-I")
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=40).stdout.strip().split(" ", 2)
        except Exception:
            out = ["000", "0", ""]
        headers = {}
        if os.path.exists(hp):
            for line in open(hp, encoding="latin-1"):
                if ":" in line:
                    k, v = line.split(":", 1)
                    headers[k.strip().lower()] = v.strip()
        body = open(bp, "rb").read() if os.path.exists(bp) else b""
    res = {"status": int(out[0]) if out[0].isdigit() else 0, "size": int(out[1]) if len(out) > 1 and out[1].isdigit() else 0,
           "redirect": out[2] if len(out) > 2 else "", "headers": headers, "body": body}
    _cache[key] = res
    return res


def add(area, name, ok, detail="", warn=False):
    status = "PASS" if ok else ("WARN" if warn else "FAIL")
    results.append((area, name, status, detail))


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.metas, self.links, self.anchors, self.imgs = "", [], [], [], []
        self.h1, self.h2, self.ld, self.text = [], [], [], []
        self.resources, self.lang = [], None
        self._stack, self._buf = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "meta":
            self.metas.append(a)
        if tag == "link":
            self.links.append(a)
            if a.get("href") and set((a.get("rel") or "").split()) & LOADING_RELS:
                self.resources.append(a["href"])
        if tag == "a" and a.get("href"):
            self.anchors.append(a)
        if tag == "img":
            self.imgs.append(a)
            self.resources.append(a.get("src", ""))
        if tag == "script":
            if a.get("src"):
                self.resources.append(a["src"])
            self._buf = ("ld" if a.get("type") == "application/ld+json" else "script", [])
        if tag == "style":
            self._buf = ("style", [])
        if tag in ("title", "h1", "h2"):
            self._buf = (tag, [])

    def handle_endtag(self, tag):
        if self._buf and tag in ("title", "h1", "h2", "script", "style"):
            kind, parts = self._buf
            s = "".join(parts).strip()
            if kind == "title":
                self.title = s
            elif kind == "h1":
                self.h1.append(s)
            elif kind == "h2":
                self.h2.append(s)
            elif kind == "ld":
                self.ld.append(s)
            self._buf = None

    def handle_data(self, data):
        if self._buf:
            self._buf[1].append(data)
            if self._buf[0] in ("script", "style", "ld", "title"):
                return
        self.text.append(data)

    def meta(self, name=None, prop=None):
        for m in self.metas:
            if (name and m.get("name") == name) or (prop and m.get("property") == prop):
                return m.get("content", "")
        return None

    def link(self, rel):
        return [l for l in self.links if rel in (l.get("rel") or "").split()]

    @property
    def visible(self):
        return re.sub(r"\s+", " ", " ".join(self.text)).strip()


def ld_nodes(page):
    nodes = []
    for raw in page.ld:
        try:
            data = json.loads(raw)
        except Exception:
            return None
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                if "@type" in x:
                    nodes.append(x)
                stack.extend(x.values())
    return nodes


def types(nodes):
    out = set()
    for n in nodes or []:
        t = n.get("@type")
        out.update(t if isinstance(t, list) else [t])
    return out


def image_size(body):
    try:
        import io
        from PIL import Image
        return Image.open(io.BytesIO(body)).size
    except Exception:
        return None


# ---------------------------------------------------------------- site-wide
r = fetch(BASE + "/")
add("http", "Homepage returns 200", r["status"] == 200, f"status {r['status']}")
r_http = fetch(BASE.replace("https://", "http://") + "/")
add("http", "http redirects to https", r_http["status"] in (301, 308) and r_http["redirect"].startswith("https://"),
    f"{r_http['status']} -> {r_http['redirect']}")
if not HOST.startswith("www."):
    for path in ("/", "/about"):
        rw = fetch(f"https://www.{HOST}{path}")
        add("http", f"www{path} redirects to the bare domain", rw["status"] in (301, 308) and rw["redirect"].rstrip("/") == (BASE + path).rstrip("/"),
            f"{rw['status']} -> {rw['redirect'] or 'no redirect'}")
r_html = fetch(BASE + "/about.html")
add("http", "/about.html redirects to /about", r_html["status"] in (301, 308), f"{r_html['status']} -> {r_html['redirect']}")
r404 = fetch(BASE + "/this-page-does-not-exist-audit")
add("http", "Unknown URL returns 404", r404["status"] == 404, f"status {r404['status']}")
add("http", "404 page is the site's own", b"karelzheng" in r404["body"].lower() or b"Karel Zheng" in r404["body"],
    "custom page" if b"Karel Zheng" in r404["body"] else "host default 404 page")
h = fetch(BASE + "/")["headers"]
add("http", "HTML is compressed", h.get("content-encoding") in ("br", "gzip", "zstd"), h.get("content-encoding", "none"))
for key, label in (("strict-transport-security", "HSTS"), ("x-content-type-options", "X-Content-Type-Options"),
                   ("referrer-policy", "Referrer-Policy"), ("content-security-policy", "Content-Security-Policy"),
                   ("permissions-policy", "Permissions-Policy")):
    add("headers", f"{label} header", key in h, (h.get(key, "missing"))[:70])

robots = fetch(BASE + "/robots.txt")
rtxt = robots["body"].decode("utf-8", "replace")
add("crawl", "robots.txt present", robots["status"] == 200, f"status {robots['status']}")
add("crawl", "robots.txt names the sitemap", "sitemap:" in rtxt.lower(), "")
add("crawl", "robots.txt blocks nothing", not re.search(r"(?im)^disallow:\s*/\s*$", rtxt), "")
add("crawl", "robots.txt has no Crawl-delay", "crawl-delay" not in rtxt.lower(), "Crawl-delay slows Bing, Yandex and Seznam" if "crawl-delay" in rtxt.lower() else "")
ai_bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "PerplexityBot", "Google-Extended"]
missing_bots = [b for b in ai_bots if b.lower() not in rtxt.lower()]
add("aeo", "robots.txt names the main AI crawlers", not missing_bots, "not named: " + ", ".join(missing_bots) if missing_bots else "", warn=True)

sm = fetch(BASE + "/sitemap.xml")
locs = []
try:
    root = ET.fromstring(sm["body"])
    locs = [e.text.strip() for e in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    add("crawl", "sitemap.xml is valid XML", True, f"{len(locs)} URLs")
except Exception as e:
    add("crawl", "sitemap.xml is valid XML", False, str(e)[:60])
bad = [u for u in locs if fetch(u)["status"] != 200]
add("crawl", "Every sitemap URL returns 200", bool(locs) and not bad, ", ".join(bad))

llms = fetch(BASE + "/llms.txt")
ltxt = llms["body"].decode("utf-8", "replace")
add("aeo", "llms.txt present", llms["status"] == 200, f"status {llms['status']}, {len(ltxt.split())} words")
add("aeo", "llms.txt served as text", llms["headers"].get("content-type", "").startswith(("text/plain", "text/markdown")), llms["headers"].get("content-type", ""))
add("aeo", "llms.txt links the about page", "/about" in ltxt, "")

add("aeo", "llms.txt has at least 300 words", len(ltxt.split()) >= 300, f"{len(ltxt.split())} words")
leaks = [u for u in ("/tools/audit.py", "/README.md", "/.vercelignore") if fetch(BASE + u)["status"] == 200]
add("http", "Repo-only files are not served", not leaks, ", ".join(leaks))
repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
keys = [f[:-4] for f in os.listdir(repo) if re.fullmatch(r"[0-9a-f]{32}\.txt", f)]
if keys:
    k = fetch(f"{BASE}/{keys[0]}.txt")
    add("crawl", "IndexNow key file reachable (Bing, Seznam, Yandex)", k["status"] == 200 and k["body"].decode().strip() == keys[0], f"status {k['status']}")
else:
    add("crawl", "IndexNow key file reachable (Bing, Seznam, Yandex)", False, "no key file in the repo", warn=True)

fav = fetch(BASE + "/favicon.ico")
add("icons", "favicon.ico present", fav["status"] == 200, f"{len(fav['body'])} bytes")
try:
    import io
    from PIL import Image
    sizes = sorted(Image.open(io.BytesIO(fav["body"])).info.get("sizes", []))
    add("icons", "favicon.ico holds a 48px image (Google needs a multiple of 48)", any(s[0] % 48 == 0 for s in sizes), str(sizes))
except Exception:
    add("icons", "favicon.ico holds a 48px image", False, "could not read", warn=True)

# ---------------------------------------------------------------- per page
pages = {}
for path, label in PAGES.items():
    url = BASE + path
    res = fetch(url)
    if res["status"] != 200:
        add(label, "Page loads", False, f"status {res['status']}")
        continue
    p = Page()
    p.raw = res["body"].decode("utf-8", "replace")
    p.feed(p.raw)
    pages[path] = p
    canonical_expected = BASE + ("/" if path == "/" else path)

    add(label, "Title length 30 to 60 characters", 30 <= len(p.title) <= 60, f"{len(p.title)}: {p.title}")
    desc = p.meta(name="description") or ""
    add(label, "Meta description 110 to 160 characters", 110 <= len(desc) <= 160, f"{len(desc)} chars")
    can = (p.link("canonical") or [{}])[0].get("href", "")
    add(label, "Canonical URL exact", can == canonical_expected, can or "missing")
    add(label, "Exactly one H1", len(p.h1) == 1, "; ".join(p.h1))
    add(label, "lang and viewport set", bool(p.lang) and bool(p.meta(name="viewport")), f"lang={p.lang}")
    add(label, "Indexable (no noindex)", "noindex" not in (p.meta(name="robots") or ""), p.meta(name="robots") or "no robots meta")
    add(label, "Large snippets and image previews allowed", "max-image-preview:large" in (p.meta(name="robots") or ""), p.meta(name="robots") or "no robots meta")

    og_missing = [k for k in ("og:title", "og:description", "og:image", "og:url", "og:type", "og:site_name") if not p.meta(prop=k)]
    add(label, "Open Graph tags complete", not og_missing, "missing " + ", ".join(og_missing) if og_missing else "")
    add(label, "Twitter card tags", bool(p.meta(name="twitter:card")) and bool(p.meta(name="twitter:image") or p.meta(prop="og:image")), "")
    ogi = p.meta(prop="og:image")
    if ogi:
        im = fetch(ogi)
        size = image_size(im["body"])
        add(label, "Preview image loads at 1200x630", im["status"] == 200 and size in ((1200, 630), None), f"{im['status']} {size}")
    add(label, "Preview image has alt text", bool(p.meta(prop="og:image:alt")), "")

    nodes = ld_nodes(p)
    add(label, "Structured data parses", nodes is not None and len(nodes) > 0, f"{len(nodes or [])} nodes: {', '.join(sorted(t for t in types(nodes) if t))[:90]}")
    t = types(nodes)
    person = next((n for n in nodes or [] if n.get("@type") == "Person" and n.get("sameAs")), None)
    if path == "/":
        add(label, "Structured data: WebSite (site name for Google)", "WebSite" in t, "")
        add(label, "Structured data: ProfilePage with Person", "ProfilePage" in t and "Person" in t, "")
        add(label, "Person links 4+ profiles (sameAs)", bool(person) and len(person.get("sameAs", [])) >= 4, f"{len(person.get('sameAs', [])) if person else 0} profiles")
        add(label, "Person has education and award facts", bool(person) and "alumniOf" in person and "award" in person, "", warn=True)
        img = (person or {}).get("image")
        img = img.get("url") if isinstance(img, dict) else img
        add(label, "Person image resolves", bool(img) and fetch(img)["status"] == 200, img or "missing")
    else:
        add(label, "Structured data: FAQPage", "FAQPage" in t, "")
        qs = [n.get("name", "") for n in nodes or [] if n.get("@type") == "Question"]
        vis = p.visible
        add(label, "Every FAQ question is visible on the page", bool(qs) and all(q in vis for q in qs), f"{len(qs)} questions")
    stamp = next((n.get("dateModified") for n in nodes or [] if n.get("dateModified")), None)
    fresh = False
    if stamp:
        try:
            fresh = (dt.date.today() - dt.date.fromisoformat(stamp[:10])).days <= 45
        except ValueError:
            pass
    add(label, "dateModified within 45 days", fresh, stamp or "missing", warn=True)

    for im in p.imgs:
        src = urljoin(url, im.get("src", ""))
        got = fetch(src)
        add(label, "Image has alt, width and height", bool(im.get("alt")) and bool(im.get("width")) and bool(im.get("height")), im.get("src", ""))
        add(label, "Displayed image under 30 KB", got["status"] == 200 and len(got["body"]) <= 30_000, f"{len(got['body']) / 1000:.1f} KB")

    third = sorted({urlparse(urljoin(url, x)).netloc for x in p.resources if x and urlparse(urljoin(url, x)).netloc not in ("", HOST)})
    add(label, "No third-party requests", not third, ", ".join(third))
    blocking = [l.get("href") for l in p.link("stylesheet")]
    add(label, "No render-blocking stylesheets", not blocking, ", ".join(blocking))
    pre = [l for l in p.link("preload") if l.get("as") == "font"]
    if pre:
        f = fetch(urljoin(url, pre[0]["href"]))
        add(label, "Font preloaded, small and cached long-term", f["status"] == 200 and len(f["body"]) <= 45_000 and "immutable" in f["headers"].get("cache-control", ""),
            f"{len(f['body']) / 1000:.1f} KB, cache-control: {f['headers'].get('cache-control', 'none')}")
    else:
        add(label, "Font preloaded, small and cached long-term", False, "no font preload")
    add(label, "HTML under 15 KB compressed", res["size"] <= 15_000, f"{res['size'] / 1000:.1f} KB")

    icons = p.link("icon")
    add(label, "SVG favicon linked", any((i.get("type") == "image/svg+xml") for i in icons), "")
    ati = p.link("apple-touch-icon")
    if ati:
        a = fetch(urljoin(url, ati[0]["href"]))
        add(label, "Apple touch icon 180x180", a["status"] == 200 and image_size(a["body"]) in ((180, 180), None), str(image_size(a["body"])))
    else:
        add(label, "Apple touch icon 180x180", False, "missing")

    vis = p.visible
    dashes = sorted(set(re.findall("[–—]", res["body"].decode("utf-8", "replace"))))
    add(label, "No em or en dashes", not dashes, "")
    words = len(vis.split())
    need = 150 if path == "/" else 400
    add(label, f"Visible text at least {need} words", words >= need, f"{words} words")
    me = [a for a in p.anchors if "me" in (a.get("rel") or "").split()]
    if path == "/":
        add(label, "Profile links marked rel=me", len(me) >= 4, f"{len(me)} links")
        add(label, "Links to the about page", any(a["href"].rstrip("/") in ("/about", BASE + "/about") for a in p.anchors), "")

    hrefs = sorted({urljoin(url, a["href"]) for a in p.anchors if a["href"].startswith(("http", "/"))})
    with cf.ThreadPoolExecutor(8) as ex:
        statuses = dict(zip(hrefs, ex.map(lambda u: fetch(u)["status"], hrefs)))
    broken, unverifiable = [], []
    for u, s in statuses.items():
        if 200 <= s < 400:
            continue
        (unverifiable if any(b in u for b in BOT_WALLED) or s in (0, 403, 429, 999) else broken).append(f"{s} {u}")
    add(label, f"All {len(hrefs)} links resolve", not broken, "; ".join(broken))
    if unverifiable:
        add(label, "Links that block automated checks", False, "; ".join(unverifiable)[:160], warn=True)

# ---------------------------------------------------------------- consistency
if "/" in pages:
    home = pages["/"]
    home_x = next((a["href"] for a in home.anchors if "x.com/" in a["href"]), "")
    person = next((n for n in ld_nodes(home) or [] if n.get("@type") == "Person" and n.get("sameAs")), {})
    add("facts", "X handle identical on page, in structured data and llms.txt", bool(home_x) and home_x in person.get("sameAs", []) and home_x in ltxt, home_x)
    cities = ["Prague", "Warsaw", "San Francisco", "Budapest"]
    blob = json.dumps(ld_nodes(home))
    add("facts", "Same four cities on page, in structured data and llms.txt",
        all(c in home.visible and c in blob and c in ltxt for c in cities) and "London" not in home.visible + ltxt, ", ".join(cities))
    add("facts", "Ticket size identical everywhere", all("$1M to $4M" in s for s in (home.visible, ltxt, blob)), "$1M to $4M")

if "/" in pages and "/about" in pages:
    def clean(x):
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip()
    home_cos = [html.unescape(n) for n in re.findall(r'<li><a href="[^"]+" title="[^"]+">([^<]+)</a><span>', pages["/"].raw)]
    about_cos = [html.unescape(n) for n in re.findall(r'<li><a href="[^"]+">([^<]+)</a>: ', pages["/about"].raw)]
    ld_cos = [m.get("name") for n in ld_nodes(pages["/"]) or [] if n.get("@type") == "ProfilePage" for m in n.get("mentions", [])]
    llms_cos = re.findall(r"(?m)^- \[([^\]]+)\]\([^)]+\): .*\(\".*\"\)$", ltxt)
    same = bool(home_cos) and home_cos == about_cos == ld_cos == llms_cos
    add("facts", "Company list identical on both pages, in structured data and llms.txt", same,
        f"{len(home_cos)} / {len(about_cos)} / {len(ld_cos)} / {len(llms_cos)} companies")
    visible_faq = [(clean(q), clean(a)) for q, a in re.findall(r"<h3>(.*?)</h3>\s*<p>(.*?)</p>", pages["/about"].raw, re.S)]
    ld_faq = [(n.get("name"), n.get("acceptedAnswer", {}).get("text")) for n in ld_nodes(pages["/about"]) or [] if n.get("@type") == "Question"]
    add("facts", "FAQ answers in structured data match the visible answers", bool(visible_faq) and sorted(visible_faq) == sorted(ld_faq), f"{len(visible_faq)} questions")
    press_n = len(re.findall(r'<li><a hreflang="', pages["/about"].raw))
    ld_press = next((len(n.get("subjectOf", [])) for n in ld_nodes(pages["/"]) or [] if n.get("@type") == "Person" and n.get("sameAs")), 0)
    add("facts", "Press list matches structured data", press_n > 0 and press_n == ld_press, f"{press_n} on page, {ld_press} in structured data")

# ---------------------------------------------------------------- report
width = max(len(n) for _, n, _, _ in results) + 2
area = None
for a, name, status, detail in results:
    if a != area:
        area = a
        print(f"\n[{a}]")
    print(f"  {status:<4}  {name:<{width}} {detail}")
count = {s: sum(1 for r in results if r[2] == s) for s in ("PASS", "WARN", "FAIL")}
print(f"\n{BASE}: {count['PASS']} pass, {count['WARN']} warn, {count['FAIL']} fail, {len(results)} checks")
sys.exit(1 if count["FAIL"] else 0)
