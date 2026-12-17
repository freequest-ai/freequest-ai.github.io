#!/usr/bin/env python3
"""Rebuild the pictures that are not part of the page: icons and the sharing picture (og.png).

Run after the brand name, the headline or the mark changes:  python3 tools/make_assets.py
Then run tools/build.py, which copies them next to the page. Needs Playwright with a Chromium or Chrome.
"""
import asyncio, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build  # reuses the fonts and the token filling

ROOT = build.ROOT; SRC = build.SRC

async def main():
    from playwright.async_api import async_playwright
    import shutil
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--disable-background-networking", "--no-first-run"]) if chrome else await p.chromium.launch()
        svg = (SRC / "favicon.svg").read_text(encoding="utf-8")
        for name, size in (("favicon.png", 48), ("apple-touch-icon.png", 180), ("logo.png", 512)):
            pg = await b.new_page(viewport={"width": size, "height": size})
            await pg.set_content('<body style="margin:0;background:#070A09">' + svg.replace("<svg ", '<svg width="%d" height="%d" ' % (size, size), 1))
            await pg.screenshot(path=str(SRC / name), omit_background=False)
            await pg.close()
        css = (SRC / "site.css").read_text(encoding="utf-8")
        og = build.fill((SRC / "og.html").read_text(encoding="utf-8").replace("/*@STYLE*/", build.FONTS + "\n" + css))
        pg = await b.new_page(viewport={"width": 1200, "height": 630})
        await pg.set_content(og); await pg.wait_for_timeout(400)
        await pg.screenshot(path=str(SRC / "og.png"))
        await b.close()
    print("wrote favicon.png, apple-touch-icon.png, logo.png, og.png in src/")

if __name__ == "__main__":
    asyncio.run(main())
