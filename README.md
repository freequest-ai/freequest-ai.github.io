# Freequest AI website

Source of the Freequest AI website, https://www.freequest.ai/. Static files, served by GitHub Pages from the `docs/` folder of the `main` branch: what is pushed to `main` is online about a minute later.

## What is where

| Path | What it is |
| --- | --- |
| `site.json` | The values used across the site: brand name, legal name, contact email, address of the site, and whether search engines may index it. |
| `src/index.html` | The page: all the text and structure. |
| `src/site.css` | The design: colours, type, layout. Its first lines state the design rules. |
| `src/site.js` | The behaviour: the living map in the hero, the tabs, the approval example, the contact form. |
| `src/privacy.html`, `src/404.html` | The privacy page and the page shown for an address that does not exist. |
| `src/og.html` | Template of the picture shown when the site is shared (1200 × 630). |
| `src/fonts/` | The two typefaces, Instrument Sans and Geist Mono, with their licences (SIL Open Font License 1.1). |
| `src/favicon.svg` | The mark. The PNG icons and `og.png` next to it are generated. |
| `docs/` | The built site, as GitHub Pages serves it. Do not edit by hand: it is overwritten by the build. |
| `tools/build.py` | Builds `docs/` (the site) and `preview/` (a private review copy, not committed). |
| `tools/make_assets.py` | Rebuilds the icons and the sharing picture. |
| `tools/check.py` | Checks to run before publishing. |

The built page is one self-contained file: styles, script and fonts are inside it, so it makes a single request and calls no other server.

## Changing the site

1. Edit the files in `src/` (or `site.json`).
2. If the brand name, the headline or the mark changed: `python3 tools/make_assets.py`.
3. Build: `python3 tools/build.py`.
4. Check: `python3 tools/check.py`. It must end with "ready to publish".
5. Commit and push to `main`.

The tools need Python 3 with Playwright and a Chrome or Chromium (`pip install playwright && playwright install chromium`).

## Things to keep in step

- **The six examples appear twice.** The short version plays on the map in the hero (`RUNS` in `src/site.js`); the detailed version is the "At work" section of `src/index.html`. Change both.
- **The legend is a rule, not a decoration.** Orange squares are AI agents, blue circles are people, the ringed dot is a system, the triangle is the brain, a dashed line is a connector. Colour is used for nothing else: buttons and other chrome stay monochrome.
- **Examples are labelled.** Every invented case on the page carries an "Example" tag. Keep the tag when adding one.
- **The description** in `site.json` feeds the search description and the sharing tags.
- **`index` in `site.json`** is `false` until the owner decides to launch: the page then tells search engines not to list it. Set it to `true` to launch; the build then also writes `sitemap.xml`.
- **`url` and `base` in `site.json`** must match where the site is served. The build writes `docs/CNAME` from `url`: that file tells GitHub Pages which domain to serve, so the site leaves its domain if the file goes missing. `base` stays `/`.
- **The domain's DNS records** point to GitHub Pages: four A records for `freequest.ai`, a CNAME record from `www` to `freequest-ai.github.io`, and a TXT record that proves to GitHub who owns the domain. `www.freequest.ai` is the address; `freequest.ai` redirects to it.
- **Every change goes through a push.** Do not edit files on GitHub's web pages, and do not type the domain into the repository's Pages settings: GitHub would add a commit signed with the signed-in account's name and email, and this repository is public.

## The contact form

GitHub Pages serves files only, so the page cannot send anything. The form prepares a message that the visitor sends from their own mail app, and says so. To make it send directly, connect a form service and change `src/site.js` and the privacy page accordingly.
