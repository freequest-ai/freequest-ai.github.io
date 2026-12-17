#!/usr/bin/env python3
"""Build the site: src/ -> docs/ (what GitHub Pages serves) and preview/ (the private review copy).

One self-contained page: styles, script and fonts are inlined, so the page makes a single request
and shows its own typefaces at first paint. Run from the repository root:  python3 tools/build.py
"""
import base64, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, DOCS, PREVIEW = ROOT / "src", ROOT / "docs", ROOT / "preview"
cfg = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))

def font_face(family, file, extra):
    data = base64.b64encode((SRC / "fonts" / file).read_bytes()).decode()
    return ('@font-face{font-family:"%s";font-style:normal;font-display:block;%s'
            'src:url(data:font/woff2;base64,%s) format("woff2")}' % (family, extra, data))

FONTS = "/* Typefaces: Instrument Sans (c) 2022 The Instrument Sans Project Authors, and Geist Mono (c) 2024 The Geist Project Authors. Both under the SIL Open Font License 1.1, https://openfontlicense.org */\n" + "\n".join([
    font_face("Instrument Sans", "InstrumentSans-latin.woff2", "font-weight:400 700;font-stretch:75% 100%;"),
    font_face("Geist Mono", "GeistMono-latin.woff2", "font-weight:100 900;"),
])

def fill(text, extra=None):
    values = dict(cfg); values.update(extra or {})
    def sub(m):
        key = m.group(1)
        if key not in values: raise SystemExit("unknown token {{%s}}" % key)
        return html.escape(str(values[key]), quote=True)
    return re.sub(r"\{\{(\w+)\}\}", sub, text)

def seo_head():
    url = cfg["url"]
    robots = "index, follow, max-image-preview:large" if cfg.get("index") else "noindex, nofollow"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Organization", "@id": url + "#org", "name": cfg["brandFull"], "url": url, "logo": url + "logo.png",
         "description": cfg["description"]},
        {"@type": "WebSite", "@id": url + "#site", "url": url, "name": cfg["brandFull"], "publisher": {"@id": url + "#org"}, "inLanguage": "en"},
    ]}
    return "\n".join([
        '<meta name="robots" content="%s">' % robots,
        '<link rel="canonical" href="%s">' % url,
        '<meta property="og:type" content="website">',
        '<meta property="og:locale" content="en_US">',
        '<meta property="og:site_name" content="%s">' % html.escape(cfg["brandFull"]),
        '<meta property="og:title" content="The AI brain of your company">',
        '<meta property="og:description" content="%s">' % html.escape(cfg["description"], quote=True),
        '<meta property="og:url" content="%s">' % url,
        '<meta property="og:image" content="%sog.png">' % url,
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="%s. The AI brain of your company.">' % html.escape(cfg["brandFull"]),
        '<meta name="twitter:card" content="summary_large_image">',
        '<script type="application/ld+json">%s</script>' % json.dumps(ld, ensure_ascii=False),
    ])

PREVIEW_HEAD = ('<meta name="claude:search" content="Marketing website for Freequest AI, a company that builds and runs an AI brain for '
                'other companies. A dark page with an animated map of a company, examples by business function, a four-step method, '
                'questions and a contact form that prepares an email. Also called the Freequest landing page or home page.">')
# Puts back what a reviewer typed in the contact form when the preview is republished (preview copy only).
PREVIEW_BODY = (SRC / "preview-hot.html").read_text(encoding="utf-8") if (SRC / "preview-hot.html").exists() else ""

def page(name, title, variant):
    text = (SRC / name).read_text(encoding="utf-8")
    css = (SRC / "site.css").read_text(encoding="utf-8")
    js = (SRC / "site.js").read_text(encoding="utf-8")
    text = text.replace("/*@STYLE*/", FONTS + "\n" + css).replace("/*@SCRIPT*/", js)
    text = text.replace("<!--@HEAD_SEO-->", seo_head() if variant == "docs" and name == "index.html" else
                        ('<meta name="robots" content="noindex">' if name != "index.html" else ""))
    text = text.replace("<!--@HEAD_PREVIEW-->", PREVIEW_HEAD if variant == "preview" and name == "index.html" else "")
    text = text.replace("<!--@BODY_PREVIEW-->", PREVIEW_BODY if variant == "preview" and name == "index.html" else "")
    return fill(text, {"title": title})

def main():
    for out, variant in ((DOCS, "docs"), (PREVIEW, "preview")):
        out.mkdir(exist_ok=True)
        (out / "index.html").write_text(page("index.html", cfg["title"] if variant == "docs" else cfg["previewTitle"], variant), encoding="utf-8")
        for extra in ("privacy.html", "404.html"):
            if (SRC / extra).exists():
                (out / extra).write_text(page(extra, "", variant), encoding="utf-8")
        for asset in ("favicon.svg", "favicon.png", "apple-touch-icon.png", "logo.png", "og.png"):
            if (SRC / asset).exists():
                (out / asset).write_bytes((SRC / asset).read_bytes())
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    robots = "User-agent: *\nAllow: /\n" + ("Sitemap: %ssitemap.xml\n" % cfg["url"] if cfg.get("index") else "")
    (DOCS / "robots.txt").write_text(robots, encoding="utf-8")
    if cfg.get("index"):
        import datetime
        day = datetime.date.today().isoformat()
        (DOCS / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            '  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n  <url><loc>%sprivacy.html</loc><lastmod>%s</lastmod></url>\n</urlset>\n' % (cfg["url"], day, cfg["url"], day), encoding="utf-8")
    elif (DOCS / "sitemap.xml").exists():
        (DOCS / "sitemap.xml").unlink()
    # A custom domain is served only while docs/CNAME names it: the file follows `url` in site.json.
    host = re.sub(r"^https?://", "", cfg["url"]).split("/")[0]
    if host.endswith(".github.io"):
        if (DOCS / "CNAME").exists():
            (DOCS / "CNAME").unlink()
    else:
        (DOCS / "CNAME").write_text(host, encoding="utf-8")
    size =(DOCS / "index.html").stat().st_size
    print("built docs/ and preview/  (index.html %d KB)" % (size // 1024))

if __name__ == "__main__":
    sys.exit(main())
