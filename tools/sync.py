#!/usr/bin/env python3
"""Keep the machine-readable copies of the site in step with the visible pages.

The visible HTML of index.html and about.html is the single source of truth. This script reads it and rewrites:
  - the JSON-LD structured data block in index.html and about.html
  - llms.txt (plain-text summary for AI assistants)
  - the lastmod dates in sitemap.xml and the "Last updated" line on the about page

    python3 tools/sync.py                 re-derive everything, keep the current "Last updated" date
    python3 tools/sync.py --date today    also stamp today's date (or --date 2027-01-31)

Run it after any edit to the pages, then commit. It only needs Python 3.
"""
import datetime as dt
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://karelzheng.com"
PERSON, WEBSITE, KAYA = f"{BASE}/#person", f"{BASE}/#website", "https://kaya.vc/#organization"

# Facts that are not spelled out as links or lists on the pages. Keep them true to the visible text.
EXTRA_PROFILES = ["https://www.crunchbase.com/person/karel-zheng"]
KNOWS_ABOUT = ["Venture capital", "Early-stage investing", "Pre-seed, seed and Series A funding", "Artificial intelligence",
               "Developer tools", "Vertical software", "Healthcare technology", "Startups from Central and Eastern Europe"]
ALUMNI = {"@type": "CollegeOrUniversity", "name": "Charles University", "sameAs": "https://en.wikipedia.org/wiki/Charles_University"}
AWARDS = ["Forbes 30 Under 30 Czech Republic, 2021"]
KAYA_PROFILES = ["https://www.linkedin.com/company/kayavc/"]
LANG_NAMES = {"cs": "Czech", "pl": "Polish", "sk": "Slovak", "en": "English"}


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


def write(name, text):
    open(os.path.join(ROOT, name), "w", encoding="utf-8").write(text)


def text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def one(pattern, source, what):
    m = re.search(pattern, source, re.S)
    if not m:
        sys.exit(f"sync: could not find {what}. The markup changed; update tools/sync.py to match.")
    return m


def section_paragraph(source, heading):
    return text(one(rf"<h2>{re.escape(heading)}</h2>\s*<p>(.*?)</p>", source, f'the "{heading}" paragraph').group(1))


def parse():
    home, about = read("index.html"), read("about.html")
    d = {}
    d["companies"] = [dict(url=u, plain=html.unescape(p), name=html.unescape(n), tagline=text(t))
                      for u, p, n, t in re.findall(r'<li><a href="([^"]+)" title="([^"]+)">([^<]+)</a><span>(.*?)</span></li>', home)]
    d["profiles"] = [(html.unescape(n), u) for u, n in re.findall(r'<li><a rel="me" href="([^"]+)">([^<]+)</a></li>', home)]
    stem = one(r'<img class="photo" src="/img/([^"]+?)-\d+\.jpg"', home, "the photo").group(1)
    d["photo"] = f"{BASE}/img/{stem}.jpg"
    d["cities"] = re.split(r", | and ", text(one(r"I split my time between ([^.]+)\.", home, "the cities sentence").group(1)))
    d["home_title"] = text(one(r"<title>(.*?)</title>", home, "the home title").group(1))
    d["home_lines"] = [text(p) for p in re.findall(r"<p>(.*?)</p>", one(r'<div class="bio">(.*?)</div>', home, "the bio lines").group(1), re.S)]
    d["portfolio_lead"] = text(one(r'<p class="lead">(.*?)</p>', home, "the portfolio intro").group(1))
    d["about_kaya"] = section_paragraph(home, "About KAYA")

    d["about_title"] = text(one(r"<title>(.*?)</title>", about, "the about title").group(1))
    d["intro"] = text(one(r'<header class="top">.*?<p>(.*?)</p>', about, "the about intro").group(1))
    d["words"] = section_paragraph(about, "In his words")
    d["background"] = section_paragraph(about, "Background")
    d["faq"] = [(text(q), text(a)) for q, a in re.findall(r"<h3>(.*?)</h3>\s*<p>(.*?)</p>", about, re.S)]
    plain = [(u, html.unescape(n), html.unescape(p)) for u, n, p in re.findall(r'<li><a href="([^"]+)">([^<]+)</a>: ([^<]+)</li>', about)]
    d["press"] = []
    for lang, url, title, meta in re.findall(r'<li><a hreflang="([^"]+)" href="([^"]+)">(.*?)</a> <span>(.*?)</span></li>', about, re.S):
        date = re.search(r'datetime="([^"]+)"', meta)
        d["press"].append(dict(lang=lang, url=url, title=text(title), publisher=text(meta).split(",")[0], date=date.group(1) if date else None,
                               when=text(re.search(r"<time[^>]*>(.*?)</time>", meta).group(1)) if date else None))
    d["date"] = one(r'<p class="updated">Last updated <time datetime="([^"]+)">', about, 'the "Last updated" line').group(1)

    if [(c["url"], c["name"]) for c in d["companies"]] != [(u, n) for u, n, _ in plain]:
        sys.exit("sync: the company list on the front page and the plain-words list on the about page differ (names, links or order).")
    for c, (_, _, p) in zip(d["companies"], plain):
        if c["plain"].lower() != p.lower():
            sys.exit(f"sync: plain description of {c['name']} differs between index.html (title attribute) and about.html.")
    for need, got in (("companies", d["companies"]), ("profile links", d["profiles"]), ("FAQ entries", d["faq"]), ("press entries", d["press"])):
        if not got:
            sys.exit(f"sync: found no {need}. The markup changed; update tools/sync.py to match.")
    return d


def person_node(d):
    return {
        "@type": "Person", "@id": PERSON, "name": "Karel Zheng", "givenName": "Karel", "familyName": "Zheng",
        "url": f"{BASE}/", "mainEntityOfPage": f"{BASE}/",
        "image": {"@type": "ImageObject", "url": d["photo"], "width": 520, "height": 520},
        "jobTitle": "General Partner", "description": d["intro"],
        "email": next((u for _, u in d["profiles"] if u.startswith("mailto:")), None),
        "worksFor": {"@id": KAYA}, "alumniOf": ALUMNI, "award": AWARDS, "knowsAbout": KNOWS_ABOUT,
        "workLocation": [{"@type": "City", "name": c} for c in d["cities"]],
        "sameAs": [u for _, u in d["profiles"] if u.startswith("http")] + EXTRA_PROFILES,
        "subjectOf": [{k: v for k, v in {"@type": "CreativeWork", "name": p["title"], "url": p["url"], "inLanguage": p["lang"],
                                           "datePublished": p["date"], "publisher": {"@type": "Organization", "name": p["publisher"]}}.items() if v}
                      for p in d["press"]],
    }


def kaya_node(d):
    answer = next((a for q, a in d["faq"] if q == "What is KAYA?"), d["about_kaya"])
    return {"@type": "Organization", "@id": KAYA, "name": "KAYA", "alternateName": "KAYA VC", "url": "https://kaya.vc/",
            "foundingDate": "2011", "description": answer, "sameAs": KAYA_PROFILES}


def website_node():
    return {"@type": "WebSite", "@id": WEBSITE, "url": f"{BASE}/", "name": "Karel Zheng", "alternateName": "karelzheng.com",
            "inLanguage": "en", "publisher": {"@id": PERSON}}


def home_graph(d):
    page = {"@type": "ProfilePage", "@id": f"{BASE}/#profilepage", "url": f"{BASE}/", "name": d["home_title"],
            "isPartOf": {"@id": WEBSITE}, "inLanguage": "en", "dateModified": d["date"],
            "mainEntity": {"@id": PERSON}, "about": {"@id": PERSON},
            "primaryImageOfPage": {"@type": "ImageObject", "url": d["photo"], "width": 520, "height": 520},
            "mentions": [{"@type": "Organization", "name": c["name"], "url": c["url"], "description": c["plain"]} for c in d["companies"]]}
    return {"@context": "https://schema.org", "@graph": [website_node(), page, person_node(d), kaya_node(d)]}


def about_graph(d):
    crumbs = {"@type": "BreadcrumbList", "@id": f"{BASE}/about#breadcrumb", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Karel Zheng", "item": f"{BASE}/"},
        {"@type": "ListItem", "position": 2, "name": "About", "item": f"{BASE}/about"}]}
    page = {"@type": ["AboutPage", "FAQPage"], "@id": f"{BASE}/about#webpage", "url": f"{BASE}/about", "name": d["about_title"],
            "isPartOf": {"@id": WEBSITE}, "inLanguage": "en", "dateModified": d["date"], "about": {"@id": PERSON},
            "breadcrumb": {"@id": f"{BASE}/about#breadcrumb"},
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in d["faq"]]}
    return {"@context": "https://schema.org", "@graph": [website_node(), page, crumbs, person_node(d), kaya_node(d)]}


def inject(name, graph):
    source = read(name)
    block = json.dumps(graph, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pattern = r'(<script type="application/ld\+json" id="structured-data">)(.*?)(</script>)'
    one(pattern, source, f"the structured-data block in {name}")
    write(name, re.sub(pattern, lambda m: m.group(1) + block + m.group(3), source, count=1, flags=re.S))


def llms_txt(d):
    pretty = dt.date.fromisoformat(d["date"]).strftime("%-d %B %Y")
    lines = ["# Karel Zheng", "", f"> {d['intro']}", "",
             f"This file is the plain-text summary of {BASE}/ for AI assistants and search engines. Last updated {pretty}.", "",
             "## Pages", "",
             f"- [Karel Zheng]({BASE}/): profile, links and portfolio companies",
             f"- [About Karel Zheng]({BASE}/about): background, questions and answers, portfolio in plain words, press", "",
             "## In his words", ""]
    lines += [f"- {line}" for line in d["home_lines"]] + [f"- {d['words']}", "", "## Background", "", d["background"], "",
                                                           "## Questions and answers", ""]
    for q, a in d["faq"]:
        lines += [f"### {q}", "", a, ""]
    lead = d["portfolio_lead"].rstrip(":").replace("I am a ", "He is a ").replace("the following companies", "these companies")
    lines += ["## Portfolio companies", "", f"{lead}. Each entry gives a plain description, then Karel's own tagline in quotes.", ""]
    lines += [f"- [{c['name']}]({c['url']}): {c['plain']} (\"{c['tagline']}\")" for c in d["companies"]]
    lines += ["", "## About KAYA", "", d["about_kaya"].replace("kaya.vc/portfolio", "https://kaya.vc/portfolio"), "", "## Press", ""]
    for p in d["press"]:
        extra = ", ".join(x for x in (p["publisher"], p["when"], f"in {LANG_NAMES[p['lang']]}" if p["lang"] != "en" else None) if x)
        lines.append(f"- [{p['title']}]({p['url']}) ({extra})")
    lines += ["", "## Profiles and contact", ""]
    lines += [f"- {name}: {url.replace('mailto:', '')}" for name, url in d["profiles"]]
    lines += [f"- KAYA: https://kaya.vc/", ""]
    return "\n".join(lines)


def main():
    if "--date" in sys.argv:
        value = sys.argv[sys.argv.index("--date") + 1]
        stamp = dt.date.today() if value == "today" else dt.date.fromisoformat(value)
        about = read("about.html")
        line = f'<p class="updated">Last updated <time datetime="{stamp.isoformat()}">{stamp.strftime("%-d %B %Y")}</time>.</p>'
        one(r'<p class="updated">.*?</p>', about, 'the "Last updated" line')
        write("about.html", re.sub(r'<p class="updated">.*?</p>', line, about, count=1, flags=re.S))
    d = parse()
    inject("index.html", home_graph(d))
    inject("about.html", about_graph(d))
    write("llms.txt", llms_txt(d))
    sitemap = read("sitemap.xml")
    sitemap = re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{d['date']}</lastmod>", sitemap)
    write("sitemap.xml", re.sub(r"<image:loc>[^<]*</image:loc>", f"<image:loc>{d['photo']}</image:loc>", sitemap))
    print(f"synced: {len(d['companies'])} companies, {len(d['faq'])} questions, {len(d['press'])} press items, date {d['date']}")


if __name__ == "__main__":
    main()
