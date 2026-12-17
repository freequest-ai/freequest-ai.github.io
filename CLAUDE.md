# Working on this repository

This is the source of the Freequest AI website. Read `README.md` first: it says what is where and how a change goes online.

## Rules for any change

- **A push to `main` publishes.** Ask the site's owner for a go-ahead in the chat before each push, and say what changed.
- **This repository is public.** Nothing confidential, no drafts, no keys.
- **Every change goes through a push.** Nothing is edited on GitHub's web pages, and the domain is never typed into the repository's Pages settings: GitHub would add a commit under the signed-in account's own name and email. The domain comes from `url` in `site.json`.
- **No person and no other company is named.** The site presents Freequest AI only: no founder, no team member, no client, no sister brand, in the pages, in this repository's files or in commit messages. One exception, agreed with the owner: software whose vendor publishes its own MCP server may be named on the Connectors page and the function pages, in text only (no logos), each with the vendor's own page as source and the date it was checked; the guides may name the body that governs an open standard.
- **No invented proof.** No customer names or logos, no testimonials, no figures of results, no certifications, no free-trial or sign-in buttons, unless the owner supplies real ones. Freequest is sold as an engagement and shown as a system: the page says which is which (see the first question of the Questions section).
- **Examples stay labelled.** Every invented case carries an "Example" tag.
- **Keep the owner's wording.** Propose rewording; do not reword on your own. The page is in US English.
- **Build and check before pushing.** `python3 tools/build.py`, then `python3 tools/check.py` must end with "ready to publish".
- **Keep in step** what `README.md` lists.
- **Addresses stay alive.** GitHub Pages cannot redirect one page address to another, so a page that has been online keeps its address.
