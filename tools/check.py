#!/usr/bin/env python3
"""Checks to run before publishing: python3 tools/check.py   (after tools/build.py)

1. Reads every built page in docs/ and preview/ and fails on: an unresolved {{token}} or <!--@block-->, a page without
   exactly one h1, a title, a description or (docs/ only) its canonical address, an id used twice, and any link to a page,
   a file or a section of this site that leads nowhere.
2. Opens every page of docs/ through a local web server, at desktop and phone size (the main pages also at tablet and
   small-phone size), and fails on: script errors, a file that does not load, sideways scrolling.
3. Tries the controls: menus, the home map and tabs, steppers, filters, glossary search, the self-check, the ask example,
   the approval example and the contact forms.
Ends with "ready to publish" when nothing is wrong.
"""
import asyncio, functools, html.parser, http.server, json, pathlib, re, shutil, sys, threading, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS, PREVIEW = ROOT / "docs", ROOT / "preview"
SITE = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
problems = []
def need(ok, what):
    if not ok: problems.append(what)

# ---------- 1. reading the files ----------
class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.dup, self.links, self.h1, self.title, self.desc, self.canon, self.in_title = set(), set(), [], 0, "", "", "", False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        i = a.get("id")
        if i:
            if i in self.ids: self.dup.add(i)
            self.ids.add(i)
        if tag == "h1": self.h1 += 1
        if tag == "title": self.in_title = True
        if tag == "meta" and a.get("name") == "description": self.desc = a.get("content") or ""
        if tag == "link" and a.get("rel") == "canonical": self.canon = a.get("href") or ""
        for k in ("href", "src", "action", "data-href"):
            if a.get(k): self.links.append(a[k])
    def handle_endtag(self, tag):
        if tag == "title": self.in_title = False
    def handle_data(self, data):
        if self.in_title: self.title += data

def url_of(root, f):
    rel = f.relative_to(root).as_posix()
    return "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)

def file_of(root, path):
    path = urllib.parse.unquote(path)
    f = root / path.lstrip("/")
    if path.endswith("/") or f.is_dir(): f = f / "index.html"
    return f

def read_all(root, label, canonical):
    pages = {}
    for f in sorted(root.rglob("*.html")):
        text = f.read_text(encoding="utf-8")
        p = Page(); p.feed(text); p.text = text
        pages[url_of(root, f)] = p
    host = SITE["url"].rstrip("/")
    for url, p in pages.items():
        where = "%s %s" % (label, url)
        need(not re.search(r"\{\{\s*\w+\s*\}\}", p.text), "%s: an unresolved {{token}} is left" % where)
        need("<!--@" not in p.text and "<!--#" not in p.text, "%s: an unresolved <!--@block--> is left" % where)
        need(p.h1 == 1, "%s: %d h1 headings, not one" % (where, p.h1))
        need(p.title.strip(), "%s: no title" % where)
        need(p.desc.strip(), "%s: no description" % where)
        need(not p.dup, "%s: ids used twice: %s" % (where, sorted(p.dup)[:5]))
        if canonical and url != "/404.html":
            need(p.canon == host + url, "%s: its canonical address is %r, not %r: run tools/build.py" % (where, p.canon, host + url))
        for link in p.links:
            if link.startswith(("mailto:", "tel:", "data:", "javascript:")): continue
            if link.startswith(("http://", "https://", "//")):
                if not link.startswith(host + "/"): continue
                link = link[len(host):]
            target = urllib.parse.urlsplit(urllib.parse.urljoin("http://site" + url, link))
            dest = target.path or url
            f = file_of(root, dest)
            if not f.exists():
                problems.append("%s: the link %r leads to a missing file" % (where, link)); continue
            if target.fragment:
                tp = pages.get(url_of(root, f)) if f.suffix == ".html" else None
                need(tp is not None and target.fragment in tp.ids, "%s: the link %r leads to a missing section" % (where, link))
    return pages

need(DOCS.is_dir() and PREVIEW.is_dir(), "docs/ or preview/ is missing: run tools/build.py")
pages = read_all(DOCS, "docs", True)
read_all(PREVIEW, "preview", False)
for name in ("favicon.svg", "favicon.png", "apple-touch-icon.png", "og.png", "robots.txt", ".nojekyll", "assets/site.css", "assets/site.js"):
    need((DOCS / name).exists(), "docs/%s is missing" % name)
for path in SITE.get("keep", []):
    need(file_of(DOCS, path).exists(), "%s was online before and must stay alive: docs has no page for it" % path)
need((DOCS / "sitemap.xml").exists() == bool(SITE.get("index")), "docs/sitemap.xml does not match `index` in site.json: run tools/build.py")
host, cname = re.sub(r"^https?://", "", SITE["url"]).split("/")[0], DOCS / "CNAME"
if host.endswith(".github.io"):
    need(not cname.exists(), "docs/CNAME exists although `url` in site.json is a github.io address: run tools/build.py")
else:
    need(cname.exists() and cname.read_text(encoding="utf-8").strip() == host, "docs/CNAME does not name the domain in site.json (%s): run tools/build.py" % host)
seen = {}
for url, p in pages.items():
    if p.title in seen: problems.append("docs %s and %s have the same title" % (seen[p.title], url))
    seen.setdefault(p.title, url)

# ---------- 2 and 3. opening the pages ----------
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

KEY = ["/", "/platform/", "/platform/control/", "/solutions/sales/", "/use-cases/", "/method/", "/pricing/",
       "/resources/choosing-your-first-process/", "/resources/glossary/", "/questions/", "/contact/"]
SIZES = (("desktop", (1440, 900), False), ("tablet", (820, 1100), False), ("phone", (390, 844), True), ("small phone", (320, 640), True))

async def controls(pg, base):
    async def ok(expr, what):
        need(await pg.evaluate(expr), what)
    await pg.goto(base + "/"); await pg.wait_for_timeout(600)
    await pg.hover("#nav .nav__btn"); await pg.wait_for_timeout(250)
    await ok("document.querySelector('#nav .nav__btn').getAttribute('aria-expanded')==='true'", "the Platform menu does not open")
    await pg.mouse.move(700, 600); await pg.wait_for_timeout(400)
    await pg.click('#map-chips .chip[data-run="ops"]')
    await ok("document.querySelector('#map-steps li span').textContent.includes('ERP')", "home: the map's example chips do not change the steps")
    await pg.click("#lt-control"); await ok("!document.querySelector('#lp-control').hidden", "home: the layer tabs do not switch")
    await pg.click('#approve [data-act="approve"]'); await ok("document.querySelector('#approve').dataset.state==='ok'", "home: the approval example does not answer")
    await pg.click("#rt-fin"); await ok("!document.querySelector('#rp-fin').hidden", "home: the example tabs do not switch")
    for path in ("/", "/contact/"):
        await pg.goto(base + path); await pg.wait_for_timeout(300)
        await pg.fill("#f-case", "A test"); await pg.fill("#f-company", "Test"); await pg.fill("#f-name", "Test"); await pg.fill("#f-email", "test@example.com")
        await pg.click("#request button[type=submit]")
        await ok("!document.querySelector('#ready').hidden && document.querySelector('#ready-text').textContent.includes('A test')", "%s: the contact form does not prepare the message" % path)
    await pg.goto(base + "/platform/"); await pg.wait_for_timeout(300)
    await pg.click('[data-stepper] [data-act="next"]')
    await ok("document.querySelectorAll('[data-stepper] .st')[1].classList.contains('is-cur')", "/platform/: the step-by-step does not move on")
    await pg.goto(base + "/solutions/finance/"); await pg.wait_for_timeout(300)
    await pg.click('.lanes [data-act="next"]')
    await ok("document.querySelector('.lanes').querySelectorAll('.st')[1].classList.contains('is-cur')", "/solutions/finance/: the run does not move on")
    await pg.goto(base + "/use-cases/"); await pg.wait_for_timeout(300)
    await pg.click('[data-f="fn"][data-v="finance"]')
    await ok("[...document.querySelectorAll('#uc-list .ucs')].filter(x=>!x.hidden).length===4 && document.querySelector('.filters [data-count]').textContent==='4'", "/use-cases/: the function filter does not filter")
    await pg.click('[data-f="ind"][data-v="retail"]')
    await ok("[...document.querySelectorAll('#uc-list .ucs')].every(x=>x.hidden || (x.dataset.fn==='finance' && x.dataset.ind.split(' ').includes('retail')))", "/use-cases/: the two filters do not combine")
    await pg.goto(base + "/platform/connectors/"); await pg.wait_for_timeout(300)
    await pg.click('[data-f="cat"][data-v="crm"]')
    await ok("[...document.querySelectorAll('#conn-table tbody tr')].every(r=>r.hidden || r.dataset.cat==='crm')", "/platform/connectors/: the category filter does not filter")
    await pg.goto(base + "/platform/control/"); await pg.wait_for_timeout(300)
    await pg.click('#approve [data-act="back"]'); await ok("document.querySelector('#approve').dataset.state==='back'", "/platform/control/: the approval example does not answer")
    await pg.click('[data-filter="#log tbody"] [data-f="who"][data-v="agent"]')
    await ok("[...document.querySelectorAll('#log tbody tr')].every(r=>r.hidden || r.dataset.who==='agent') && [...document.querySelectorAll('#log tbody tr')].some(r=>r.hidden)", "/platform/control/: the log filter does not filter")
    await pg.goto(base + "/platform/memory/"); await pg.wait_for_timeout(300)
    await pg.click('#ask [data-q="2"]'); await pg.wait_for_timeout(2500)
    await ok("document.querySelector('#ask .ask__q').textContent.includes('certificate') && !document.querySelector('#ask .ask__a').textContent.includes('**')", "/platform/memory/: the ask example does not answer cleanly")
    await pg.goto(base + "/resources/glossary/"); await pg.wait_for_timeout(300)
    total = await pg.evaluate("document.querySelectorAll('.gl__item').length")
    await pg.fill("#gl-q", "mcp"); await pg.wait_for_timeout(100)
    n = await pg.evaluate("[...document.querySelectorAll('.gl__item')].filter(x=>!x.hidden).length")
    need(0 < n < total, "/resources/glossary/: the search does not filter the terms")
    await pg.goto(base + "/resources/choosing-your-first-process/"); await pg.wait_for_timeout(300)
    for i in range(1, 8): await pg.check("#f%dc" % i)
    await ok("document.querySelector('#fit-out').textContent.includes('14 out of 14')", "the self-check does not score the answers")

async def run():
    from playwright.async_api import async_playwright
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DOCS)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    args = ["--no-sandbox", "--disable-background-networking", "--no-first-run"]
    urls = [u for u in pages if u != "/404.html"]
    async with async_playwright() as p:
        b = await (p.chromium.launch(executable_path=chrome, args=args) if chrome else p.chromium.launch())
        for label, size, mobile in SIZES:
            ctx = await b.new_context(viewport={"width": size[0], "height": size[1]}, has_touch=mobile, is_mobile=mobile)
            pg = await ctx.new_page(); errs, bad = [], []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.on("requestfailed", lambda r: bad.append(r.url) if r.url.startswith(base) else None)
            pg.on("response", lambda r: bad.append("%s (%d)" % (r.url, r.status)) if r.url.startswith(base) and r.status >= 400 else None)
            for url in (urls if label in ("desktop", "phone") else KEY):
                del errs[:], bad[:]
                await pg.goto(base + url); await pg.wait_for_timeout(450)
                wide = await pg.evaluate("document.documentElement.scrollWidth - innerWidth")
                need(wide <= 1, "%s %s: the page scrolls sideways by %d px" % (label, url, wide))
                need(not errs, "%s %s: errors in the browser console: %s" % (label, url, errs[:3]))
                need(not bad, "%s %s: files that do not load: %s" % (label, url, [x.replace(base, "") for x in bad[:3]]))
            if mobile:
                await pg.goto(base + "/pricing/"); await pg.wait_for_timeout(300)
                need(await pg.evaluate("getComputedStyle(document.querySelector('#menu')).display!=='none'"), "%s: the menu button is hidden" % label)
                await pg.click("#menu")
                need(await pg.evaluate("(r => document.querySelector('#nav').classList.contains('is-open') && r.top < 80 && r.bottom >= innerHeight - 2)(document.querySelector('#nav').getBoundingClientRect())"),
                     "%s: the menu does not open over the page" % label)
                await pg.click("#nav .nav__btn")
                need(await pg.evaluate("document.querySelector('#nav .nav__btn').getAttribute('aria-expanded')==='true'"), "%s: a menu group does not open" % label)
            if label == "desktop":
                del errs[:]
                await controls(pg, base)
                need(not errs, "desktop: errors in the browser console while trying the controls: %s" % errs[:3])
            await ctx.close()
        await b.close()
    srv.shutdown()

if not problems:
    asyncio.run(run())
if problems:
    print("NOT ready:"); [print("  - " + x) for x in problems]; sys.exit(1)
print("ready to publish: %d pages" % len(pages))
