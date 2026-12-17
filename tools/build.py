#!/usr/bin/env python3
"""Build the site: src/ -> docs/ (what GitHub Pages serves) and preview/ (the private review copy).

Every page in src/pages/ is a fragment: a JSON header in its first comment, then the page's content.
The build wraps each page in src/layout.html with the shared menu, call to action and footer, fills
the {{tokens}} from site.json, renders the data blocks written as <!--@name key="value"--> from
src/data/, turns the root links written in the pages (/platform/memory/) into relative links, and
writes the shared styles, script and fonts once into assets/.
Run from the repository root:  python3 tools/build.py
"""
import base64, datetime, hashlib, html, json, pathlib, posixpath, re, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC, DOCS, PREVIEW = ROOT / "src", ROOT / "docs", ROOT / "preview"
cfg = json.loads((ROOT / "site.json").read_text(encoding="utf-8"))
NAV = json.loads((SRC / "nav.json").read_text(encoding="utf-8"))
DATA = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((SRC / "data").glob("*.json"))}
UC = DATA["usecases"]
FN = {f["id"]: f["label"] for f in UC["functions"]}
IND = {i["id"]: i["label"] for i in UC["industries"]}
LANES = UC["lanes"]
ROW = {"person": 1, "brain": 2, "agent": 3, "sys": 4}
esc = lambda s: html.escape(str(s), quote=True)
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
MARK = ('<svg class="brand__mark" viewBox="0 0 32 32" width="%d" height="%d" aria-hidden="true"><g fill="none" stroke="currentColor" '
        'stroke-width="1.7" transform="rotate(-18 16 16)"><ellipse cx="16" cy="16" rx="13.6" ry="12.4"/><ellipse cx="17.3" cy="15.2" rx="8.7" '
        'ry="7.6"/><ellipse cx="18.5" cy="14.5" rx="4.1" ry="3.3"/></g><circle cx="18.2" cy="13.7" r="1.6" fill="currentColor"/></svg>')

# ---------- fonts ----------
FONT_FILES = (("Instrument Sans", "InstrumentSans-latin.woff2", "font-weight:400 700;font-stretch:75% 100%;"),
              ("Geist Mono", "GeistMono-latin.woff2", "font-weight:100 900;"))
FONT_NOTE = ("/* Typefaces: Instrument Sans (c) 2022 The Instrument Sans Project Authors, and Geist Mono (c) 2024 The Geist Project Authors. "
             "Both under the SIL Open Font License 1.1, https://openfontlicense.org */\n")
def font_css(inline=False):
    """@font-face rules: pointing to assets/fonts/ for the site, or as data: URIs for the sharing picture."""
    out = []
    for family, file, extra in FONT_FILES:
        src = ("data:font/woff2;base64," + base64.b64encode((SRC / "assets" / "fonts" / file).read_bytes()).decode()) if inline else "fonts/" + file
        out.append('@font-face{font-family:"%s";font-style:normal;font-display:block;%ssrc:url(%s) format("woff2")}' % (family, extra, src))
    return FONT_NOTE + "\n".join(out) + "\n"

def fill(text, extra=None):
    values = dict(cfg); values.update(extra or {})
    def sub(m):
        key = m.group(1)
        if key not in values: raise SystemExit("unknown token {{%s}}" % key)
        return esc(values[key])
    return re.sub(r"\{\{(\w+)\}\}", sub, text)

# ---------- pages ----------
def load_pages():
    pages = []
    for f in sorted((SRC / "pages").rglob("*.html")):
        text = f.read_text(encoding="utf-8")
        m = re.match(r"\s*<!--\s*(\{.*?\})\s*-->", text, re.S)
        if not m: raise SystemExit("%s: the page must start with its JSON header in a comment" % f.relative_to(ROOT))
        meta = json.loads(m.group(1))
        meta.update(body=text[m.end():], src=f)
        pages.append(meta)
    paths = [p["path"] for p in pages]
    dup = {x for x in paths if paths.count(x) > 1}
    if dup: raise SystemExit("two pages share an address: %s" % ", ".join(sorted(dup)))
    return pages

PAGES = load_pages()
BY_PATH = {p["path"]: p for p in PAGES}

def out_name(path):
    return path.lstrip("/") + "index.html" if path.endswith("/") else path.lstrip("/")

def page_dir(path):
    return path if path.endswith("/") else posixpath.dirname(path).rstrip("/") + "/"

def rel(target, base, preview):
    path, hashmark, frag = target.partition("#")
    path, qmark, query = path.partition("?")
    if preview and path.endswith("/"): path += "index.html"
    r = posixpath.relpath(path, base) if path != base else "."
    if path.endswith("/"): r = (r + "/") if r != "." else "./"
    if r == ".": r = "./"
    return r + (qmark + query if not preview else "") + (hashmark + frag)

ROOT_LINK = re.compile(r'(\s(?:href|src|action|data-href)=")(/(?!/)[^"]*)(")')
def relink(doc, path, preview):
    base = page_dir(path)
    return ROOT_LINK.sub(lambda m: m.group(1) + rel(m.group(2), base, preview) + m.group(3), doc)

# ---------- data blocks ----------
def tag(t): return '<span class="tag">%s</span>' % esc(t)
CTL = ('<div class="ctl"><button type="button" class="ctl__b" data-act="prev">Back</button>'
       '<button type="button" class="ctl__b" data-act="play" aria-pressed="false">Play</button>'
       '<button type="button" class="ctl__b" data-act="next">Next</button></div>')

def lanes(u):
    labels = "".join('<p class="lanes__lab" style="grid-row:%d"><i class="sy sy--%s" aria-hidden="true"></i>%s</p>' % (ROW[k], k, esc(LANES[k])) for k in ("person", "brain", "agent", "sys"))
    steps = "".join('<li class="st ln ln--%s" style="grid-column:%d;grid-row:%d"><span class="ln__n" aria-hidden="true">%d</span>'
                    '<span class="ln__lane">%s</span><span class="ln__t">%s</span></li>' % (k, i + 2, ROW[k], i + 1, esc(LANES[k]), esc(t))
                    for i, (k, t) in enumerate(u["run"]))
    return ('<div class="lanes" data-stepper style="--n:%d"><div class="lanes__bar"><p class="lanes__title">The run, step by step</p>%s</div>'
            '<div class="lanes__grid">%s<ol class="lanes__steps">%s</ol></div><p class="sr-only" aria-live="polite" data-status></p></div>') % (len(u["run"]), CTL, labels, steps)

def facts(u):
    li = lambda xs: "".join("<li>%s</li>" % esc(x) for x in xs)
    return ('<dl class="uc__facts"><div><dt>The brain reads</dt><dd><ul class="src">%s</ul></dd></div>'
            '<div><dt>An agent runs <code>%s</code></dt><dd><ul class="out">%s</ul></dd></div>'
            '<div><dt>People sign</dt><dd>%s</dd></div><div><dt>Written back</dt><dd>%s</dd></div>'
            '<div><dt>What we measure</dt><dd><ul class="tick">%s</ul></dd></div></dl>') % (li(u["reads"]), esc(u["skill"]), li(u["produces"]), esc(u["signs"]), esc(u["writes"]), li(u["measure"]))

def fits(u):
    return "Every industry" if len(u["industries"]) == len(IND) else ", ".join(IND[i] for i in u["industries"])

def ask(u):
    return '<p class="uc__ask"><span class="uc__who"><i class="sy sy--person" aria-hidden="true"></i>%s asks</span><q>%s</q></p>' % (esc(u["who"]), esc(u["ask"]))

def uc_full(u, level=3):
    return ('<article class="uc" id="uc-%s"><div class="uc__head"><p class="uc__meta">%s<span class="uc__fits">%s</span></p><h%d class="uc__title">%s</h%d>%s</div>'
            '%s%s</article>') % (u["id"], tag("Example"), esc(fits(u)), level, esc(u["title"]), level, ask(u), lanes(u), facts(u))

def uc_compact(u):
    return ('<article class="ucs" id="uc-%s" data-fn="%s" data-ind="%s"><p class="uc__meta">%s<a class="uc__fn" href="/solutions/%s/">%s</a></p>'
            '<h3 class="ucs__title">%s</h3>%s<p class="uc__fits">Fits: %s</p><details class="ucs__more"><summary>See the run</summary>%s%s</details></article>') % (
        u["id"], u["fn"], " ".join(u["industries"]), tag("Example"), u["fn"], esc(FN[u["fn"]]), esc(u["title"]), ask(u), esc(fits(u)), lanes(u), facts(u))

def r_usecases(page, fn="", ids="", level="3"):
    items = [u for u in UC["items"] if (not fn or u["fn"] == fn) and (not ids or u["id"] in ids.split(","))]
    if ids: items.sort(key=lambda u: ids.split(",").index(u["id"]))
    return '<div class="ucl">%s</div>' % "".join(uc_full(u, int(level)) for u in items)

def chips(group, label, options):
    b = '<button type="button" class="chip" data-f="%s" data-v="" aria-pressed="true">All</button>' % group
    b += "".join('<button type="button" class="chip" data-f="%s" data-v="%s" aria-pressed="false">%s</button>' % (group, k, esc(v)) for k, v in options)
    return '<div class="filters__row" role="group" aria-label="%s"><p class="filters__k">%s</p><div class="chips">%s</div></div>' % (esc(label), esc(label), b)

def r_library(page):
    head = ('<div class="filters" data-filter="#uc-list" data-items=".ucs">%s%s<p class="filters__count" aria-live="polite"><b data-count>%d</b> <span data-noun>examples</span></p></div>' % (
        chips("fn", "Function", [(f["id"], f["label"]) for f in UC["functions"]]), chips("ind", "Industry", [(i["id"], i["label"]) for i in UC["industries"]]), len(UC["items"])))
    return head + '<div class="ucs-grid" id="uc-list">%s</div><p class="filters__empty" hidden>No example for this combination yet. <a href="/contact/">Tell us about your case.</a></p>' % "".join(uc_compact(u) for u in UC["items"])

def r_count(page, what="usecases"):
    return str({"usecases": len(UC["items"]), "connectors": len(DATA["connectors"]["items"]), "glossary": len(DATA["glossary"]), "questions": len(DATA["questions"]["items"])}[what])

def r_connectors(page):
    C = DATA["connectors"]
    cats = {c["id"]: c["label"] for c in C["categories"]}
    rows = "".join(('<tr id="c-%s" data-cat="%s"><th scope="row">%s<span class="tbl__sub">%s</span></th><td data-l="What the vendor publishes">%s</td>'
                    '<td data-l="Status, as published">%s</td><td data-l="Source"><a href="%s" rel="noopener">%s</a></td></tr>') % (
                        slug(i["name"]), i["cat"], esc(i["name"]), esc(cats[i["cat"]]), esc(i["what"]), esc(i["status"]), esc(i["src"]), esc(i["site"]))
                   for i in C["items"])
    filt = '<div class="filters filters--one" data-filter="#conn-table tbody" data-items="tr">%s<p class="filters__count" aria-live="polite"><b data-count>%d</b> <span data-noun>systems</span></p></div>' % (
        chips("cat", "Category", [(c["id"], c["label"]) for c in C["categories"]]), len(C["items"]))
    return (filt + '<div class="tbl-wrap"><table class="tbl tbl--conn tbl--stack" id="conn-table"><caption class="sr-only">Systems whose vendor publishes an MCP server</caption>'
            '<thead><tr><th scope="col">System</th><th scope="col">What the vendor publishes</th><th scope="col">Status, as published</th><th scope="col">Source</th></tr></thead>'
            '<tbody>%s</tbody></table></div><p class="note">Checked on %s, on each vendor&rsquo;s own pages. Status changes over time: we check again before each engagement. '
            'Product names are trademarks of their owners, and listing a product does not mean its owner endorses {{brandFull}}.</p>') % (rows, esc(C["checked"]))

def r_glossary(page):
    G = sorted(DATA["glossary"], key=lambda g: g["term"].lower())
    ids = {g["term"]: slug(g["term"]) for g in G}
    first = {}
    for g in G: first.setdefault(g["term"][0].upper(), ids[g["term"]])
    az = "".join(('<a href="#%s">%s</a>' % (first[L], L)) if L in first else '<span aria-hidden="true">%s</span>' % L for L in "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    items = []
    for g in G:
        see = ", ".join('<a href="#%s">%s</a>' % (ids[s], esc(s)) for s in g["see"] if s in ids)
        items.append('<div class="gl__item" id="%s" data-text="%s"><dt>%s</dt><dd><p>%s</p>%s</dd></div>' % (
            ids[g["term"]], esc((g["term"] + " " + g["def"]).lower()), esc(g["term"]), esc(g["def"]), ('<p class="gl__see">See also: %s</p>' % see) if see else ""))
    return ('<div class="gl-tools"><label class="gl-tools__l" for="gl-q">Find a term</label><input id="gl-q" type="search" autocomplete="off" spellcheck="false">'
            '<p class="gl-tools__n" aria-live="polite"><b data-count>%d</b> terms</p></div><nav class="az" aria-label="Terms by letter">%s</nav><dl class="gl" id="gl-list">%s</dl>'
            '<p class="filters__empty" id="gl-empty" hidden>No term matches. <a href="/contact/">Ask us.</a></p>') % (len(G), az, "".join(items))

def qa(item):
    return '<details id="q-%s"><summary>%s</summary><p>%s</p></details>' % (item["id"], esc(item["q"]), esc(item["a"]))

def r_questions(page, set="", all="", ids=""):
    Q = DATA["questions"]
    by = {i["id"]: i for i in Q["items"]}
    if set == "home": return '<div class="faq">%s</div>' % "".join(qa(by[i]) for i in Q["home"])
    if ids: return '<div class="faq">%s</div>' % "".join(qa(by[i.strip()]) for i in ids.split(","))
    nav = '<nav class="qnav" aria-label="Topics"><ul>%s</ul></nav>' % "".join('<li><a href="#%s">%s</a></li>' % (g["id"], esc(g["label"])) for g in Q["groups"])
    groups = "".join('<section class="qgroup" id="%s" aria-labelledby="h-%s"><h2 class="qgroup__h" id="h-%s">%s</h2><div class="faq">%s</div></section>' % (
        g["id"], g["id"], g["id"], esc(g["label"]), "".join(qa(i) for i in Q["items"] if i["group"] == g["id"])) for g in Q["groups"])
    return '<div class="split split--q"><div class="split__head">%s</div><div>%s</div></div>' % (nav, groups)

def card(path, extra_class=""):
    p = BY_PATH.get(path)
    if not p: raise SystemExit("a card points to a page that does not exist: %s" % path)
    kind = p.get("kind", "")
    return '<li class="card%s"><a href="%s">%s<b>%s</b><span>%s</span></a></li>' % (
        extra_class, path, ('<span class="card__kind">%s</span>' % esc(kind)) if kind else "", esc(p.get("card", p["title"])), esc(p.get("summary", p["description"])))

def r_cards(page, items="", cols=""):
    return '<ul class="cards%s">%s</ul>' % ((" cards--%s" % cols) if cols else "", "".join(card(x.strip()) for x in items.split(",") if x.strip()))

def r_guides(page):
    gs = sorted((p for p in PAGES if p.get("type") == "guide"), key=lambda p: p.get("order", 99))
    return '<ul class="cards cards--guides">%s</ul>' % "".join(
        '<li class="card card--guide"><a href="%s"><span class="card__kind">Guide, %s</span><b>%s</b><span>%s</span></a></li>' % (
            p["path"], readtime(p), esc(p.get("card", p["title"])), esc(p.get("summary", p["description"]))) for p in gs)

def words(body):
    return len(re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->", " ", body, flags=re.S)).split())

def readtime(page):
    return "%d min read" % max(2, round(words(page["body"]) / 220))

def r_readtime(page): return readtime(page)

def r_toc(page):
    hs = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', page["body"], re.S)
    return '<nav class="toc" aria-label="On this page"><p class="toc__h">On this page</p><ol>%s</ol></nav>' % "".join('<li><a href="#%s">%s</a></li>' % (i, t) for i, t in hs)

def r_crumbs(page):
    lis = "".join('<li><a href="%s">%s</a></li>' % (h, esc(l)) for l, h in page.get("crumbs", []))
    return '<nav class="crumbs" aria-label="Breadcrumb"><ol><li><a href="/">Home</a></li>%s<li aria-current="page">%s</li></ol></nav>' % (lis, esc(page.get("crumb", page["title"])))

def r_function(page, id=""):
    F, label = DATA["functions"][id], FN[id]
    uses = [u for u in UC["items"] if u["fn"] == id]
    pains = "".join("<li><h3>%s</h3><p>%s</p></li>" % (esc(a), esc(b)) for a, b in F["pains"])
    skills = "".join('<li><h3><code>%s</code></h3><p>%s</p></li>' % (esc(a), esc(b)) for a, b in F["skills"])
    vendors = ", ".join('<a href="/platform/connectors/#c-%s">%s</a>' % (slug(v), esc(v)) for v in F["vendors"])
    return ('<section class="ph" aria-labelledby="h1"><div class="wrap ph__in"><div class="ph__text">%s<h1 class="d1 d1--page" id="h1">%s</h1><p class="lede">%s</p>'
            '<div class="ph__cta"><a class="btn btn--solid btn--lg" href="/contact/">Talk to us</a><a class="btn btn--line btn--lg" href="#cases">See the %d examples</a></div></div>'
            '<figure class="ph__fig" aria-hidden="true"><canvas class="scene" data-kind="chain" data-nodes="%s" data-seed="%d"></canvas></figure></div></section>'
            '<section class="sheet" aria-labelledby="h-pains"><div class="wrap"><h2 class="d2 d2--wide" id="h-pains">Where the time goes today.</h2><ul class="why">%s</ul></div></section>'
            '<section class="sheet sheet--plate" id="cases" aria-labelledby="h-cases"><div class="wrap"><div class="head"><h2 class="d2" id="h-cases">What the brain does in %s.</h2>'
            '<p class="head__lede">Each example runs the same loop: someone asks, the brain reads, an agent produces, a person signs. Press Play, or step through each run.</p></div>%s</div></section>'
            '<section class="sheet" aria-labelledby="h-skills"><div class="wrap split"><div class="split__head"><h2 class="d2" id="h-skills">Skills written for %s.</h2>'
            '<p class="head__lede">Each skill is a procedure your people write with us and test on past cases. These are examples; yours are built from how your teams work.</p>'
            '<p class="tag">Examples</p></div><ul class="rows rows--skills">%s</ul></div></section>'
            '<section class="sheet sheet--plate" aria-labelledby="h-sys"><div class="wrap split"><div class="split__head"><h2 class="d2" id="h-sys">The systems it reads.</h2></div>'
            '<div class="sysbox"><p class="sysbox__main">%s</p><p class="sysbox__v">Among the systems whose vendor publishes an MCP server: %s. Where a system has none, {{brand}} builds the connector.</p>'
            '<p><a class="btn btn--line" href="/platform/connectors/">How connectors work</a></p></div></div></section>'
            '<section class="sheet" aria-labelledby="h-rel"><div class="wrap"><h2 class="d2" id="h-rel">Read next.</h2>%s</div></section>') % (
        r_crumbs(page), esc(F["h1"]), esc(F["lede"]), len(uses), esc(F["scene"]), sum(map(ord, id)) % 97, pains, esc(label.lower()),
        "".join('<div class="ucl__item">%s</div>' % uc_full(u, 3) for u in uses), esc(label.lower()), skills, esc(F["systems"]), vendors,
        r_cards(page, ",".join(F["guides"] + ["/use-cases/"]), "3"))

def r_functions(page):
    items = []
    for f in UC["functions"]:
        F = DATA["functions"][f["id"]]
        n = sum(1 for u in UC["items"] if u["fn"] == f["id"])
        items.append('<li class="card card--fn"><a href="/solutions/%s/"><span class="card__kind">%d examples</span><b>%s</b><span>%s</span><span class="card__skills">%s</span></a></li>' % (
            f["id"], n, esc(f["label"]), esc(F["lede"]), " ".join("<code>%s</code>" % esc(s[0]) for s in F["skills"][:3])))
    return '<ul class="cards cards--3">%s</ul>' % "".join(items)

def r_skills(page):
    rows = "".join('<tr><th scope="row"><code>%s</code></th><td data-l="Function"><a href="/solutions/%s/">%s</a></td><td data-l="What it does">%s</td></tr>' % (
        esc(s[0]), f["id"], esc(f["label"]), esc(s[1])) for f in UC["functions"] for s in DATA["functions"][f["id"]]["skills"])
    return ('<div class="tbl-wrap"><table class="tbl tbl--stack"><caption class="sr-only">Example skills by function</caption><thead><tr><th scope="col">Skill</th>'
            '<th scope="col">Function</th><th scope="col">What it does</th></tr></thead><tbody>%s</tbody></table></div>') % rows

RENDER = {"skills": r_skills, "usecases": r_usecases, "library": r_library, "count": r_count, "connectors": r_connectors, "glossary": r_glossary, "questions": r_questions,
          "cards": r_cards, "guides": r_guides, "readtime": r_readtime, "toc": r_toc, "crumbs": r_crumbs, "function": r_function, "functions": r_functions}
BLOCK = re.compile(r'<!--@(\w+)((?:\s+\w+="[^"]*")*)\s*-->')
def blocks(page):
    def sub(m):
        fn = RENDER.get(m.group(1))
        if not fn: raise SystemExit("%s: unknown block @%s" % (page["src"].name, m.group(1)))
        return fn(page, **dict(re.findall(r'(\w+)="([^"]*)"', m.group(2))))
    return BLOCK.sub(sub, page["body"])

# ---------- layout ----------
def header(page):
    cur, here = page.get("section", ""), page["path"]
    li = []
    for g in NAV:
        on = " is-current" if g["key"] == cur else ""
        if "items" in g:
            lead = g["lead"]
            links = "".join('<li><a href="%s"%s><b>%s%s</b><span>%s</span></a></li>' % (
                it["href"], ' aria-current="page"' if it["href"] == here else "", ('<i class="sy sy--%s" aria-hidden="true"></i>' % it["sy"]) if it.get("sy") else "",
                esc(it["label"]), esc(it["desc"])) for it in g["items"])
            li.append('<li class="nav__item has-menu%s"><button class="nav__btn" type="button" aria-expanded="false" aria-controls="m-%s">%s</button>'
                      '<div class="mega" id="m-%s"><div class="wrap mega__in"><a class="mega__lead" href="%s"%s><b>%s</b><span>%s</span></a><ul class="mega__list">%s</ul></div></div></li>' % (
                          on, g["key"], esc(g["label"]), g["key"], lead["href"], ' aria-current="page"' if lead["href"] == here else "", esc(lead["label"]), esc(lead["desc"]), links))
        else:
            li.append('<li class="nav__item%s"><a class="nav__link" href="%s"%s>%s</a></li>' % (on, g["href"], ' aria-current="page"' if g["href"] == here else "", esc(g["label"])))
    return ('<header class="top" id="top"><div class="wrap top__in"><a class="brand" href="/" aria-label="{{brandFull}}, home">%s<span class="brand__name">{{brand}}<span class="brand__ai">AI</span></span></a>'
            '<nav class="nav" id="nav" aria-label="Main"><ul class="nav__list">%s</ul><a class="btn btn--solid btn--lg nav__cta" href="/contact/">Talk to us</a></nav>'
            '<a class="btn btn--solid top__cta" href="/contact/">Talk to us</a><button class="menu" id="menu" type="button" aria-expanded="false" aria-controls="nav">Menu</button></div></header>') % (MARK % (30, 30), "".join(li))

def footer():
    cols = []
    for g in NAV:
        if "items" not in g: continue
        links = [(g["lead"]["href"], g["lead"]["label"])] + [(i["href"], i["label"]) for i in g["items"]]
        cols.append('<div class="foot__col"><p class="foot__h">%s</p><ul>%s</ul></div>' % (esc(g["label"]), "".join('<li><a href="%s">%s</a></li>' % (h, esc(l)) for h, l in links)))
    cols.append('<div class="foot__col"><p class="foot__h">Company</p><ul><li><a href="/method/">Method</a></li><li><a href="/pricing/">Pricing</a></li>'
                '<li><a href="/company/">About {{brandFull}}</a></li><li><a href="/contact/">Contact</a></li><li><a href="/privacy.html">Privacy</a></li></ul></div>')
    return ('<footer class="foot"><div class="wrap"><div class="foot__top"><a class="brand" href="/" aria-label="{{brandFull}}, home">%s<span class="brand__name">{{brand}}<span class="brand__ai">AI</span></span></a>'
            '<p class="foot__pitch">The AI brain of your company.</p><a class="btn btn--line" href="/contact/">Talk to us</a></div><div class="foot__cols">%s</div>'
            '<div class="foot__base"><p>{{brandFull}} is a brand of {{legal}}. &copy; {{year}} {{brandFull}}.</p>'
            '<p>Product names are trademarks of their owners. Naming a product does not mean its owner endorses {{brandFull}}.</p>'
            '<p><a href="mailto:{{email}}">{{email}}</a></p></div></div></footer>') % (MARK % (26, 26), "".join(cols))

CTA = ('<section class="cta" aria-labelledby="h-cta"><canvas class="cta__canvas" data-backdrop="31" aria-hidden="true"></canvas><div class="wrap cta__in">'
       '<div><h2 class="d2" id="h-cta">Start with one process.</h2><p class="head__lede">Tell us about a process that costs your teams too much time. A conversation about one real case is the first step.</p></div>'
       '<div class="cta__act"><a class="btn btn--solid btn--lg" href="/contact/">Talk to us</a><a class="btn btn--line btn--lg" href="/use-cases/">See the use cases</a></div></div></section>')

def plain(s): return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()

def structured(page, url):
    org = {"@type": "Organization", "@id": cfg["url"] + "#org", "name": cfg["brandFull"], "url": cfg["url"], "logo": cfg["url"] + "logo.png", "description": cfg["description"]}
    if page["path"] == "/":
        graph = [org, {"@type": "WebSite", "@id": cfg["url"] + "#site", "url": cfg["url"], "name": cfg["brandFull"], "publisher": {"@id": cfg["url"] + "#org"}, "inLanguage": "en"}]
    else:
        trail = [("Home", "/")] + [tuple(c) for c in page.get("crumbs", [])] + [(page.get("crumb", page["title"]), page["path"])]
        graph = [{"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": cfg["url"].rstrip("/") + h} for i, (n, h) in enumerate(trail)]}]
        if page.get("type") == "guide":
            graph.append({"@type": "Article", "headline": page["title"], "description": page["description"], "dateModified": page.get("updated", ""), "inLanguage": "en",
                          "mainEntityOfPage": url, "author": {"@id": cfg["url"] + "#org"}, "publisher": org})
        if page["path"] == "/questions/":
            graph.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": fill(i["q"]), "acceptedAnswer": {"@type": "Answer", "text": fill(i["a"])}} for i in DATA["questions"]["items"]]})
    return '<script type="application/ld+json">%s</script>' % json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")

def head_seo(page):
    url = cfg["url"].rstrip("/") + page["path"]
    index = cfg.get("index") and not page.get("noindex")
    out = ['<meta name="robots" content="%s">' % ("index, follow, max-image-preview:large" if index else "noindex, nofollow")]
    if page["path"] == "/404.html": return out[0]
    out += ['<link rel="canonical" href="%s">' % url, '<meta property="og:type" content="%s">' % ("article" if page.get("type") == "guide" else "website"),
            '<meta property="og:locale" content="en_US">', '<meta property="og:site_name" content="%s">' % esc(cfg["brandFull"]),
            '<meta property="og:title" content="%s">' % esc(page.get("og_title", page["title"])), '<meta property="og:description" content="%s">' % esc(fill(page["description"])),
            '<meta property="og:url" content="%s">' % url, '<meta property="og:image" content="%sog.png">' % cfg["url"], '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">', '<meta property="og:image:alt" content="%s. The AI brain of your company.">' % esc(cfg["brandFull"]),
            '<meta name="twitter:card" content="summary_large_image">', structured(page, url)]
    return "\n".join(out)

PREVIEW_SEARCH = ('<meta name="claude:search" content="Marketing website for Freequest AI, a company that builds and runs an AI brain for other companies. '
                  'About thirty dark pages with menus: platform, solutions by function, a filterable library of example use cases, method, pricing, guides, '
                  'a glossary and questions. Also called the Freequest website or landing pages.">')
PREVIEW_HOT = (SRC / "preview-hot.html").read_text(encoding="utf-8") if (SRC / "preview-hot.html").exists() else ""
LAYOUT = (SRC / "layout.html").read_text(encoding="utf-8")

def render(page, variant, versions):
    body = blocks(page)
    title = page.get("head_title") or ("%s | %s" % (page["title"], cfg["brandFull"]))
    doc = LAYOUT
    for k, v in (("<!--#header-->", "" if page.get("bare") else header(page)), ("<!--#main-->", body),
                 ("<!--#cta-->", "" if page.get("cta") is False or page.get("bare") else CTA), ("<!--#footer-->", "" if page.get("bare") else footer()),
                 ("<!--#head_seo-->", head_seo(page) if variant == "docs" else '<meta name="robots" content="noindex">'),
                 ("<!--#head_preview-->", PREVIEW_SEARCH if variant == "preview" and page["path"] == "/" else ""),
                 ("<!--#body_end-->", PREVIEW_HOT if variant == "preview" and re.search(r"<(input|textarea|select)\b", body) else "")):
        doc = doc.replace(k, v)
    doc = fill(doc, {"page_title": title, "page_description": fill(page["description"]), "body_class": page.get("body_class", ""),
                     "v_css": "" if variant == "preview" else "?v=" + versions["css"], "v_js": "" if variant == "preview" else "?v=" + versions["js"]})
    if variant == "docs" and page["path"] == "/404.html": return doc  # served at any depth: its links stay absolute
    return relink(doc, page["path"], variant == "preview")

def main():
    css = font_css() + (SRC / "assets" / "site.css").read_text(encoding="utf-8") + "\n" + (SRC / "assets" / "pages.css").read_text(encoding="utf-8")
    js = (SRC / "assets" / "site.js").read_text(encoding="utf-8")
    versions = {"css": hashlib.sha1(css.encode()).hexdigest()[:10], "js": hashlib.sha1(js.encode()).hexdigest()[:10]}
    for out, variant in ((DOCS, "docs"), (PREVIEW, "preview")):
        if out.exists(): shutil.rmtree(out)
        (out / "assets" / "fonts").mkdir(parents=True)
        (out / "assets" / "site.css").write_text(css, encoding="utf-8")
        (out / "assets" / "site.js").write_text(js, encoding="utf-8")
        for f in (SRC / "assets" / "fonts").iterdir(): shutil.copy(f, out / "assets" / "fonts" / f.name)
        for asset in ("favicon.svg", "favicon.png", "apple-touch-icon.png", "logo.png", "og.png"):
            if (SRC / asset).exists(): shutil.copy(SRC / asset, out / asset)
        for page in PAGES:
            if variant == "preview" and page["path"] == "/404.html": continue
            target = out / out_name(page["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(page, variant, versions), encoding="utf-8")
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")
    robots = "User-agent: *\nAllow: /\n" + ("Sitemap: %ssitemap.xml\n" % cfg["url"] if cfg.get("index") else "")
    (DOCS / "robots.txt").write_text(robots, encoding="utf-8")
    if cfg.get("index"):
        day = datetime.date.today().isoformat()
        urls = "".join("  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (cfg["url"].rstrip("/") + p["path"], day) for p in PAGES if p["path"] != "/404.html" and not p.get("noindex"))
        (DOCS / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % urls, encoding="utf-8")
    host = re.sub(r"^https?://", "", cfg["url"]).split("/")[0]
    if not host.endswith(".github.io"): (DOCS / "CNAME").write_text(host, encoding="utf-8")  # GitHub Pages serves the domain only while this file names it
    print("built docs/ and preview/: %d pages, %d use cases, styles %d KB, script %d KB" % (len(PAGES), len(UC["items"]), len(css.encode()) // 1024, len(js.encode()) // 1024))

if __name__ == "__main__":
    sys.exit(main())
