# karelzheng.com

Personal site of Karel Zheng. Plain static files with no build step: Vercel serves this repo as it is, and a push to `main` deploys.

## What is where

| Path | What it is |
|---|---|
| `index.html` | Front page: photo, four bio lines, links, portfolio list, About KAYA |
| `about.html` | Served at `/about`: intro, background, FAQ, portfolio in plain words, press |
| `404.html` | Not-found page |
| `llms.txt` | Plain-text summary for AI assistants. Generated, do not edit by hand |
| `robots.txt`, `sitemap.xml` | Crawler files |
| `vercel.json` | Clean URLs, www redirect, security headers, cache lifetimes |
| `fonts/`, `img/`, `favicon.*`, `icon-*.png`, `apple-touch-icon.png`, `og-image.png` | Generated assets |
| `<32 hex characters>.txt` | IndexNow key, lets Bing, Seznam and Yandex be notified of changes |
| `tools/` | Scripts and source files. Not deployed (see `.vercelignore`) |

## Changing something

The visible HTML of the two pages is the single source of truth. Structured data, `llms.txt` and the sitemap are derived from it.

    python3 tools/sync.py --date today    # re-derive structured data, llms.txt, sitemap dates
    python3 tools/serve.py                # preview at http://localhost:8000, same URLs and headers as live
    git commit -am "..." && git push      # deploy
    python3 tools/audit.py                # check the live site (about 90 checks)
    python3 tools/indexnow.py             # notify Bing, Seznam, Yandex

**Add or change a company**

1. `index.html`: add an `<li>` to the portfolio list. The link `title` is the plain description, the `<span>` is the tagline.
2. `about.html`: add the same company at the same position in "Portfolio in plain words", and name it in the "Which companies" answer.
3. Run `tools/sync.py`. It stops with an error if the two lists differ.

**Add a press item**

Add an `<li>` at the top of "In the news" in `about.html`, keeping the `hreflang` and `<time datetime>` pattern of the other items, then run `tools/sync.py`.

**Change the photo, the typeface or the icons**

Replace the source file in `tools/src/` and run `python3 tools/build_assets.py` (needs `pip install pillow fonttools brotli`). Photos are cached by browsers for a year, so a new photo needs a new file name: change `PHOTO_NAME` in `build_assets.py`, update the `<img>` in `index.html`, run `tools/sync.py`.

**Change the link preview card**

Edit the text at the top of `tools/make_og.py` and run it. It redraws `og-image.png`.

## Conventions

- The front page stays minimal. Longer text, the FAQ and press go on `/about`.
- Company taglines on the front page are Karel's own wording. Plain descriptions go in the `title` attributes and on `/about`.
- No em dashes or en dashes anywhere on the site.
- Cities, ticket size, handles and the company list read the same on both pages, in structured data and in `llms.txt`. `tools/audit.py` checks this.
- No scripts and no third-party requests. The content security policy in `vercel.json` blocks both, so adding analytics or an embed means loosening that policy first.

## Things only Karel can do

- Google Search Console and Bing Webmaster Tools: verify the domain, submit `sitemap.xml`, request indexing after bigger changes.
- Keep LinkedIn, X, the kaya.vc team page and Crunchbase in line with the front page, each linking to karelzheng.com.
