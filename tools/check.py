#!/usr/bin/env python3
"""Checks to run before publishing: python3 tools/check.py   (after tools/build.py)

Opens the built page in a headless browser at desktop and phone size and fails on: script errors, a missing file,
sideways scrolling, a link to a missing section, an unresolved {{token}}, a control that does not answer.
"""
import asyncio, json, pathlib, re, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "docs" / "index.html")
problems = []
def need(ok, what):
    if not ok: problems.append(what)

async def run():
    from playwright.async_api import async_playwright
    text = PAGE.read_text(encoding="utf-8")
    need(not re.search(r"\{\{\w+\}\}", text), "an unresolved {{token}} is left in docs/index.html")
    for name in ("privacy.html", "404.html", "favicon.svg", "favicon.png", "apple-touch-icon.png", "og.png", "robots.txt"):
        need((ROOT / "docs" / name).exists(), "docs/%s is missing" % name)
    url = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))["url"]
    need('<link rel="canonical" href="%s">' % url in text, "docs/index.html does not carry the address in site.json: run tools/build.py")
    host, cname = re.sub(r"^https?://", "", url).split("/")[0], ROOT / "docs" / "CNAME"
    if host.endswith(".github.io"):
        need(not cname.exists(), "docs/CNAME exists although `url` in site.json is a github.io address: run tools/build.py")
    else:
        need(cname.exists() and cname.read_text(encoding="utf-8").strip() == host, "docs/CNAME does not name the domain in site.json (%s): run tools/build.py" % host)
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    args = ["--no-sandbox", "--disable-background-networking", "--no-first-run"]
    async with async_playwright() as p:
        b = await (p.chromium.launch(executable_path=chrome, args=args) if chrome else p.chromium.launch())
        for label, size, mobile in (("desktop", (1440, 900), False), ("tablet", (820, 1100), False), ("phone", (390, 844), True), ("small phone", (320, 640), True)):
            ctx = await b.new_context(viewport={"width": size[0], "height": size[1]}, has_touch=mobile, is_mobile=mobile)
            pg = await ctx.new_page(); errs = []
            pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(PAGE.as_uri()); await pg.wait_for_timeout(700)
            wide = await pg.evaluate("document.documentElement.scrollWidth - innerWidth")
            need(wide <= 1, "%s: the page scrolls sideways by %d px" % (label, wide))
            dead = await pg.evaluate("[...document.querySelectorAll('a[href^=\"#\"]')].map(a=>a.getAttribute('href')).filter(h=>h.length>1&&!document.getElementById(h.slice(1)))")
            need(not dead, "%s: links to missing sections %s" % (label, dead))
            if label == "desktop":
                await pg.click('#map-chips .chip[data-run="ops"]')
                need(await pg.evaluate("document.querySelector('#map-steps li span').textContent.includes('ERP')"), "the map's example chips do not change the steps")
                await pg.click("#lt-control"); need(await pg.evaluate("!document.querySelector('#lp-control').hidden"), "the layer tabs do not switch")
                await pg.click('#approve [data-act="approve"]'); need(await pg.evaluate("document.querySelector('#approve').dataset.state==='ok'"), "the approval example does not answer")
                await pg.click("#rt-fin"); need(await pg.evaluate("!document.querySelector('#rp-fin').hidden"), "the example tabs do not switch")
                await pg.fill("#f-case", "A test"); await pg.fill("#f-company", "Test"); await pg.fill("#f-name", "Test"); await pg.fill("#f-email", "test@example.com")
                await pg.click("#request button[type=submit]"); need(await pg.evaluate("!document.querySelector('#ready').hidden"), "the contact form does not prepare the message")
            else:
                if label != "tablet":
                    need(await pg.evaluate("getComputedStyle(document.querySelector('#menu')).display!=='none'"), "%s: the menu button is hidden" % label)
            need(not errs, "%s: errors in the browser console: %s" % (label, errs[:3]))
            await ctx.close()
        await b.close()

asyncio.run(run())
if problems:
    print("NOT ready:"); [print("  - " + x) for x in problems]; sys.exit(1)
print("ready to publish")
