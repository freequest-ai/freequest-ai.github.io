# Freequest AI website

Source of the Freequest AI website, https://www.freequest.ai/. Static files, served by GitHub Pages from the `docs/` folder of the `main` branch: what is pushed to `main` is online about a minute later.

## What is where

| Path | What it is |
| --- | --- |
| `site.json` | The values used across the site: brand name, legal name, contact email, address of the site, whether search engines may index it, and the addresses that must stay alive (`keep`). |
| `src/pages/` | One file per page, at the same place as its address: `src/pages/platform/memory.html` is `/platform/memory/`. Each starts with a header (see below). |
| `src/layout.html` | What every page shares: the head, the header, the footer, the call to action. |
| `src/nav.json` | The menus at the top. The footer is built from the same file. |
| `src/data/` | Content used on several pages: `usecases.json` (the 24 examples), `functions.json` (the six function pages), `connectors.json` (software whose vendor publishes an MCP server, with sources), `glossary.json`, `questions.json`. |
| `src/assets/site.css`, `src/assets/pages.css` | The design: colours, type, layout. The first lines of `site.css` state the design rules. `pages.css` holds what the inner pages add. |
| `src/assets/site.js` | The behaviour: the living map on the home page, the page scenes, tabs, steppers, filters, glossary search, the self-check, the ask example, the approval example, the menus, the contact form. |
| `src/assets/fonts/` | The two typefaces, Instrument Sans and Geist Mono, with their licences (SIL Open Font License 1.1). |
| `src/og.html` | Template of the picture shown when the site is shared (1200 × 630). |
| `src/favicon.svg` | The mark. The PNG icons and `og.png` next to it are generated. |
| `docs/` | The built site, as GitHub Pages serves it. Do not edit by hand: it is overwritten by the build. |
| `tools/build.py` | Builds `docs/` (the site) and `preview/` (a private review copy, not committed). |
| `tools/make_assets.py` | Rebuilds the icons and the sharing picture. |
| `tools/check.py` | Checks to run before publishing. |

Every page loads the same two files, `assets/site.css` and `assets/site.js`, and the fonts, all from this site. Nothing is loaded from another server.

## Writing a page

A page starts with a header in a comment, then its content:

```html
<!--{"path": "/platform/memory/", "title": "Memory: what your company knows", "crumb": "Memory", "crumbs": [["Platform", "/platform/"]],
     "section": "platform", "card": "Memory", "summary": "One line for the cards that point to this page.", "description": "For search engines and sharing."}-->
```

| Header field | What it does |
| --- | --- |
| `path` | The page's address. A new page gets a new address; an address that has been online never changes. |
| `title`, `head_title` | The page's name. The browser tab shows `title` followed by the brand, or `head_title` when it is given. |
| `description` | The text search engines and shared links show. |
| `crumb`, `crumbs` | The breadcrumb: the page's short name, and the pages above it. |
| `section` | Which menu item is marked as current. |
| `card`, `summary`, `kind` | What a card pointing to this page shows. |
| `type`, `order`, `updated` | For guides: `"type": "guide"` lists the page on the Resources page, in `order`. |
| `cta` | `false` hides the call to action at the bottom. |
| `bare` | `true` leaves out the header and footer (the 404 page). |
| `body_class` | A class on the page's body (the home page uses it). |

Write links from the root of the site (`/platform/memory/`, `/contact/`): the build turns them into links that work on the site and in the review copy.

In the content, `{{brand}}`, `{{brandFull}}`, `{{legal}}` and `{{email}}` are filled from `site.json`, and these blocks are filled by the build:

| Block | What it puts in the page |
| --- | --- |
| `<!--@crumbs-->` | The breadcrumb. |
| `<!--@usecases fn="sales"-->`, `<!--@usecases ids="renewal-quote,late-order"-->` | Use cases in full, with their run step by step. |
| `<!--@library-->` | The filterable use case library. |
| `<!--@function id="finance"-->`, `<!--@functions-->`, `<!--@skills-->` | A whole function page; the cards of the six functions; the table of example skills. |
| `<!--@connectors-->` | The table of software whose vendor publishes an MCP server. |
| `<!--@questions set="home"-->`, `<!--@questions ids="cost,how-long"-->`, `<!--@questions all="yes"-->` | Questions and answers. |
| `<!--@glossary-->` | The glossary with its search. |
| `<!--@cards items="/pricing/,/method/" cols="3"-->` | Cards pointing to pages. |
| `<!--@guides-->`, `<!--@toc-->`, `<!--@readtime-->` | The list of guides; a guide's table of contents (from its `<h2 id>`); its reading time. |
| `<!--@count what="usecases"-->` | How many use cases, connectors, glossary terms or questions there are. |

## Changing the site

1. Edit the files in `src/` (or `site.json`).
2. If the brand name, the headline or the mark changed: `python3 tools/make_assets.py`.
3. Build: `python3 tools/build.py`.
4. Check: `python3 tools/check.py`. It must end with "ready to publish".
5. Commit and push to `main`.

The tools need Python 3 with Playwright and a Chrome or Chromium (`pip install playwright && playwright install chromium`).

## Things to keep in step

- **The six home examples appear twice.** The short version plays on the map in the hero (`RUNS` in `src/assets/site.js`); the detailed version is the "At work" section of `src/pages/index.html`. Change both.
- **Use cases live in one place.** `src/data/usecases.json` feeds the function pages, the library and the counts. Every one is an invented example and carries the "Example" tag.
- **Named software is checked at the source.** `src/data/connectors.json` names only software whose vendor publishes its own MCP server, with the vendor's own page as source and the date it was checked. Names appear as text, never as logos, with the trademark note. Check the statuses again before relying on them: they change.
- **Questions live in one place.** `src/data/questions.json`; the home page shows the ten listed in `home`, the Questions page shows them all.
- **The legend is a rule, not a decoration.** Orange squares are AI agents, blue circles are people, the ringed dot is a system, the triangle is the brain, a dashed line is a connector. Colour is used for nothing else: buttons and other chrome stay monochrome.
- **Examples are labelled.** Every invented case carries an "Example" tag. Keep the tag when adding one.
- **The description** in `site.json` feeds the home page's search description and sharing tags; each page has its own in its header.
- **`index` in `site.json`** is `false` until the owner decides to launch: every page then tells search engines not to list it. Set it to `true` to launch; the build then also writes `sitemap.xml`.
- **`url` in `site.json`** must match where the site is served. The build writes `docs/CNAME` from it: that file tells GitHub Pages which domain to serve, so the site leaves its domain if the file goes missing.
- **`keep` in `site.json`** lists every address that has been online. GitHub Pages cannot redirect, so these addresses must keep working; the check fails if one is missing. Add a page's address once it has been online.
- **The domain's DNS records** point to GitHub Pages: four A records for `freequest.ai`, a CNAME record from `www` to `freequest-ai.github.io`, and a TXT record that proves to GitHub who owns the domain. `www.freequest.ai` is the address; `freequest.ai` redirects to it.
- **Every change goes through a push.** Do not edit files on GitHub's web pages, and do not type the domain into the repository's Pages settings: GitHub would add a commit signed with the signed-in account's name and email, and this repository is public.

## The contact form

GitHub Pages serves files only, so the pages cannot send anything. The form, on the home page and on the Contact page, prepares a message that the visitor sends from their own mail app, and says so. To make it send directly, connect a form service and change `src/assets/site.js` and the privacy page accordingly.
