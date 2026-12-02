#!/usr/bin/env python3
"""Write one real HTML page per ingredient, in each language.

The atlas is a single page that renders 1,857 entries from JavaScript, so a
search engine receives 8 KB of shell and no ingredients at all. These pages are
the same data with the text actually in the HTML, at a URL of its own:

    i/verjus-rouge/       English
    fr/i/verjus-rouge/    French

Every entry's page shows its story and its kitchen tip openly. An entry in
tools/free-tier.json also shows its latin name, origin and flavour; every other
entry keeps those three rows, and the pairings, in the full version, and a
locked block closes its entry text saying what the full version adds; the
family links follow it. The pairings and
the pairing lab are the full version's on every page. Dish pages are teasers,
and chef pages are facts pages: what each chef changed is paid.

Run:  python3 tools/build-pages.py
"""
import datetime
import hashlib
import html
import json
import pathlib
import re
from collections import defaultdict
import shutil
import sys
import unicodedata
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = "atlas.html"
SOURCES = "tools/sources.txt"
FREE_TIER = "tools/free-tier.json"
SITE = "https://copius.fr"

# The atlas is closed while it is being finished. Flip this to True on the day it
# opens and rebuild: it is the only thing standing between these pages and Google.
INDEXABLE = True

# What Google is asked to index (2 Dec 2026). On 26 Oct copius.fr fell out of the
# rankings site-wide with its ~4,000 templated pages still indexed, and the cut of
# 3 Nov (every paid entry kept) brought no recovery; the bet is fewer pages, each
# one the best answer for its search. In the index, in both languages: the entries
# and dishes in tools/index-keep.json (those people found on Google before the
# drop), the ingredient index, and the pages that are not generated here (home,
# about, legal). Every other generated page stays for readers and members but
# carries noindex and moves to sitemap-noindex.xml: the other entries, paid or
# free, the other dishes, the chef pages and the month pages. A page whose twin is
# out of the index loses its hreflang links, which would point at a page Google
# was told not to index; the keep list holds whole language pairs, so none of its
# pages does. EN_INDEXED False keeps only the French pages.
EN_INDEXED = True
_KEEP = json.loads((ROOT / "tools" / "index-keep.json").read_text())
INDEX_KEEP, DISH_KEEP = set(_KEEP["ids"]), set(_KEEP["dishes"])


def indexed(url):
    if not INDEXABLE:
        return False
    p = url[len(SITE):]
    if p.startswith("/fr/"):
        p = p[3:]
    elif not EN_INDEXED and re.match(r"/(i|season|dish|chef)/", p):
        return False
    m = re.match(r"/i/([^/]+)/$", p)
    if m:
        return m.group(1) in INDEX_KEEP
    m = re.match(r"/(?:dish|plat)/([^/]+)/$", p)
    if m:
        return m.group(1) in DISH_KEEP
    return not re.match(r"/(dish|plat|chef|season|saison)/", p)


ALTERNATE = re.compile(r'\n<link rel="alternate" hreflang="[^"]+" href="([^"]+)">')


def put(folder, doc):
    """Write a generated page with the index rules applied."""
    here = "%s/%s/" % (SITE, folder.relative_to(ROOT).as_posix())
    if not indexed(here):
        assert doc.count('<link rel="canonical"') == 1, here
        doc = doc.replace('<link rel="canonical"', '<meta name="robots" content="%s">\n<link rel="canonical"'
                          % ("noindex" if INDEXABLE else "noindex,nofollow"))
    if not all(indexed(u) for u in ALTERNATE.findall(doc)):
        doc = ALTERNATE.sub("", doc)
    (folder / "index.html").write_text(doc)

# A month page lists only genuinely narrow seasons. Mont d'Or runs September to May
# and the goat cheeses March to October — real seasons, but naming them as "what is
# in season in September" says almost nothing. Three months or fewer is the window
# where the month actually means something.
SEASON_MAX_MONTHS = 3

MONTHS = {
    "en": [None, "January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "fr": [None, "janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"],
}

I18N_FILE = "js/i18n.js"


def load_i18n():
    """Family and flavour labels, per language, from the file the atlas itself
    uses — one copy, so a page never files an ingredient under a name the atlas
    does not. Returns {"en": {"categories": {...}, "flavors": {...}}, "fr": ...}
    and the family order of the filter bar. Country names ride along, keyed by
    their two-letter code, for the chef pages."""
    text = (ROOT / I18N_FILE).read_text()
    out = {}
    for lang in ("en", "fr"):
        m = re.search(r"^  %s: \{(.*?)^  \}" % lang, text, re.S | re.M)
        if not m:
            sys.exit("no %s block in %s — has the atlas moved its strings?" % (lang, I18N_FILE))
        out[lang] = {}
        for key in ("categories", "flavors"):
            blk = re.search(r"\b%s: \{(.*?)\}" % key, m.group(1), re.S)
            if not blk:
                sys.exit("no %s.%s in %s" % (lang, key, I18N_FILE))
            out[lang][key] = dict(re.findall(r'([a-z]+)\s*:\s*"([^"]*)"', blk.group(1)))
        blk = re.search(r"\bcountries: \{(.*?)\}", m.group(1), re.S)
        if not blk:
            sys.exit("no %s.countries in %s" % (lang, I18N_FILE))
        out[lang]["countries"] = dict(re.findall(r'([A-Z]{2})\s*:\s*"([^"]*)"', blk.group(1)))
    order = re.search(r"CAT_ORDER = \[([^\]]*)\]", text)
    if not order:
        sys.exit("no CAT_ORDER in %s" % I18N_FILE)
    return out, re.findall(r'"([a-z]+)"', order.group(1))


I18N, CAT_ORDER, VERSION, FREE = {}, [], 0, set()   # filled by main(); module-level so the templates can read them


def family(cat, lang):
    return I18N[lang]["categories"].get(cat, cat)


def family_order(cats):
    """Families in the order the atlas filter bar shows them; anything the atlas
    does not know goes last, alphabetically."""
    rank = {c: n for n, c in enumerate(CAT_ORDER)}
    return sorted(cats, key=lambda c: (rank.get(c, len(rank)), c))


UI = {
    "en": {"latin": "Latin name", "family": "Family", "origin": "Origin",
           "season": "Season (France)", "flavour": "Flavour", "story": "What it is",
           "tip": "In the kitchen", "price": "Typical price (France)",
           "kin": "Same species", "near": "In season alongside",
           "altImg": "%s, drawn for Copius",
           "allYear": "All year", "back": "Open the atlas", "other": "En français",
           "rare": "Little known", "luxe": "Prestige",
           "tagline": "An illustrated atlas of cooking",
           "tool": "a Nokime tool",
           "index": "All ingredients", "about": "About",
           "index_desc": "%s: all %s ingredients.",
           "count": "%d ingredients · %d families",
           "fixLbl": "Something wrong here, or missing?",
           "fixCta": "Tell us",
           "fixSubj": "Correction — %s",
           "fixBody": "Page: %s\n\nWhat is wrong, or what is missing:\n\n",
           "lockHead": "Full version", "soon": "coming soon",
           "lockGives": "The full version gives %s.",
           "lockLab": "the pairing lab and the plate",
           "lockPairs1": "its pairing, ", "lockPairsN": "its %d pairings, ",
           "sameFam": "In the same family",
           "freePairs1": "Its pairing is in the full version, coming soon (%s).",
           "freePairsN": "Its %d pairings are in the full version, coming soon (%s).",
           "neutral": "%s — %s. Season in France: %s.",
           "kinMore": "+ %d in the full version, coming soon.",
           "legend": "Dashed outline: in the full version, coming soon."},
    "fr": {"latin": "Nom latin", "family": "Famille", "origin": "Origine",
           "season": "Saison", "flavour": "Goût", "story": "Ce que c’est",
           "tip": "En cuisine", "price": "Prix courant",
           "kin": "Même espèce", "near": "De saison en même temps",
           "altImg": "%s, dessiné pour Copius",
           "allYear": "Toute l’année", "back": "Ouvrir l’atlas", "other": "In English",
           "rare": "Méconnu", "luxe": "Prestige",
           "tagline": "Un atlas illustré de la cuisine",
           "tool": "un outil Nokime",
           "index": "Tous les ingrédients", "about": "À propos",
           "index_desc": "%s\u00a0: les %s ingrédients.",
           "count": "%d ingrédients · %d familles",
           "fixLbl": "Une erreur ici, ou un oubli\u202f?",
           "fixCta": "Dites-le nous",
           "fixSubj": "Correction — %s",
           "fixBody": "Page\u00a0: %s\n\nCe qui ne va pas, ou ce qui manque\u00a0:\n\n",
           "lockHead": "Version complète", "soon": "bientôt disponible",
           "lockGives": "La version complète donne %s.",
           "lockLab": "le labo d’accords et l’assiette",
           "lockPairs1": "son accord, ", "lockPairsN": "ses %d accords, ",
           "sameFam": "Dans la même famille",
           "freePairs1": "Son accord est dans la version complète, bientôt disponible (%s).",
           "freePairsN": "Ses %d accords sont dans la version complète, bientôt disponible (%s).",
           "neutral": "%s — %s. Saison en France\u00a0: %s.",
           "kinMore": "+ %d dans la version complète, bientôt disponible.",
           "legend": "Contour pointillé\u00a0: version complète, bientôt disponible."},
}

# The full version's price, one home for both languages. A no-break space holds
# each amount to its € sign: a line must not end on a bare "3".
PRICE = {"en": "€5.90 a month or €49 a year", "fr": "5,90\u00a0€ par mois ou 49\u00a0€ par an"}


def payments_live():
    """Whether sales are open: the one switch is PAYMENTS_LIVE in js/app.js, so
    these pages can never say « bientôt disponible » while the atlas sells."""
    return re.search(r"^\s*var PAYMENTS_LIVE = true;", (ROOT / "js" / "app.js").read_text(encoding="utf-8"), re.M) is not None


LIVE = payments_live()

# What the "coming soon" wording becomes once sales are open (rebuilt by bump.sh).
LIVE_UI = {
    "en": {"order": "Order",
           "freePairs1": "Its pairing is in the full version (%s).",
           "freePairsN": "Its %d pairings are in the full version (%s).",
           "kinMore": "+ %d in the full version.",
           "legend": "Dashed outline: in the full version."},
    "fr": {"order": "Commander",
           "freePairs1": "Son accord est dans la version complète (%s).",
           "freePairsN": "Ses %d accords sont dans la version complète (%s).",
           "kinMore": "+ %d dans la version complète.",
           "legend": "Contour pointillé\u00a0: version complète."},
}
LIVE_DISH_UI = {
    "en": {"idxLede": "%d plates that moved cooking, or that a cook is known for, and what is in each one. Why each combination works is in the full version."},
    "fr": {"idxLede": "%d assiettes qui ont déplacé la cuisine, ou pour lesquelles un cuisinier est connu, et ce qu\u2019il y a dans chacune. Ce qui fait tenir chaque accord est dans la version complète."},
}
if LIVE:
    for _l in UI:
        UI[_l].update(LIVE_UI[_l])


def locked_block(gives, lang, up):
    """The box that stands where the paid content is: what the full version adds
    here, its price, and either that it is not on sale yet or the way to order."""
    t = UI[lang]
    if LIVE:
        return ('<div class="locked"><h2>%s</h2><p>%s %s. <a href="%scommande/">%s</a></p></div>'
                % (e(t["lockHead"]), e(t["lockGives"] % gives), e(PRICE[lang]), up, e(t["order"])))
    return ('<div class="locked"><h2>%s <small>%s</small></h2><p>%s %s.</p></div>'
            % (e(t["lockHead"]), e(t["soon"]), e(t["lockGives"] % gives), e(PRICE[lang])))


def unescape(s):
    return re.sub(r"\\+(.)", r"\1", s or "")


def version():
    """The ?v=N the atlas stamps on its assets. page.css carries the same number
    so a cache-first service worker lets a changed stylesheet through on the
    next bump, like every other asset."""
    m = re.search(r"\?v=(\d+)", (ROOT / APP).read_text())
    if not m:
        sys.exit("no ?v= marker in %s — has the asset versioning moved?" % APP)
    return int(m.group(1))


def load():
    """Every entry, with every field the pages need, and the set of free ids.
    Same source of truth as the full atlas: the files tools/sources.txt lists, in
    its order. Only ingredient records match the {id:…,cat:…} head, so the
    chefs, trees, bases and trios in the same list are skipped by the parse."""
    files = [l.strip() for l in (ROOT / SOURCES).read_text().splitlines()
             if l.strip() and not l.strip().startswith("#")]
    if not files:
        sys.exit("no source files listed in %s" % SOURCES)

    rows = []
    for fn in files:
        text = (ROOT / fn).read_text()
        for blk in re.findall(r'^\{id:".*?(?=^\{id:"|\n\s*\]|\Z)', text, re.S | re.M):
            m = re.match(r'\{id:"([a-z0-9-]+)",\s*cat:"([a-z]+)"', blk)
            if not m:
                continue

            def one(pat, default=""):
                x = re.search(pat, blk, re.S)
                return x.group(1) if x else default

            def lst(pat):
                x = re.search(pat, blk, re.S)
                return re.findall(r'"([^"]*)"', x.group(1)) if x else []

            season = re.search(r"season:\[([0-9,\s]*)\]", blk)
            rows.append({
                "id": m.group(1), "cat": m.group(2),
                "rare": "rare:true" in blk, "luxe": "luxe:true" in blk,
                "banned": "banned:true" in blk,
                "pk": one(r'pk:"([^"]*)"'),
                "name": {"en": one(r'name:\{en:"([^"]*)"'),
                         "fr": one(r'name:\{[^}]*fr:"([^"]*)"')},
                "latin": one(r'latin:"([^"]*)"'),
                "origin": {"en": one(r'origin:\{en:"([^"]*)"'),
                           "fr": one(r'origin:\{[^}]*fr:"([^"]*)"')},
                "season": [int(x) for x in season.group(1).split(",") if x.strip()] if season else [],
                "flavor": lst(r"flavor:\[([^\]]*)\]"),
                "story": {"en": unescape(one(r'story:\{en:"((?:[^"\\]|\\.)*)"')),
                          "fr": unescape(one(r'story:\{[^}]*?fr:"((?:[^"\\]|\\.)*)"'))},
                "tip": {"en": unescape(one(r'tip:\{en:"((?:[^"\\]|\\.)*)"')),
                        "fr": unescape(one(r'tip:\{[^}]*?fr:"((?:[^"\\]|\\.)*)"'))},
                "pairs": lst(r"pairs:\[([^\]]*)\]"),
                "svg": one(r"svg:'(.*?)'\s*\}"),
            })

    free = set(json.loads((ROOT / FREE_TIER).read_text())["ids"])
    missing = sorted(free - {i["id"] for i in rows})
    if missing:
        sys.exit("free ids missing from the source data: %s" % ", ".join(missing))
    return rows, free


def correction_link(subject, url, lang):
    """A mailto, deliberately. No account, no moderation queue, and nothing that
    looks abandoned when nobody has written yet. Its text goes out with plain
    spaces: percent-encoded, a no-break space reads %C2%A0, which SPACES in the
    lastmod fingerprint does not see as a space."""
    t = UI[lang]
    href = "mailto:contact@copius.fr?subject=%s&body=%s" % (
        urllib.parse.quote(SPACES.sub(" ", t["fixSubj"] % subject)),
        urllib.parse.quote(SPACES.sub(" ", t["fixBody"] % url)))
    return ('<p class="fix">%s <a href="%s">%s</a></p>'
            % (e(t["fixLbl"]), e(href), e(t["fixCta"])))


def head_extra(title, desc, url, lang):
    """Favicon from real files, not a data: URI — Google needs a crawlable URL to
    show an icon — plus the card that appears when the link is pasted anywhere."""
    return (
        '<link rel="icon" href="/icons/icon.svg?i=2" type="image/svg+xml">\n'
        '<link rel="icon" sizes="192x192" href="/icons/icon-192.png?i=2">\n'
        '<meta property="og:type" content="article">\n'
        '<meta property="og:site_name" content="Copius">\n'
        '<meta property="og:title" content="%s">\n'
        '<meta property="og:description" content="%s">\n'
        '<meta property="og:url" content="%s">\n'
        '<meta property="og:locale" content="%s">\n'
        '<meta property="og:image" content="%s/og/copius.jpg">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        % (title, desc, url, "fr_FR" if lang == "fr" else "en_GB", SITE)
        + THEME_COLOR)


# Browser chrome follows the page: the same value is --bg in the page.css
# constant below, written here rather than read from it because this is
# markup, not stylesheet.
THEME_COLOR = '<meta name="theme-color" content="#F7F6F1">'


def e(s):
    return html.escape(s or "", quote=True)


def json_ld(obj):
    """Structured data is JSON, not HTML: json.dumps escapes it, and the one
    sequence that could end the <script> early is neutralised by hand."""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def season_text(months, lang):
    if not months:
        return UI[lang]["allYear"]
    names = MONTHS[lang]
    # Contiguous runs read as a range; December-to-February has to wrap.
    ms = sorted(months)
    runs, run = [], [ms[0]]
    for a, b in zip(ms, ms[1:]):
        if b == a + 1:
            run.append(b)
        else:
            runs.append(run)
            run = [b]          # a new list, not the old one cleared: appending a
    runs.append(run)           # reference and then emptying it aliases every run
    if len(runs) == 2 and runs[0][0] == 1 and runs[-1][-1] == 12:
        runs = [runs[-1] + runs[0]]                      # a winter season, unwrapped
    out = []
    for r in runs:
        out.append(names[r[0]] if len(r) == 1 else "%s – %s" % (names[r[0]], names[r[-1]]))
    return ", ".join(out)


# loi Evin, CSP art. L3323-4: a page naming an alcoholic drink carries the health
# message. The two exception sets are read out of js/app.js rather than retyped,
# so a bottle added to the cellar is covered in the app and on the page by the
# same edit.
EVIN = {"fr": "L\u2019abus d\u2019alcool est dangereux pour la sant\u00e9. \u00c0 consommer avec mod\u00e9ration.",
        "en": "Alcohol abuse is dangerous for your health. Drink in moderation."}


def _js_id_set(name):
    src = (ROOT / "js" / "app.js").read_text(encoding="utf-8")
    m = re.search(r"var %s = \[(.*?)\];" % name, src, re.S)
    if not m:
        raise SystemExit("build-pages: %s not found in js/app.js" % name)
    return set(re.findall(r'"([a-z0-9-]+)"', m.group(1)))


NOT_A_DRINK = _js_id_set("NOT_A_DRINK")
DRINKS_ELSEWHERE = _js_id_set("DRINKS_ELSEWHERE")


def is_alcohol(i):
    return (i["cat"] == "cellar" and i["id"] not in NOT_A_DRINK) or i["id"] in DRINKS_ELSEWHERE


def page(i, lang, by_id, count, G):
    t, other = UI[lang], ("fr" if lang == "en" else "en")
    name, alt_name = i["name"][lang], i["name"][other]
    fam = family(i["cat"], lang)
    here = "%s/i/%s/" % (SITE, i["id"]) if lang == "en" else "%s/fr/i/%s/" % (SITE, i["id"])
    there = "%s/fr/i/%s/" % (SITE, i["id"]) if lang == "en" else "%s/i/%s/" % (SITE, i["id"])
    up = "../../" if lang == "en" else "../../../"
    paid = i["id"] not in FREE
    n_pairs = len(G["partners"][i["id"]])

    story = i["story"][lang] or i["story"][other]
    tip = i["tip"][lang] or i["tip"][other]
    season = "" if i["banned"] else season_text(i["season"], lang)   # a banned entry has no season to give

    # A paid entry shows its story and its kitchen tip like a free one. Its latin,
    # origin and flavour rows stay in the full version, and so does every line
    # of text built from them. The description is the story's, the free pages'
    # method; the template only stands in for an entry with no story.
    rows = [(t["latin"], "<i>%s</i>" % e(i["latin"])) if i["latin"] and not paid else None,
            (t["family"], e(fam)),
            (t["origin"], e(i["origin"][lang] or i["origin"][other])) if (i["origin"][lang] or i["origin"][other]) and not paid else None,
            (t["season"], e(season)) if season else None,
            (t["flavour"], " · ".join(e(I18N[lang]["flavors"].get(f, f)) for f in i["flavor"])) if i["flavor"] and not paid else None,
            (t["price"], e(i["pk"])) if i["pk"] and not i["banned"] else None]
    facts = "".join("<tr><th>%s</th><td>%s</td></tr>" % (e(k), v)
                    for k, v in filter(None, rows))

    desc = story_desc(story) if story else t["neutral"] % (name, fam, season)
    body = "<h2>%s</h2>\n  <p>%s</p>" % (e(t["story"]), e(story)) if story else ""
    if tip:
        body += "\n\n  <h2>%s</h2><p>%s</p>" % (e(t["tip"]), e(tip))
    if paid:
        # The pairings are counted and named as the full version's, with the lab.
        gives = (t["lockPairs1"] if n_pairs == 1 else t["lockPairsN"] % n_pairs if n_pairs else "") + t["lockLab"]
        body += "\n\n  " + locked_block(gives, lang, up)
    elif n_pairs:
        body += "\n\n  <p class=\"locked\">%s</p>" % e(
            t["freePairs1"] % PRICE[lang] if n_pairs == 1 else t["freePairsN"] % (n_pairs, PRICE[lang]))

    # Both trees put siblings next to each other, so one relative path serves both.
    # Same-species and in-season neighbours are picked from latin and flavour, which
    # a paid page does not show, so only a free page has them. Every page has its
    # family neighbours, picked from the family and the season, which every page shows.
    kin_ids, near_ids, kin_paid = related(i, G) if not paid else ([], [], 0)
    extra = ""
    if kin_ids or kin_paid:
        extra += '<h2>%s</h2>' % e(t["kin"])
        if kin_ids:
            extra += '<p class="pairs">%s</p>' % " ".join(chip(by_id[x], lang, "../") for x in kin_ids)
        if kin_paid:
            extra += '<p class="locked">%s</p>' % e(t["kinMore"] % kin_paid)
    if near_ids:
        extra += '<h2>%s</h2><p class="pairs">%s</p>' % (
            e(t["near"]), " ".join(chip(by_id[x], lang, "../") for x in near_ids))
    shown = set(kin_ids) | set(near_ids)
    fam_ids = [x for x in family_mates(i, G) if x not in shown]
    if fam_ids:
        extra += '<h2>%s</h2><p class="pairs">%s</p>' % (
            e(t["sameFam"]), " ".join(chip(by_id[x], lang, "../") for x in fam_ids))

    marks = "".join(' <span class="mk" title="%s">%s</span>' % (e(t[k]), s)
                    for k, s in (("rare", "✦"), ("luxe", "◆")) if i[k] and not paid)

    # The page is the CreativeWork, the ingredient what it is about: publisher and
    # isPartOf are not properties of a bare Thing. Nokime's and the site's @id are
    # the home page's nodes.
    ld = json_ld({"@context": "https://schema.org", "@type": "WebPage", "name": name, "url": here, "inLanguage": lang,
                  "isPartOf": {"@type": "WebSite", "@id": SITE + "/#site", "name": "Copius", "url": SITE + "/"},
                  "publisher": {"@type": "Organization", "@id": "https://nokime.fr/#org", "name": "Nokime",
                                "url": "https://nokime.fr/"},
                  "about": {"@type": "Thing", "name": name, "alternateName": alt_name, "description": desc}})
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(here)s">
<link rel="alternate" hreflang="%(lang)s" href="%(here)s">
<link rel="alternate" hreflang="%(other)s" href="%(there)s">
<link rel="alternate" hreflang="x-default" href="%(xdef)s">
%(og)s
<link rel="stylesheet" href="%(up)scss/page.css?v=%(v)d">
<script src="%(up)sjs/smooth.js?v=%(v)d" defer></script>
<script type="application/ld+json">%(ld)s</script>
</head>
<body>
<header>
  <a class="home" href="%(up)s">Copius</a>
  <nav><a href="%(there)s">%(otherlbl)s</a> · <a href="%(up)s%(app)s%(hash)s">%(back)s</a><a class="ig-link" href="https://instagram.com/copius.fr" rel="me noopener" target="_blank" aria-label="Copius sur Instagram"><svg class="ig" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.2" cy="6.8" r="1.2" class="ig-dot"/></svg></a></nav>
</header>

<main>
  <figure><img src="%(art)s" alt="%(alt_img)s" width="104" height="104" decoding="async"></figure>
  <h1>%(name)s%(marks)s</h1>
  <p class="alt">%(alt)s</p>

  <table>%(facts)s</table>

  %(body)s
  %(extra)s

  %(fix)s
  %(evin)s
</main>

<footer>
  <a href="%(up)s%(idx)s">%(index)s</a> · <a href="%(up)s%(dishidx)s">%(dishes)s</a> · <a href="%(up)s%(app)s%(hash)s">%(back)s</a> · <a href="%(up)sabout/">%(about)s</a> · %(legal)s<br>
  Copius — %(tagline)s · <a href="https://nokime.fr/">%(tool)s</a> · %(count)s
%(fevin)s</footer>
<script src="%(up)sjs/page.js?v=%(v)d" defer></script>
</body>
</html>
""" % {
        # The other language's name belongs in the title: someone searching
        # "agretti" in France must be able to find the French page, which
        # otherwise never contains the word.
        "title": e(page_title(name, alt_name, fam)),
        "og": head_extra(e(page_title(name, alt_name, fam)), e(desc), here, lang),
        # Versioned like the stylesheets: the service worker is cache-first, so
        # an unversioned drawing would strand a returning visitor on the old one.
        "art": "%simg/%s.svg?v=%d" % (up, i["id"], VERSION),
        "alt_img": e(t["altImg"] % name),
        "lang": lang, "other": other, "name": e(name), "alt": e(alt_name),
        "fam": e(fam), "desc": e(desc), "dishidx": "dish/" if lang == "en" else "fr/plat/",
        "dishes": e(DISH_UI[lang]["idx"]),
        "here": here, "there": there,
        "xdef": "%s/i/%s/" % (SITE, i["id"]),
        "up": up, "app": APP, "v": VERSION, "ld": ld,
        "svg": i["svg"], "marks": marks, "facts": facts,
        "body": body, "extra": extra,
        # A paid id opens the atlas on its locked panel.
        "hash": "#" + i["id"] if paid else "",
        "fix": correction_link(name, here, lang), "about": e(t["about"]),
        "legal": legal_links(up, lang), "fevin": foot_evin(lang),
        "evin": ('<p class="alcohol-warn">%s</p>' % e(EVIN[lang])) if is_alcohol(i) else "",
        "otherlbl": e(t["other"]), "back": e(t["back"]), "index": e(t["index"]), "idx": index_href(lang),
        "tagline": e(t["tagline"]), "tool": e(t["tool"]), "count": e(t["count"] % count),
    }


# The path from anywhere back to that language's own index. It was "i/" for
# both, so every French page's "Tous les ingrédients" resolved to the ENGLISH
# index and /fr/i/ — the sole hub for 1 835 French pages — was linked from
# nothing on the whole site.
# Two link blocks computed from fields the entries already carry. Half the
# atlas sat on a single inbound link — from /i/, a flat page of 1 835 — which
# is a list, not a graph. A third, "Also used with", linked a page to everything
# that pairs with it; it went with the lock, because a reverse pairing is a
# pairing and pairings are the full version's. Every page also names its family
# neighbours (family_mates), because the 25 September lock left 144 of the 499
# free pages and all 1,389 paid ones with no link to another entry.
KIN_MAX = NEAR_MAX = 6
FAMILY_MATES = 3


def chip(r, lang, rel):
    """An entry as a chip: its drawing, then its name, the way the atlas shows
    it — the drawing is how an entry is recognised before the name is read.
    `rel` climbs from the page to the entry pages of its language. A paid entry
    is drawn dashed: its pairings and its lab are the full version's."""
    return ('<a%s href="%s%s/"><svg class="ci" viewBox="0 0 96 96" aria-hidden="true">'
            '<circle cx="48" cy="50" r="42" fill="none"/>%s</svg>%s</a>'
            % (lk(r), rel, r["id"], r["svg"], e(r["name"][lang])))


def lk(r):
    return "" if r["id"] in FREE else ' class="lk"'


# The illustrations were inline <svg>, which Google cannot index: its image
# documentation lists SVG among supported formats but indexes only what an
# <img src> points at, and says outright "Google doesn't index CSS images".
# So 1 835 original drawings were invisible to the one click channel an AI
# answer cannot intercept. Each is now also written as a standalone file.
#
# A file loaded through <img> cannot see the page's stylesheet, so it carries
# its own.
ART_STYLE = (
    "<style>"
    ".s{fill:none;stroke:#585853;stroke-width:3;stroke-linecap:round}"
    ".f1,.f3,.sf{fill:#f1f1f0;stroke:#585853;stroke-width:3;stroke-linejoin:round}"
    ".f2{fill:#e7e7e5;stroke:#585853;stroke-width:3;stroke-linejoin:round}"
    ".dot{fill:#585853}.bg{fill:#F0F1E7}"
    # No animation in these files: a static renderer — Google Images'
    # thumbnailer among them — shows the first frame, and the first frame
    # of a draw-on is an empty circle. The atlas animates its own inline
    # copy instead, where the document is live.
    "</style>")


def art_file(i):
    """One standalone, self-styled copy of the entry's drawing."""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" '
            'width="104" height="104" role="img" aria-label="%s">%s'
            '<circle class="bg" cx="48" cy="50" r="42"/>%s</svg>'
            % (e(i["name"]["en"]), ART_STYLE, i["svg"]))


def genus_of(latin):
    """First word of a real binomial, accents folded. None for anything that is
    not one — 'Halite (NaCl)' and 'Bœuf — cuisse' must not form a family."""
    s = unicodedata.normalize("NFD", latin or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    m = re.match(r"([A-Z][a-z]+)\s+(?:x\s+)?[a-z]", s)
    return m.group(1).lower() if m else None


def link_graph(rows):
    """Everything the link blocks and the locked lines need, computed once for
    the whole build. `partners` is the symmetric pairing graph the full atlas
    builds, counted as tools/build-free.js counts it; only its sizes are used."""
    by_id = {i["id"]: i for i in rows}
    partners, genus, month = defaultdict(set), defaultdict(list), defaultdict(set)
    fam = defaultdict(list)
    for i in rows:
        fam[i["cat"]].append(i)
        for p in i["pairs"]:
            if p in by_id:
                partners[i["id"]].add(p)
                partners[p].add(i["id"])
        g = genus_of(i["latin"])
        if g:
            genus[g].append(i["id"])
        for m in i["season"]:
            month[m].add(i["id"])
    # A family in a ring, ordered by the month its season starts (all-year first), then by id:
    # neighbours in the ring share a family and a season, both public on every page.
    ring = {c: [x["id"] for x in sorted(v, key=lambda x: (min(x["season"]) if x["season"] else 0, x["id"]))]
            for c, v in fam.items()}
    return {"by_id": by_id, "partners": partners, "genus": genus, "month": month, "ring": ring}


def related(i, G):
    """(kin, near, kin_paid) — ids only, deterministic, never the page itself.
    Only free entries are named. A paid genus-mate would give away a paid entry's
    latin, and a paid pick for 'in season alongside', chosen by shared flavours,
    its flavours; paid genus-mates are only counted."""
    by_id = G["by_id"]
    g = genus_of(i["latin"])
    mates = [x for x in G["genus"].get(g, []) if x != i["id"]] if g else []
    kin = sorted(x for x in mates if x in FREE)[:KIN_MAX]
    kin_paid = sum(1 for x in mates if x not in FREE)

    near = []
    flav, months = set(i["flavor"]), set(i["season"])
    if flav and months:
        cand = (set().union(*[G["month"][m] for m in months]) & FREE) - {i["id"]} - set(kin)
        scored = [(len(flav & set(by_id[c]["flavor"])), c) for c in cand]
        near = [c for s, c in sorted(scored, key=lambda x: (-x[0], x[1])) if s >= 2][:NEAR_MAX]
    return kin, near, kin_paid


def story_desc(story):
    """The description: the story whole when it fits in 155 characters, else cut
    at a word (a no-break space counts as a break) and closed with an ellipsis,
    then any quotation the cut left open. Only ASCII blanks collapse, so the
    no-break spaces French typography needs survive."""
    s = re.sub(r"[ \t\n]+", " ", story).strip()
    if len(s) <= 155:
        return s
    cut = s[:155] if s[155].isspace() else re.sub(r"\s\S*$", "", s[:155])
    cut = re.sub(r"[\s,;:—–«“-]+$", "", cut)
    if cut.count("«") > cut.count("»"):
        return cut + "…\u202f»"
    return cut + ("…”" if cut.count("“") > cut.count("”") else "…")


def family_mates(i, G):
    """The FAMILY_MATES entries on each side of this one in its family's ring,
    paid ones included, nearest first. The ring gives every page the same number
    of links in and out, so no page hangs from the index alone, and it reads only
    the family and the season: nothing a paid page keeps back is given away."""
    ring = G["ring"][i["cat"]]
    n, k = len(ring), ring.index(i["id"])
    if n - 1 <= 2 * FAMILY_MATES:
        return [ring[(k + d) % n] for d in range(1, n)]
    out = []
    for d in range(1, FAMILY_MATES + 1):
        out += [ring[(k + d) % n], ring[(k - d) % n]]
    return out


def page_title(name, alt_name, fam):
    # A name may carry a gloss in parentheses — "Kokotxas (gorges de merlu)" —
    # and the other language's name joins the title too, so the two used to
    # nest: "Kokotxas (gorges de merlu) (Kokotxas (hake throat))". The other
    # name is there for its head word alone: drop it when that head is already
    # the name's, and drop its gloss otherwise.
    head = lambda s: s.split(" (")[0].strip()
    if alt_name and head(alt_name).lower() != head(name).lower():
        return "%s (%s) — %s · Copius" % (name, head(alt_name), fam)
    return "%s — %s · Copius" % (name, fam)


# The legal-notice link and the two contract links, worded as the hand pages word them (merci/, commande/): the French
# label is the one the law names, so an English page shows it too, as index.html does.
LEGAL = {"fr": (("confidentialite/#mentions", "Mentions légales"), ("resilier/", "Résilier votre contrat"), ("renoncer/", "Renoncer au contrat ici")),
         "en": (("confidentialite/#legal-notice", "Mentions légales · Legal notice"), ("resilier/", "Résilier votre contrat · Cancel your contract"), ("renoncer/", "Renoncer au contrat ici · Withdraw from contract here"))}


def foot_evin(lang):
    return '<p class="foot-evin">%s</p>\n' % e(EVIN[lang])


def legal_links(up, lang):
    return " · ".join('<a href="%s%s">%s</a>' % (up, href, e(label)) for href, label in LEGAL[lang])


def index_href(lang):
    return "i/" if lang == "en" else "fr/i/"


# A <lastmod> is the day the page last changed, not the day it was built: every date read 2026-10-07 once, the build
# date, and told a crawler nothing. tools/lastmod.json keeps, per sitemap URL, a fingerprint of the page as written
# (its ?v= asset stamps left out, since every bump moves them, and the js/smooth.js tag every page carries, added 25 Nov 2026, and so is the ingredient count in an entry page's
# footer, which one new ingredient would move on all 3,776 of them; every kind of space reads as one, so a typography
# pass that puts a no-break space before « : » moves no date either) and the day that fingerprint was first seen. A
# rebuild that changes nothing changes no date; a page whose content moves takes today's. Run after every page is
# written: it reads them back, the hand-made ones (the home page, about/, cgv/...) included.
LASTMOD = ROOT / "tools" / "lastmod.json"
STAMP = re.compile(r"<script src=\"(?:\.\./)*js/smooth\.js\?v=\d+\" defer></script>\n|\?v=\d+|\d+ (?:ingredients|ingrédients) · \d+ (?:families|familles)(?=\n(?:<p class=\"foot-evin\">[^\n]*</p>\n)?</footer>)")
SPACES = re.compile("[\u00a0\u202f]|&nbsp;|&#8239;|&#160;")


def lastmods(urls):
    known = json.loads(LASTMOD.read_text()) if LASTMOD.is_file() else {}
    today = datetime.date.today().isoformat()
    seen = {}
    for u in urls:
        page = ROOT / u[len(SITE) + 1:] / "index.html"
        h = hashlib.sha256(STAMP.sub("", SPACES.sub(" ", page.read_text(encoding="utf-8"))).encode()).hexdigest()[:16]
        old = known.get(u)
        seen[u] = old if old and old[0] == h else [h, today]
    LASTMOD.write_text("{\n" + ",\n".join("%s: %s" % (json.dumps(u), json.dumps(seen[u])) for u in sorted(seen)) + "\n}\n")
    return [(u, seen[u][1]) for u in urls]


def index_page(rows, lang):
    t = UI[lang]
    up = "../" if lang == "en" else "../../"
    by_fam = {}
    for i in rows:
        by_fam.setdefault(i["cat"], []).append(i)
    blocks = []
    for cat in family_order(by_fam):
        items = sorted(by_fam[cat], key=lambda x: x["name"][lang].lower())
        blocks.append("<h2>%s <small>%d</small></h2><p class=\"pairs\">%s</p>" % (
            e(family(cat, lang)), len(items),
            " ".join('<a%s href="%s/">%s</a>' % (lk(i), i["id"], e(i["name"][lang])) for i in items)))
    other = "fr" if lang == "en" else "en"
    here = "%s/i/" % SITE if lang == "en" else "%s/fr/i/" % SITE
    there = "%s/fr/i/" % SITE if lang == "en" else "%s/i/" % SITE
    return """<!doctype html>
<html lang="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s — Copius</title>
<meta name="description" content="%s">
<link rel="canonical" href="%s">
<link rel="alternate" hreflang="%s" href="%s">
<link rel="alternate" hreflang="%s" href="%s">
%s
<link rel="stylesheet" href="%scss/page.css?v=%d">
<script src="%sjs/smooth.js?v=%d" defer></script>
</head>
<body>
<header><a class="home" href="%s">Copius</a><nav><a href="%s%s">%s</a><a class="ig-link" href="https://instagram.com/copius.fr" rel="me noopener" target="_blank" aria-label="Copius sur Instagram"><svg class="ig" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.2" cy="6.8" r="1.2" class="ig-dot"/></svg></a></nav></header>
<main><h1>%s</h1><p class="note">%s</p>%s</main>
<footer>Copius — %s<br>%s
%s</footer>
</body>
</html>
""" % (lang, e(t["index"]), e(t["index_desc"] % (t["tagline"], "{:,}".format(len(rows)).replace(",", "," if lang == "en" else "\u00a0"))),
       here, lang, here, other, there, THEME_COLOR, up, VERSION, up, VERSION, up, up, APP, e(t["back"]), e(t["index"]),
       e(t["legend"]), "".join(blocks), e(t["tagline"]), legal_links(up, lang), foot_evin(lang).rstrip("\n"))


SLUG = {
    "en": [None, "january", "february", "march", "april", "may", "june", "july",
           "august", "september", "october", "november", "december"],
    "fr": [None, "janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet",
           "aout", "septembre", "octobre", "novembre", "decembre"],
}

SEASON_UI = {
    "en": {"h1": "What is in season in %s",
           "title": "What is in season in %s — fruit, vegetables, fish and mushrooms",
           "lede": ("%d ingredients with a short season — three months or less — are at "
                    "their best in %s in France. Not only fruit and vegetables: the fish, "
                    "the mushrooms, the game and the cheeses have a season too."),
           "new": "New this month", "last": "Last month for",
           "newNote": "In season now and not in %s.",
           "lastNote": "In season now and gone in %s.",
           "all": "Everything in season in %s",
           "prev": "%s", "next": "%s", "months": "Every month",
           "none": "Nothing starts or ends this month.",
           "idxTitle": "What is in season, month by month",
           "idxLede": ("Twelve pages, one per month: what has a short season — three "
                       "months or less — and is at its best then in France, with what "
                       "arrives and what leaves."),
           "idxCount": "%d ingredients"},
    "fr": {"h1": "Produits de saison en %s",
           "title": "Produits de saison en %s — fruits, légumes, poissons et champignons",
           "lede": ("%d ingrédients à saison courte — trois mois ou moins — sont à leur "
                    "meilleur en %s en France. Pas seulement des fruits et des légumes\u00a0: "
                    "les poissons, les champignons, le gibier et les fromages ont une "
                    "saison eux aussi."),
           "new": "Nouveau ce mois-ci", "last": "Dernier mois pour",
           "newNote": "De saison maintenant, pas en %s.",
           "lastNote": "De saison maintenant, plus en %s.",
           "all": "Tout ce qui est de saison en %s",
           "prev": "%s", "next": "%s", "months": "Tous les mois",
           "none": "Rien ne commence ni ne finit ce mois-ci.",
           "idxTitle": "Les produits de saison, mois par mois",
           "idxLede": ("Douze pages, une par mois\u00a0: ce qui a une saison courte — trois "
                       "mois ou moins — et est à son meilleur à ce moment-là en France, "
                       "avec ce qui arrive et ce qui s’en va."),
           "idxCount": "%d ingrédients"},
}


# What each month actually feels like in a kitchen, written by hand. The month
# pages were 200 links and not one sentence — a list to crawl past, not a page
# to read. Kept out of this file because it is content, not code: edit
# tools/season-notes.json and rebuild. A month with no entry renders as before.
# Dishes come from tools/dishes.json, written by tools/dump-dishes.js — the JS
# engine parses the JS, because a chef record nests its dishes and a regex over
# that would be luck rather than a reader. bump.sh rewrites it.
DISHES = json.loads((ROOT / "tools" / "dishes.json").read_text()) \
    if (ROOT / "tools" / "dishes.json").exists() else []

DISH_UI = {
    "en": {"seg": "dish", "memorable": "The dish that changed something",
           "signature": "Signature dish",
           "ing": "What is in it", "chef": "The cook",
           "idx": "Dishes", "idxLede": "%d plates that moved cooking, or that a cook is known for, and what is in each one. Why each combination works is in the full version, coming soon.",
           "all": "All dishes", "desc": "%s — %s. Every ingredient in it.",
           "lockGives": "the note on this plate and why the combination works",
           "openAtlas": "See it in the atlas"},
    "fr": {"seg": "plat", "memorable": "Le plat qui a changé quelque chose",
           "signature": "Plat signature",
           "ing": "Ce qu\u2019il y a dedans", "chef": "Le cuisinier",
           "idx": "Plats", "idxLede": "%d assiettes qui ont déplacé la cuisine, ou pour lesquelles un cuisinier est connu, et ce qu\u2019il y a dans chacune. Ce qui fait tenir chaque accord est dans la version complète, bientôt disponible.",
           "all": "Tous les plats", "desc": "%s — %s. Tout ce qu\u2019il y a dedans.",
           "lockGives": "la note sur ce plat et pourquoi l\u2019accord tient",
           "openAtlas": "Le voir dans l\u2019atlas"},
}
if LIVE:
    for _l in DISH_UI:
        DISH_UI[_l].update(LIVE_DISH_UI[_l])


def dish_url(did, lang):
    return ("%s/dish/%s/" % (SITE, did) if lang == "en"
            else "%s/fr/plat/%s/" % (SITE, did))


def dish_page(d, lang, by_id):
    """One plate, as a teaser. The name, the year, the cook (linked to the
    cook's facts page) and the ingredients are public; the note (what it moved) and
    the why (what a cook can use) stand behind the locked block."""
    t, other = DISH_UI[lang], ("fr" if lang == "en" else "en")
    ui = UI[lang]
    # /dish/<id>/ is two deep, /fr/plat/<id>/ is three. Entry pages are ../../i/
    # from both, exactly as on the season pages.
    up = "../../" if lang == "en" else "../../../"
    rel = "../../i/"
    here, there = dish_url(d["id"], lang), dish_url(d["id"], other)
    name = d["name"][lang]
    kind = t[d["kind"]]
    year = d["year"][lang]
    years = "%s–%s" % (d["chef"]["born"], d["chef"]["died"]) if d["chef"]["died"] else str(d["chef"]["born"])
    desc = t["desc"] % (name, d["chef"]["name"])
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(name)s — %(chefname)s · Copius</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(here)s">
<link rel="alternate" hreflang="%(lang)s" href="%(here)s">
<link rel="alternate" hreflang="%(other)s" href="%(there)s">
%(og)s
<link rel="stylesheet" href="%(up)scss/page.css?v=%(v)d">
<script src="%(up)sjs/smooth.js?v=%(v)d" defer></script>
</head>
<body>
<header>
  <a class="home" href="%(up)s">Copius</a>
  <nav><a href="%(there)s">%(otherlbl)s</a> · <a href="%(up)s%(app)s">%(back)s</a></nav>
</header>

<main>
  <h3>%(kind)s%(year)s</h3>
  <h1>%(name)s</h1>
  <p class="alt">%(chef)s · %(years)s</p>

  %(locked)s

  <h2>%(inglbl)s</h2>
  <p class="pairs">%(chips)s</p>

  <p class="fix"><a href="%(up)s%(app)s">%(openatlas)s</a></p>
</main>

<footer>
  <a href="../">%(all)s</a> · <a href="%(up)s%(idx)s">%(index)s</a> · <a href="%(up)s%(app)s">%(back)s</a> · <a href="%(up)sabout/">%(about)s</a> · %(legal)s<br>
  Copius — %(tagline)s
%(fevin)s</footer>
</body>
</html>
""" % {
        "og": head_extra(e("%s — %s" % (name, d["chef"]["name"])), e(desc), here, lang),
        "lang": lang, "other": other, "up": up, "app": APP, "v": VERSION,
        "here": here, "there": there, "desc": e(desc),
        "name": e(name), "kind": e(kind),
        "year": (" · %s" % e(year)) if year != "\u2014" else "",
        "chef": ('<a href="../../chef/%s/">%s</a>' % (d["chef"]["id"], e(d["chef"]["name"]))
                 if d["chef"]["id"] in CHEF_IDS else e(d["chef"]["name"])), "years": e(years),
        "chefname": e(d["chef"]["name"]),
        "locked": locked_block(t["lockGives"], lang, up), "inglbl": e(t["ing"]),
        "chips": " ".join(chip(by_id[x], lang, rel) for x in d["ingredients"] if x in by_id),
        "openatlas": e(t["openAtlas"]), "all": e(t["all"]),
        "otherlbl": e(ui["other"]), "back": e(ui["back"]),
        "idx": "i/" if lang == "en" else "fr/i/",
        "index": e(ui["index"]), "about": e(ui["about"]), "tagline": e(ui["tagline"]),
        "legal": legal_links(up, lang), "fevin": foot_evin(lang),
    }


def dish_index(lang, by_id):
    t, other = DISH_UI[lang], ("fr" if lang == "en" else "en")
    ui = UI[lang]
    up = "../" if lang == "en" else "../../"
    here = "%s/dish/" % SITE if lang == "en" else "%s/fr/plat/" % SITE
    there = "%s/fr/plat/" % SITE if lang == "en" else "%s/dish/" % SITE
    lede = t["idxLede"] % len(DISHES)
    groups = []
    for kind in ("memorable", "signature"):
        got = [d for d in DISHES if d["kind"] == kind]
        if not got:
            continue
        got.sort(key=lambda d: d["name"][lang].lower())
        groups.append("<h2>%s <small>%d</small></h2><p class=\"pairs\">%s</p>" % (
            e(t[kind]), len(got),
            " ".join('<a href="%s/">%s</a>' % (d["id"], e(d["name"][lang])) for d in got)))
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s · Copius</title>
<meta name="description" content="%(lede)s">
<link rel="canonical" href="%(here)s">
<link rel="alternate" hreflang="%(lang)s" href="%(here)s">
<link rel="alternate" hreflang="%(other)s" href="%(there)s">
%(og)s
<link rel="stylesheet" href="%(up)scss/page.css?v=%(v)d">
<script src="%(up)sjs/smooth.js?v=%(v)d" defer></script>
</head>
<body>
<header>
  <a class="home" href="%(up)s">Copius</a>
  <nav><a href="%(there)s">%(otherlbl)s</a> · <a href="%(up)s%(app)s">%(back)s</a></nav>
</header>

<main>
  <h1>%(title)s</h1>
  <p class="lede">%(lede)s</p>
  %(groups)s
</main>

<footer>
  <a href="%(up)s%(idx)s">%(index)s</a> · <a href="%(up)s%(app)s">%(back)s</a> · <a href="%(up)sabout/">%(about)s</a> · %(legal)s
%(fevin)s</footer>
</body>
</html>
""" % {
        "og": head_extra(e(t["idx"]), e(lede), here, lang),
        "lang": lang, "other": other, "up": up, "app": APP, "v": VERSION,
        "here": here, "there": there,
        "title": e(t["idx"]), "lede": e(lede), "groups": "\n  ".join(groups),
        "otherlbl": e(ui["other"]), "back": e(ui["back"]),
        "idx": "i/" if lang == "en" else "fr/i/",
        "index": e(ui["index"]), "about": e(ui["about"]), "legal": legal_links(up, lang), "fevin": foot_evin(lang),
    }


# Chefs come from tools/chefs.json, written by tools/dump-dishes.js with only the
# fields a free page may show: the contribution, the legacy, the phrase and the
# star note never leave data-chefs.js. A chef page is a facts page, nothing more.
CHEFS = json.loads((ROOT / "tools" / "chefs.json").read_text()) \
    if (ROOT / "tools" / "chefs.json").exists() else []
CHEF_IDS = {c["id"] for c in CHEFS}

# One record, several people: one birth year or one range would stand for all
# of them, so these pages carry no dates.
SHARED_RECORD = {"roca", "troisgros"}
if SHARED_RECORD - CHEF_IDS and CHEFS:
    sys.exit("SHARED_RECORD names no such chef: %s" % ", ".join(sorted(SHARED_RECORD - CHEF_IDS)))

CHEF_UI = {
    "en": {"idx": "Chefs", "all": "All chefs",
           "idxLede": "%d cooks, with the dates, country, place, role and documented work of each. Their contribution and their legacy are in the full version.",
           "dates": "Dates", "bornLbl": "Born", "country": "Country", "place": "Place", "work": "Documented work",
           "stars": "Michelin stars", "site": "Website", "dish": "Dish", "ing": "Associated ingredients",
           "circa": "c. ", "born": "b. %s",
           "desc": "%s — %s, %s.",
           "lockTexts": "the 2 texts of this page (contribution and legacy)",
           "lockDish": "the note and the why of the dish",
           "lockPairs1": "the pairings of this ingredient", "lockPairsN": "the pairings of these %d ingredients",
           "lockLast": " and the timeline of all %d cooks in order of birth",
           "noLink": "Copius has no connection with this chef or their restaurant.",
           "noLinkStars": "Copius has no connection with the MICHELIN Guide.",
           "noLinkAll": "Copius has no connection with these chefs or their restaurants."},
    "fr": {"idx": "Chefs", "all": "Tous les chefs",
           "idxLede": "%d cuisiniers, avec pour chacun les dates, le pays, le lieu, la fonction et les travaux documentés. Leur apport et leur héritage sont dans la version complète.",
           "dates": "Dates", "bornLbl": "Naissance", "country": "Pays", "place": "Lieu", "work": "Travaux documentés",
           "stars": "Étoiles Michelin", "site": "Site web", "dish": "Plat", "ing": "Ingrédients associés",
           "circa": "vers ", "born": "%s",
           "desc": "%s — %s, %s.",
           "lockTexts": "les 2 textes de cette fiche (apport et héritage)",
           "lockDish": "la note et le pourquoi du plat",
           "lockPairs1": "les accords de cet ingrédient", "lockPairsN": "les accords de ces %d ingrédients",
           "lockLast": " et la frise des %d cuisiniers par ordre de naissance",
           "noLink": "Copius n’a aucun lien avec ce chef ni avec son restaurant.",
           "noLinkStars": "Copius n’a aucun lien avec le Guide MICHELIN.",
           "noLinkAll": "Copius n’a aucun lien avec ces chefs ni avec leurs restaurants."},
}

# Stars only as a closed range: an open or single year would republish the
# current selection. dump-dishes.js already drops them; this refuses a sidecar
# that did not.
CLOSED_STARS = re.compile(r"\d{4}–\d{4}")


def chef_url(cid, lang):
    return ("%s/chef/%s/" % (SITE, cid) if lang == "en"
            else "%s/fr/chef/%s/" % (SITE, cid))


def chef_born(c, lang):
    return "%s%d" % (CHEF_UI[lang]["circa"] if c["approx"] else "", c["born"])


def chef_years(c, lang):
    """Gender-free, unlike the atlas's « né en » / « née en »: gender is not a
    field a chef page shows."""
    if c["died"]:
        return "%s–%d" % (chef_born(c, lang), c["died"])
    return CHEF_UI[lang]["born"] % chef_born(c, lang)


def chef_page(c, lang, by_id, dish_by_id):
    """One cook, as a facts page: name, dates, country, place, role, documented
    work, website, dish and ingredients. What they changed stays paid."""
    t, other = CHEF_UI[lang], ("fr" if lang == "en" else "en")
    ui = UI[lang]
    # /chef/<id>/ is two deep, /fr/chef/<id>/ is three. Entry pages are ../../i/
    # and dish pages ../../dish/ or ../../plat/ from both.
    up = "../../" if lang == "en" else "../../../"
    here, there = chef_url(c["id"], lang), chef_url(c["id"], other)
    name, role, place = c["name"], c["role"][lang], c["place"][lang]
    years = chef_years(c, lang)
    shared = c["id"] in SHARED_RECORD
    stars = c["stars"]
    if stars and not CLOSED_STARS.fullmatch(stars["years"]):
        sys.exit("%s: stars with an open year range reached build-pages.py" % c["id"])
    rows = [None if shared else (t["dates"], e(years)) if c["died"] else (t["bornLbl"], e(chef_born(c, lang))),
            (t["country"], e(I18N[lang]["countries"].get(c["country"], c["country"]))),
            (t["place"], e(place)),
            (t["work"], e(c["work"][lang])),
            (t["stars"], e("★" * stars["n"] + " " + stars["years"])) if stars else None,
            (t["site"], '<a href="%s" target="_blank" rel="noopener noreferrer">%s ↗</a>' % (
                e(c["url"]), e(re.sub(r"/$", "", re.sub(r"^https?://(www\.)?", "", c["url"]))))) if c["url"] else None]
    facts = "".join("<tr><th>%s</th><td>%s</td></tr>" % (e(k), v) for k, v in filter(None, rows))
    dishes = [dish_by_id[x] for x in c["dishes"] if x in dish_by_id]
    body = ""
    if dishes:
        seg = "dish" if lang == "en" else "plat"
        body += '<h2>%s</h2><p class="pairs">%s</p>\n\n  ' % (e(t["dish"]), " ".join(
            '<a href="../../%s/%s/">%s</a>' % (seg, d["id"], e(d["name"][lang])) for d in dishes))
    ings = [x for x in c["ingredients"] if x in by_id]
    if ings:
        body += '<h2>%s</h2><p class="pairs">%s</p>\n\n  ' % (
            e(t["ing"]), " ".join(chip(by_id[x], lang, "../../i/") for x in ings))
    parts = [t["lockTexts"]] + ([t["lockDish"]] if dishes else []) + (
        [t["lockPairsN"] % len(ings) if len(ings) > 1 else t["lockPairs1"]] if ings else [])
    gives = ", ".join(parts) + t["lockLast"] % len(CHEFS)
    nolink = '<p class="foot-evin">%s</p>\n<p class="foot-evin">%s</p>\n' % (e(t["noLink"]), e(t["noLinkStars"]))
    title = "%s, %s" % (name, role) if shared else "%s (%s), %s" % (name, years, role)
    desc = t["desc"] % (name, role, place)
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s · Copius</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(here)s">
<link rel="alternate" hreflang="%(lang)s" href="%(here)s">
<link rel="alternate" hreflang="%(other)s" href="%(there)s">
<link rel="alternate" hreflang="x-default" href="%(xdef)s">
%(og)s
<link rel="stylesheet" href="%(up)scss/page.css?v=%(v)d">
<script src="%(up)sjs/smooth.js?v=%(v)d" defer></script>
</head>
<body>
<header>
  <a class="home" href="%(up)s">Copius</a>
  <nav><a href="%(there)s">%(otherlbl)s</a> · <a href="%(up)s%(app)s">%(back)s</a></nav>
</header>

<main>
  <h1>%(name)s</h1>
  <p class="alt">%(role)s</p>

  <table>%(facts)s</table>

  %(body)s%(locked)s

  %(fix)s
</main>

<footer>
  <a href="../">%(all)s</a> · <a href="%(up)s%(idx)s">%(index)s</a> · <a href="%(up)s%(app)s">%(back)s</a> · <a href="%(up)sabout/">%(about)s</a> · %(legal)s<br>
  Copius — %(tagline)s
%(nolink)s%(fevin)s</footer>
</body>
</html>
""" % {
        "og": head_extra(e(title), e(desc), here, lang),
        "lang": lang, "other": other, "up": up, "app": APP, "v": VERSION,
        "here": here, "there": there, "xdef": chef_url(c["id"], "en"),
        "title": e(title), "desc": e(desc), "name": e(name), "role": e(role),
        "facts": facts, "body": body, "locked": locked_block(gives, lang, up),
        "fix": correction_link(name, here, lang), "all": e(t["all"]),
        "otherlbl": e(ui["other"]), "back": e(ui["back"]), "idx": index_href(lang),
        "index": e(ui["index"]), "about": e(ui["about"]), "tagline": e(ui["tagline"]),
        "legal": legal_links(up, lang), "nolink": nolink, "fevin": foot_evin(lang),
    }


def chef_index(lang):
    """Every chef by name, alphabetically: the birth-order timeline is the
    full version's."""
    t, other = CHEF_UI[lang], ("fr" if lang == "en" else "en")
    ui = UI[lang]
    up = "../" if lang == "en" else "../../"
    here = "%s/chef/" % SITE if lang == "en" else "%s/fr/chef/" % SITE
    there = "%s/fr/chef/" % SITE if lang == "en" else "%s/chef/" % SITE
    lede = t["idxLede"] % len(CHEFS)
    key = lambda c: unicodedata.normalize("NFD", c["name"]).encode("ascii", "ignore").decode().lower()
    names = " ".join('<a href="%s/">%s</a>' % (c["id"], e(c["name"])) for c in sorted(CHEFS, key=key))
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s · Copius</title>
<meta name="description" content="%(lede)s">
<link rel="canonical" href="%(here)s">
<link rel="alternate" hreflang="%(lang)s" href="%(here)s">
<link rel="alternate" hreflang="%(other)s" href="%(there)s">
<link rel="alternate" hreflang="x-default" href="%(xdef)s">
%(og)s
<link rel="stylesheet" href="%(up)scss/page.css?v=%(v)d">
<script src="%(up)sjs/smooth.js?v=%(v)d" defer></script>
</head>
<body>
<header>
  <a class="home" href="%(up)s">Copius</a>
  <nav><a href="%(there)s">%(otherlbl)s</a> · <a href="%(up)s%(app)s">%(back)s</a></nav>
</header>

<main>
  <h1>%(title)s</h1>
  <p class="lede">%(lede)s</p>
  <p class="pairs">%(names)s</p>
</main>

<footer>
  <a href="%(up)s%(idx)s">%(index)s</a> · <a href="%(up)s%(app)s">%(back)s</a> · <a href="%(up)sabout/">%(about)s</a> · %(legal)s
<p class="foot-evin">%(nolink)s</p>
%(fevin)s</footer>
</body>
</html>
""" % {
        "og": head_extra(e(t["idx"]), e(lede), here, lang),
        "lang": lang, "other": other, "up": up, "app": APP, "v": VERSION,
        "here": here, "there": there, "xdef": "%s/chef/" % SITE,
        "title": e(t["idx"]), "lede": e(lede), "names": names,
        "otherlbl": e(ui["other"]), "back": e(ui["back"]), "idx": index_href(lang),
        "index": e(ui["index"]), "about": e(ui["about"]), "legal": legal_links(up, lang),
        "nolink": e(t["noLinkAll"]), "fevin": foot_evin(lang),
    }


SEASON_NOTES = json.loads((ROOT / "tools" / "season-notes.json").read_text()) \
    if (ROOT / "tools" / "season-notes.json").exists() else {}


def season_page(month, lang, rows):
    """One month. The arrivals and departures are the part no calendar page has:
    they need every ingredient's whole season, not a list of what is available."""
    t, other = SEASON_UI[lang], ("fr" if lang == "en" else "en")
    ui = UI[lang]
    name = MONTHS[lang][month]
    prev_m, next_m = (month - 2) % 12 + 1, month % 12 + 1

    def url(m, lg):
        return ("%s/season/%s/" % (SITE, SLUG["en"][m]) if lg == "en"
                else "%s/fr/saison/%s/" % (SITE, SLUG["fr"][m]))

    here, there = url(month, lang), url(month, other)
    # Two different climbs: /season/<m>/ is two deep, /fr/saison/<m>/ is three.
    # `up` reaches the site root (css, atlas.html); `rel` reaches this language's
    # entry pages, which happen to be ../../i/ from both.
    up = "../../" if lang == "en" else "../../../"
    rel = "../../i/"

    now = [r for r in rows if month in r["season"]
           and 0 < len(r["season"]) <= SEASON_MAX_MONTHS]
    arriving = [r for r in now if prev_m not in r["season"]]
    leaving = [r for r in now if next_m not in r["season"]]

    def chips(items, rel):
        # The drawing rides along: 208 bytes of path each, and 360 names in a row
        # is a wall of text that nobody reads to the end.
        return " ".join(chip(r, lang, rel)
                        for r in sorted(items, key=lambda x: x["name"][lang].lower()))

    blocks = []
    if arriving:
        blocks.append('<h2>%s <small>%d</small></h2><p class="note">%s</p><p class="pairs">%s</p>'
                      % (e(t["new"]), len(arriving),
                         e(t["newNote"] % MONTHS[lang][prev_m]), chips(arriving, rel)))
    if leaving:
        blocks.append('<h2>%s <small>%d</small></h2><p class="note">%s</p><p class="pairs">%s</p>'
                      % (e(t["last"]), len(leaving),
                         e(t["lastNote"] % MONTHS[lang][next_m]), chips(leaving, rel)))

    by_fam = {}
    for r in now:
        by_fam.setdefault(r["cat"], []).append(r)
    fam_blocks = []
    for cat in family_order(by_fam):
        fam_blocks.append('<h3>%s <small>%d</small></h3><p class="pairs">%s</p>' % (
            e(family(cat, lang)),
            len(by_fam[cat]), chips(by_fam[cat], rel)))

    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s · Copius</title>
<meta name="description" content="%(lede)s">
<link rel="canonical" href="%(here)s">
<link rel="alternate" hreflang="%(lang)s" href="%(here)s">
<link rel="alternate" hreflang="%(other)s" href="%(there)s">
%(og)s
<link rel="stylesheet" href="%(up)scss/page.css?v=%(v)d">
<script src="%(up)sjs/smooth.js?v=%(v)d" defer></script>
</head>
<body>
<header>
  <a class="home" href="%(up)s">Copius</a>
  <nav><a href="%(there)s">%(otherlbl)s</a> · <a href="%(up)s%(app)s">%(back)s</a><a class="ig-link" href="https://instagram.com/copius.fr" rel="me noopener" target="_blank" aria-label="Copius sur Instagram"><svg class="ig" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.2" cy="6.8" r="1.2" class="ig-dot"/></svg></a></nav>
</header>

<main>
  <h1>%(h1)s</h1>
  <p class="lede">%(lede)s</p>
  %(note)s
  <p class="note">%(legend)s</p>
  %(blocks)s
  <h2>%(alllbl)s</h2>
  %(fams)s

  %(fix)s
</main>

<footer>
  <a href="%(prevurl)s">← %(prev)s</a> · <a href="../">%(months)s</a> · <a href="%(nexturl)s">%(next)s →</a><br>
  <a href="%(up)s%(idx)s">%(index)s</a> · <a href="%(up)s%(app)s">%(back)s</a> · <a href="%(up)sabout/">%(about)s</a> · %(legal)s
%(fevin)s</footer>
</body>
</html>
""" % {
        "og": head_extra(e(t["title"] % name), e(t["lede"] % (len(now), name)), here, lang),
        "lang": lang, "other": other, "up": up, "app": APP, "v": VERSION,
        "title": e(t["title"] % name), "h1": e(t["h1"] % name), "months": e(t["months"]),
        "lede": e(t["lede"] % (len(now), name)),
        "note": ("<p class=\"month-note\">%s</p>"
                 % e(SEASON_NOTES.get(str(month), {}).get(lang, ""))
                 if SEASON_NOTES.get(str(month), {}).get(lang) else ""),
        "here": here, "there": there,
        "blocks": "".join(blocks) or "<p>%s</p>" % e(t["none"]), "legend": e(ui["legend"]),
        "alllbl": e(t["all"] % name), "fams": "".join(fam_blocks),
        "prevurl": url(prev_m, lang), "nexturl": url(next_m, lang),
        "prev": e(MONTHS[lang][prev_m]), "next": e(MONTHS[lang][next_m]),
        "fix": correction_link(t["h1"] % name, here, lang), "about": e(UI[lang]["about"]), "legal": legal_links(up, lang), "fevin": foot_evin(lang),
        "otherlbl": e(ui["other"]), "back": e(ui["back"]), "index": e(ui["index"]), "idx": index_href(lang),
    }


def season_index(lang, rows):
    """The twelve months, so the header's season link has somewhere to land
    before the script points it at the current month."""
    t, other = SEASON_UI[lang], ("fr" if lang == "en" else "en")
    ui = UI[lang]
    here = "%s/season/" % SITE if lang == "en" else "%s/fr/saison/" % SITE
    there = "%s/fr/saison/" % SITE if lang == "en" else "%s/season/" % SITE
    up = "../" if lang == "en" else "../../"
    months = " ".join(
        '<a href="%s/">%s <small>%s</small></a>'
        % (SLUG[lang][m], e(MONTHS[lang][m]),
           e(t["idxCount"] % sum(1 for r in rows if m in r["season"]
                                 and 0 < len(r["season"]) <= SEASON_MAX_MONTHS)))
        for m in range(1, 13))
    return """<!doctype html>
<html lang="%(lang)s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s · Copius</title>
<meta name="description" content="%(lede)s">
<link rel="canonical" href="%(here)s">
<link rel="alternate" hreflang="%(lang)s" href="%(here)s">
<link rel="alternate" hreflang="%(other)s" href="%(there)s">
%(og)s
<link rel="stylesheet" href="%(up)scss/page.css?v=%(v)d">
<script src="%(up)sjs/smooth.js?v=%(v)d" defer></script>
</head>
<body>
<header>
  <a class="home" href="%(up)s">Copius</a>
  <nav><a href="%(there)s">%(otherlbl)s</a> · <a href="%(up)s%(app)s">%(back)s</a><a class="ig-link" href="https://instagram.com/copius.fr" rel="me noopener" target="_blank" aria-label="Copius sur Instagram"><svg class="ig" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4.2"/><circle cx="17.2" cy="6.8" r="1.2" class="ig-dot"/></svg></a></nav>
</header>

<main>
  <h1>%(title)s</h1>
  <p class="lede">%(lede)s</p>
  <p class="pairs">%(months)s</p>
</main>

<footer>
  <a href="%(up)s%(idx)s">%(index)s</a> · <a href="%(up)s%(app)s">%(back)s</a> · <a href="%(up)sabout/">%(about)s</a> · %(legal)s
%(fevin)s</footer>
</body>
</html>
""" % {
        "og": head_extra(e(t["idxTitle"]), e(t["idxLede"]), here, lang),
        "lang": lang, "other": other, "up": up, "app": APP, "v": VERSION,
        "title": e(t["idxTitle"]), "lede": e(t["idxLede"]), "here": here, "there": there, "months": months, "about": e(ui["about"]), "legal": legal_links(up, lang), "fevin": foot_evin(lang),
        "otherlbl": e(ui["other"]), "back": e(ui["back"]), "index": e(ui["index"]), "idx": index_href(lang),
    }


CSS = """/* loi Evin health message: legible, not decorative. */
.alcohol-warn{margin:22px 0 0;padding:8px 10px;border:1px solid var(--border);
  border-radius:8px;background:var(--chip,#eee);color:var(--ink-2,#444);
  font-size:12px;line-height:1.45}
/* Copius — ingredient pages. Generated pages share this one file rather than
   inlining it 3,714 times. Same tokens as the atlas. */
:root{color-scheme:only light;--bg:#F7F6F1;--card:#FFFEFC;--border:#E5E7DA;--ink:#1E211A;--ink-2:#565A4C;
  --ink-3:#6A6E5F;--plate:#F0F1E7;--line:#585853;
  --serif:Georgia,"Iowan Old Style","Times New Roman",serif;
  --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.62 var(--sans);
  -webkit-font-smoothing:antialiased}
header,main,footer{max-width:660px;margin-inline:auto;padding-inline:20px}
header{display:flex;justify-content:space-between;align-items:baseline;gap:16px;
  padding-top:20px;padding-bottom:18px;border-bottom:1px solid var(--border);flex-wrap:wrap}
.home{font:400 24px/1 var(--serif);text-decoration:none;color:var(--ink)}
nav{font-size:14px;color:var(--ink-3)}
a{color:var(--ink-2);text-underline-offset:3px;text-decoration-color:var(--border)}
a:hover{color:var(--ink);text-decoration-color:var(--ink-3)}
main{padding-top:26px;padding-bottom:10px}
figure{margin:0 0 14px;width:104px;height:104px;position:relative}
/* js/page.js lays a copy of the svg over the <img>. The <img> itself never
   leaves the page — inline svg is not something Google Images can index, and
   1 835 drawings are the one click channel an answer engine cannot stand in
   front of. The copy draws itself on arrival and goes at the end of the draw;
   these colours are the ones baked into the file, so the hand-off is invisible. */
figure svg.ink{position:absolute;left:0;top:0;background:var(--bg)}
figure svg.ink .s{fill:none;stroke:var(--line);stroke-width:3;stroke-linecap:round}
figure svg.ink .f1,figure svg.ink .f3,figure svg.ink .sf{fill:var(--plate);
  stroke:var(--line);stroke-width:3;stroke-linejoin:round}
figure svg.ink .f2{fill:var(--border);stroke:var(--line);stroke-width:3;
  stroke-linejoin:round}
figure svg.ink .dot{fill:var(--line)}
figure svg.ink .bg{fill:var(--plate)}
/* Order and :not() matter. 1 814 of 1 835 drawings carry a combined class like
   "f2 sf" — both an outline and a fill — and a plain fill rule written after the
   stroke rule replaces its animation shorthand on every one of them. The
   stroke-dasharray survives with nothing left to draw it: invisible, forever.
   Fills that are only fills come first; anything that strokes is set afterwards
   and carries both animations explicitly. */
figure svg.ink.draw .f1:not(.sf),figure svg.ink.draw .f2:not(.sf),
figure svg.ink.draw .f3:not(.sf),figure svg.ink.draw .dot{animation:art-fill .58s ease .46s both}
figure svg.ink.draw .s{stroke-dasharray:1;stroke-dashoffset:1;
  animation:art-draw 1.05s cubic-bezier(.65,0,.35,1) forwards}
figure svg.ink.draw .sf{stroke-dasharray:1;stroke-dashoffset:1;
  animation:art-draw 1.05s cubic-bezier(.65,0,.35,1) forwards,
            art-fill .58s ease .46s both}
@keyframes art-draw{to{stroke-dashoffset:0}}
@keyframes art-fill{from{opacity:0}to{opacity:1}}
h1{font:400 34px/1.15 var(--serif);margin:0 0 2px}
.mk{font-size:19px;color:var(--ink-3)}
.alt{margin:0 0 22px;font:italic 400 19px/1.3 var(--serif);color:var(--ink-3)}
h2{font:400 20px/1.3 var(--serif);margin:26px 0 8px}
p{margin:0 0 14px;color:var(--ink-2)}
table{width:100%;border-collapse:collapse;background:var(--card);
  border:1px solid var(--border);border-radius:12px;overflow:hidden;margin:0 0 6px}
th,td{text-align:left;padding:9px 14px;border-bottom:1px solid var(--border);font-weight:400}
tr:last-child th,tr:last-child td{border-bottom:0}
th{width:38%;color:var(--ink-3);font-size:13px;letter-spacing:.5px;text-transform:uppercase;
  vertical-align:top;padding-top:12px}
td{color:var(--ink)}
.pairs{display:flex;flex-wrap:wrap;gap:7px}
.pairs a{background:var(--card);border:1px solid var(--border);border-radius:999px;
  padding:4px 12px;font-size:14px;text-decoration:none;color:var(--ink-2)}
.pairs a:hover{border-color:var(--ink-3);color:var(--ink)}
/* the little drawing inside a chip: same line art as the entry page, at 22px,
   where stroke-width has to grow or the strokes vanish */
.ci{width:22px;height:22px;flex:none;margin:-2px 6px -2px -4px;vertical-align:-5px}
.ci .f1,.ci .f2,.ci .sf{fill:var(--plate);stroke:var(--ink-3);stroke-width:5;
  stroke-linejoin:round}
.ci .f2{fill:var(--border)}
.ci .f3:not(.sf){fill:var(--ink-3)}
.ci .s{fill:none;stroke:var(--ink-3);stroke-width:5;stroke-linecap:round}
.ci .dot{fill:var(--ink-3)}
.pairs a{display:inline-flex;align-items:center}
.pairs a:hover .ci .f1,.pairs a:hover .ci .f2,.pairs a:hover .ci .sf,
.pairs a:hover .ci .s{stroke:var(--ink)}
.pairs a:hover .ci .dot,.pairs a:hover .ci .f3:not(.sf){fill:var(--ink)}
h2 small{color:var(--ink-3);font-size:14px}
.ig-link{display:inline-flex;align-items:center;vertical-align:-6px;margin-left:9px;
  padding:4px;border-radius:8px;line-height:0;text-decoration:none}
.ig{width:18px;height:18px;fill:none;stroke:var(--ink-3);stroke-width:1.8}
.ig-dot{fill:var(--ink-3);stroke:none}
.ig-link:hover .ig{stroke:var(--ink)}
.ig-link:hover .ig-dot{fill:var(--ink)}
.foot-evin{margin:10px 0 0;font-size:12px;line-height:1.45;color:var(--ink-3)}
footer{padding:24px 20px 48px;margin-top:26px;border-top:1px solid var(--border);
  font-size:13.5px;color:var(--ink-3);line-height:1.9}
h3{font:400 16px/1.3 var(--sans);margin:20px 0 7px;color:var(--ink-3);
  letter-spacing:.4px;text-transform:uppercase}
h3 small{text-transform:none;letter-spacing:0}
.lede{margin:0 0 22px;font:400 18px/1.5 var(--serif);color:var(--ink-2)}
.note{margin:-2px 0 9px;font-size:13.5px;color:var(--ink-3)}
.fix{margin:30px 0 0;padding:14px 16px;background:var(--card);
  border:1px solid var(--border);border-radius:12px;font-size:14.5px;color:var(--ink-3)}
.fix a{color:var(--ink-2)}
/* The full version. A paid entry's chip is dashed — its pairings and its lab
   are the full version's — and a dashed box stands where the paid content is. */
.pairs a.lk{border-style:dashed;color:var(--ink-3)}
.locked{margin:26px 0 0;padding:14px 16px;background:var(--card);
  border:1px dashed var(--ink-3);border-radius:12px;font-size:14.5px;color:var(--ink-3)}
.locked h2{margin:0 0 6px;color:var(--ink)}
.locked p{margin:0}
@media (max-width:420px){h1{font-size:29px}th{width:44%;font-size:12px}}
"""


# The full fiche of one ingredient, for a message to the cook who works with it:
# copius.fr/fiche/<slug>/, one per id of tools/fiche-ids.json. Unlisted on purpose:
# noindex, in no sitemap, linked from no page, not in the service worker's list, and
# with no counter, since one cook per ingredient would make a counter name who opened
# it. These pages name no drink, no cook and no legendary component: the health
# message every other footer carries is left out because there is nothing here for it
# to answer. Text that would break that is dropped whole and printed, never reworded,
# and the finished page is scanned again before it is written.
FICHE_DRINK_WORDS = ("vin", "vins", "biere", "bieres", "cidre", "cidres", "champagne", "cognac", "armagnac", "calvados",
                     "porto", "madere", "xeres", "sherry", "marsala", "vermouth", "pastis", "liqueur", "liqueurs", "kirsch",
                     "rhum", "rhums", "whisky", "whiskey", "vodka", "gin", "tequila", "mezcal", "sake", "sakes", "absinthe",
                     "hydromel", "grappa", "eau-de-vie", "eaux-de-vie", "eau de vie", "eaux de vie", "alcool", "alcools",
                     "spiritueux", "aperitif", "digestif", "cocktail", "cocktails", "sommelier", "mirin", "shaoxing",
                     "sauternes", "banyuls", "pineau", "creme de cassis", "pedro ximenez", "px", "amaretto", "ale", "ales", "curacao",
                     "alcoolise", "alcoolisee", "alcoolises", "alcoolisees", "awamori", "huangjiu", "medronho", "sauvignon", "maiwein",
                     "zubrowka", "bloody mary", "gins", "mai tai", "maraschino", "cidricole", "cidricoles", "brassicole", "brassicoles",
                     "distillateur", "distillateurs", "bonne bouteille", "grande bouteille", "genepi",
                     # The guide and its distinctions, which are the restaurants' and not ours to use. « Anis étoilé » stays.
                     "michelin", "table etoilee", "tables etoilees", "chef etoile", "chefs etoiles", "restaurant etoile",
                     "restaurants etoiles", "deux etoiles", "trois etoiles")
FICHE_NOT_DRINKS = {"cornouaille", "domfront", "pays d'auge"}   # cellar entries named after a bare place
FICHE_COOKS = ("André Daguin", "Alain Passard", "Alain Senderens", "Amelia Simmons", "Apicius", "Brillat-Savarin",
               "Clément Faugier", "Fergus Henderson", "Frédéric Bau", "Georges Ohsawa", "Kawahara Toshio", "Lee Kum Sheung",
               "Mrs Beeton", "Platina", "Raymond Calvel", "Tao Huabi")   # named in the entries' text, with no chef record
FICHE_PLAIN_WORDS = {"Blanc", "Bras", "Khan", "Pic", "Point", "Roux", "White"}   # surnames that mean something else too: full names only
FICHE_SHOWN, FICHE_FOLD = 30, 40    # a longer pairing list opens on its first 30, so the doors stay in reach


def fold(s):
    s = s.translate({0x153: "oe", 0x152: "Oe", 0xe6: "ae", 0xc6: "Ae", 0x2019: "'", 0xa0: " ", 0x202f: " "})
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def fiche_scanner(rows):
    """The test a fiche's text must pass. Drinks match in any case. Names of people,
    restaurants and legendary components match as written, so « Noma » does not catch
    a word and a plain « caramel au beurre salé » is left alone. A vinegar is not a
    drink, so « vinaigre de vin » is taken out first."""
    named = json.loads((ROOT / "tools" / "fiche-data.json").read_text())
    drinks = set(FICHE_DRINK_WORDS)
    for i in rows:
        if is_alcohol(i):
            whole = fold(i["name"]["fr"]).lower()
            drinks.add(re.sub(r"\s*\(.*?\)", "", whole))
            drinks.update(x for x in re.findall(r"\((.*?)\)", whole) if len(x) > 3)
    proper = {fold(re.sub(r"\s*\(.*?\)", "", n)) for n in named["legendary"]}
    for n in [c["name"] for c in CHEFS] + named["cooks"] + list(FICHE_COOKS):
        for piece in re.sub(r"\(.*?\)|\"", "", fold(n)).split(","):
            piece = re.sub(r"^\s*(?:dit|la)\s+", "", " ".join(piece.split()))
            people = re.split(r" (?:et|and) ", piece)
            for person in people:
                if len(people) > 1 and " " not in person:   # the Jean of « Jean et Pierre Troisgros » is a first name
                    continue
                last = person.split()[-1]
                proper.update(p for p in (person, last) if " " in p or p not in FICHE_PLAIN_WORDS)
    alternatives = lambda names: "|".join(re.escape(w) for w in sorted(names, key=len, reverse=True))
    drink_re = re.compile(r"(?<!\w)(?:%s)(?!\w)" % alternatives(drinks - FICHE_NOT_DRINKS))
    proper_re = re.compile(r"(?<!\w)(?:%s)(?!\w)|\b(?:[Cc]hefs?|[Mm]ere) [A-Z]\w+" % alternatives(proper))
    vinegar = re.compile(r"vinaigres? d(?:e |')(?!lies\b)[\w-]+(?: (?:rouge|blanc|jaune|de [\w-]+))?", re.I)

    def hit(text):
        plain = vinegar.sub(" ", fold(text))
        m = drink_re.search(plain.lower()) or proper_re.search(plain)
        return m.group(0) if m else None
    return hit


def fiche_string(key):
    """One French string of the atlas, read from its own file so a fiche says what the site says."""
    block = re.search(r"^  fr: \{(.*?)^  \}", (ROOT / I18N_FILE).read_text(), re.S | re.M).group(1)
    m = re.search(r"\b%s: \"([^\"]*)\"" % key, block)
    if not m:
        sys.exit("no fr.%s in %s" % (key, I18N_FILE))
    return m.group(1)


FICHE_CSS = """.alt{font-size:17px}
.pairs span{display:inline-flex;align-items:center;background:var(--card);border:1px solid var(--border);
  border-radius:999px;padding:4px 12px;font-size:14px;color:var(--ink-2)}
summary{margin:12px 0;font-size:15px;color:var(--ink);text-decoration:underline;text-underline-offset:3px;cursor:pointer;
  list-style:none}
summary::-webkit-details-marker{display:none}
details[open] summary{display:none}
h3{text-transform:none;letter-spacing:0;font:400 18px/1.3 var(--serif);color:var(--ink);margin:24px 0 4px}
.var{margin:0 0 6px;font-size:14px;color:var(--ink-3)}
ul{margin:0 0 12px;padding-left:20px;color:var(--ink-2)}
li{margin:0 0 6px}
.form{margin:0 0 7px;font-size:13px;color:var(--ink-3)}
.doors{margin:36px 0 0;padding-top:22px;border-top:1px solid var(--border);display:grid;gap:10px}
.doors p{margin:0}
.go{display:block;min-height:46px;padding:12px 14px;border-radius:12px;text-align:center;text-decoration:none;font-size:16px}
.go-full{background:#4F5B3F;color:#FFFEFC}
.go-full:hover{background:var(--ink);color:var(--bg)}
.go-free{border:1px solid var(--border);background:var(--card);color:var(--ink)}
.then{font-size:13.5px;color:var(--ink-3);text-align:center}
footer{margin-top:18px;padding-top:16px;font-size:12.5px}
"""


def fiche_chips(ids, by_id):
    return "".join('<span><svg class="ci" viewBox="0 0 96 96" aria-hidden="true"><circle cx="48" cy="50" r="42" fill="none"/>'
                   '%s</svg>%s</span> ' % (by_id[x]["svg"], e(by_id[x]["name"]["fr"])) for x in ids)


def fiche_page(i, here, by_id, G, hit, dropped):
    t = UI["fr"]

    def said(text, where):
        if text and hit(text):
            dropped.append("%s: %s dropped, it names « %s »" % (i["id"], where, hit(text)))
            return ""
        return text

    def fit(ids, where):
        keep = [x for x in ids if x in by_id and not is_alcohol(by_id[x]) and said(by_id[x]["name"]["fr"], where + " " + x)]
        return sorted(keep, key=lambda x: (re.sub(r"\W", "", fold(by_id[x]["name"]["fr"]).lower()), x))   # ’Nduja files under N

    origin, story, tip = (said(i[k]["fr"], k) for k in ("origin", "story", "tip"))
    tastes = " · ".join(e(I18N["fr"]["flavors"].get(f, f)) for f in i["flavor"])
    rows = [(t["origin"], e(origin)), (t["season"], e("" if i["banned"] else season_text(i["season"], "fr"))),
            (t["flavour"], tastes), (t["price"], e("" if i["banned"] else i["pk"]))]
    facts = "".join("<tr><th>%s</th><td>%s</td></tr>" % (e(k), v) for k, v in rows if v)

    body = ""
    if story:
        body += "<h2>%s</h2>\n  <p>%s</p>\n" % (e(t["story"]), e(story))
    if tip:
        body += "  <h2>%s</h2>\n  <p>%s</p>\n" % (e(t["tip"]), e(tip))

    forms = ""
    for b in json.loads((ROOT / "tools" / "fiche-data.json").read_text())["trees"].get(i["id"], []):
        where = "preparation " + b["id"]
        name = said(b["name"]["fr"], where)
        technique = said(b["technique"]["fr"], where + " technique")
        if not name or not technique:
            continue
        variety = said(b["variety"]["fr"], where + " variety")
        tips = [x for x in (said(p["fr"], where + " tip") for p in b.get("tips", [])) if x]
        pairs = fit(b.get("pairs", []), where + " pairing")
        forms += "  <h3>%s</h3>\n" % e(name)
        if variety:
            forms += '  <p class="var">%s</p>\n' % e(variety)
        forms += "  <p>%s</p>\n" % e(technique)
        if tips:
            forms += "  <ul>%s</ul>\n" % "".join("<li>%s</li>" % e(x) for x in tips)
        if pairs:
            forms += '  <p class="form">%s</p>\n  <p class="pairs">%s</p>\n' % (e(fiche_string("pairsInForm")), fiche_chips(pairs, by_id))
    if forms:
        body += "  <h2>%s</h2>\n%s" % (e(fiche_string("preparations")), forms)

    partners = fit(G["partners"][i["id"]], "pairing")
    if partners:
        body += '  <h2>%s <small>%d</small></h2>\n' % (e(fiche_string("pairsWith")), len(partners))
        fold_it = len(partners) > FICHE_FOLD
        head = partners[:FICHE_SHOWN] if fold_it else partners
        body += '  <p class="pairs">%s</p>\n' % fiche_chips(head, by_id)
        if fold_it:
            body += '  <details><summary>%s</summary><p class="pairs">%s</p></details>\n' % (
                e(fiche_string("morePairs").replace("%d", str(len(partners)))), fiche_chips(partners[FICHE_SHOWN:], by_id))

    days = int(re.search(r"var TRIAL_DAYS = (\d+);", (ROOT / "js" / "app.js").read_text()).group(1))
    price = fiche_string("fullPrice")
    cta = fiche_string("trialCta").replace("{d} ", "%d " % days) if days else fiche_string("subCta")
    then = fiche_string("trialThen").replace("{d} ", "%d " % days).replace("{price}", price) if days else price

    name = i["name"]["fr"]
    doc = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
%(og)s
<link rel="stylesheet" href="../../css/page.css?v=%(v)d">
<script src="../../js/smooth.js?v=%(v)d" defer></script>
<style>%(css)s</style>
</head>
<body>
<header><a class="home" href="../../">Copius</a></header>
<main>
  <figure><img src="../../img/%(id)s.svg?v=%(v)d" alt="%(alt)s" width="104" height="104" decoding="async"></figure>
  <h1>%(name)s</h1>
  <p class="alt">%(latin)s</p>
  <table>%(facts)s</table>
  %(body)s
  <section class="doors">
    <p>Cette fiche vient de la version complète de Copius.</p>
    <a class="go go-full" href="../../commande/?lang=fr">%(cta)s <span aria-hidden="true">→</span></a>
    <p class="then">%(then)s</p>
    <a class="go go-free" href="../../%(app)s">Ouvrir la version gratuite</a>
  </section>
</main>
<footer>%(legal)s<br>Copius, <a href="https://nokime.fr/">%(tool)s</a></footer>
<script src="../../js/page.js?v=%(v)d" defer></script>
</body>
</html>
""" % {"title": e("%s · Copius" % name), "desc": e(story_desc(story) if story else name),
       "og": head_extra(e("%s · Copius" % name), e(story_desc(story) if story else name), here, "fr"),
       "v": VERSION, "css": FICHE_CSS, "id": i["id"], "alt": e(t["altImg"] % name), "name": e(name),
       "latin": "<i>%s</i>" % e(i["latin"]) if i["latin"] else "", "facts": facts, "body": body,
       "cta": e(cta), "then": e(then), "app": APP, "legal": legal_links("../../", "fr"), "tool": e(t["tool"])}

    text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(style|script|svg)\b.*?</\1>", " ", doc, flags=re.S)))
    if hit(text):
        sys.exit("fiche %s: the finished page still names « %s »" % (i["id"], hit(text)))
    return doc, len(partners), len(G["partners"][i["id"]]) - len(partners)


def build_fiches(rows, G):
    # id -> address. The address is written down, not derived from the name: renaming
    # an ingredient must not break a link already sent to a cook.
    slugs = json.loads((ROOT / "tools" / "fiche-ids.json").read_text())
    by_id = {i["id"]: i for i in rows}
    hit = fiche_scanner(rows)
    shutil.rmtree(ROOT / "fiche", ignore_errors=True)
    dropped = []
    if len(set(slugs.values())) != len(slugs):
        sys.exit("tools/fiche-ids.json: two ingredients share an address")
    for x, slug in slugs.items():
        if x not in by_id:
            sys.exit("tools/fiche-ids.json: no such ingredient: %s" % x)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            sys.exit("tools/fiche-ids.json: bad address for %s: %s" % (x, slug))
        i = by_id[x]
        if is_alcohol(i) or hit(i["name"]["fr"]):
            sys.exit("tools/fiche-ids.json: %s cannot have a fiche, its name names a drink or a cook" % x)
        doc, shown, removed = fiche_page(i, "%s/fiche/%s/" % (SITE, slug), by_id, G, hit, dropped)
        out = ROOT / "fiche" / slug
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(doc)
        print("fiche/%s/ — %d pairings, %d left out, %d bytes" % (slug, shown, removed, len(doc.encode())))
    for d in dropped:
        print("  " + d)


def main():
    global I18N, CAT_ORDER, VERSION, FREE
    I18N, CAT_ORDER = load_i18n()
    if "--fiches" in sys.argv:   # only the fiches: seconds, against the ~4,000 files of a whole build
        VERSION = version()
        rows, FREE = load()
        build_fiches(rows, link_graph(rows))
        return
    VERSION = version()
    rows, FREE = load()
    stray = sorted(INDEX_KEEP - {i["id"] for i in rows}) + sorted(DISH_KEEP - {d["id"] for d in DISHES})
    if stray:
        sys.exit("tools/index-keep.json: no such entry or dish: %s" % ", ".join(stray))
    by_id = {i["id"]: i for i in rows}
    count = (len(rows), len({i["cat"] for i in rows}))
    G = link_graph(rows)

    for d in ("i", "fr"):
        shutil.rmtree(ROOT / d, ignore_errors=True)
    (ROOT / "css").mkdir(exist_ok=True)
    (ROOT / "css" / "page.css").write_text(CSS)

    art = ROOT / "img"
    shutil.rmtree(art, ignore_errors=True)
    art.mkdir(exist_ok=True)
    for i in rows:
        (art / ("%s.svg" % i["id"])).write_text(art_file(i))

    written = 0
    for i in rows:
        for lang in ("en", "fr"):
            out = ROOT / ("i/%s" % i["id"] if lang == "en" else "fr/i/%s" % i["id"])
            out.mkdir(parents=True, exist_ok=True)
            put(out, page(i, lang, by_id, count, G))
            written += 1

    put(ROOT / "i", index_page(rows, "en"))
    put(ROOT / "fr" / "i", index_page(rows, "fr"))

    # Twelve pages built from the one field an encyclopaedia does not carry.
    shutil.rmtree(ROOT / "season", ignore_errors=True)
    shutil.rmtree(ROOT / "fr" / "saison", ignore_errors=True)
    months = 0
    for m in range(1, 13):
        for lang in ("en", "fr"):
            out = (ROOT / "season" / SLUG["en"][m] if lang == "en"
                   else ROOT / "fr" / "saison" / SLUG["fr"][m])
            out.mkdir(parents=True, exist_ok=True)
            put(out, season_page(m, lang, rows))
            months += 1
    put(ROOT / "season", season_index("en", rows))
    put(ROOT / "fr" / "saison", season_index("fr", rows))

    # The plates, as teasers: name, year, cook and ingredients are public.
    shutil.rmtree(ROOT / "dish", ignore_errors=True)
    shutil.rmtree(ROOT / "fr" / "plat", ignore_errors=True)
    dishes = 0
    for d in DISHES:
        for lang in ("en", "fr"):
            out = (ROOT / "dish" / d["id"] if lang == "en"
                   else ROOT / "fr" / "plat" / d["id"])
            out.mkdir(parents=True, exist_ok=True)
            put(out, dish_page(d, lang, by_id))
            dishes += 1
    if DISHES:
        put(ROOT / "dish", dish_index("en", by_id))
        put(ROOT / "fr" / "plat", dish_index("fr", by_id))

    # The cooks, as facts pages. No ingredient page links here (v1): their
    # lastmod must not move.
    shutil.rmtree(ROOT / "chef", ignore_errors=True)
    shutil.rmtree(ROOT / "fr" / "chef", ignore_errors=True)
    dish_by_id = {d["id"]: d for d in DISHES}
    chefs = 0
    for c in CHEFS:
        for lang in ("en", "fr"):
            out = (ROOT / "chef" / c["id"] if lang == "en"
                   else ROOT / "fr" / "chef" / c["id"])
            out.mkdir(parents=True, exist_ok=True)
            put(out, chef_page(c, lang, by_id, dish_by_id))
            chefs += 1
    if CHEFS:
        put(ROOT / "chef", chef_index("en"))
        put(ROOT / "fr" / "chef", chef_index("fr"))

    build_fiches(rows, G)

    # A sitemap is how 3,714 pages get discovered without a link from anywhere.
    urls = ["%s/" % SITE, "%s/i/" % SITE, "%s/fr/i/" % SITE, "%s/about/" % SITE,
            "%s/confidentialite/" % SITE, "%s/cgv/" % SITE,
            "%s/season/" % SITE, "%s/fr/saison/" % SITE]
    if DISHES:
        urls += ["%s/dish/" % SITE, "%s/fr/plat/" % SITE]
        for d in DISHES:
            urls += [dish_url(d["id"], "en"), dish_url(d["id"], "fr")]
    if CHEFS:
        urls += ["%s/chef/" % SITE, "%s/fr/chef/" % SITE]
        for c in CHEFS:
            urls += [chef_url(c["id"], "en"), chef_url(c["id"], "fr")]
    for m in range(1, 13):
        urls += ["%s/season/%s/" % (SITE, SLUG["en"][m]),
                 "%s/fr/saison/%s/" % (SITE, SLUG["fr"][m])]
    for i in rows:
        urls += ["%s/i/%s/" % (SITE, i["id"]), "%s/fr/i/%s/" % (SITE, i["id"])]
    # The noindex pages get a sitemap of their own: Google reads a noindex only when
    # it fetches the page again, and a fresh <lastmod> is what sends it back. It is
    # also the list tools/ghpages-stubs.py needs beside sitemap.xml.
    dated = lastmods(urls)
    for name, keep in (("sitemap.xml", True), ("sitemap-noindex.xml", False)):
        (ROOT / name).write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join("<url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (u, d) for u, d in dated if indexed(u) == keep)
            + "</urlset>\n")
    shown = sum(1 for u in urls if indexed(u))

    paid = sum(1 for i in rows if i["id"] not in FREE)
    print('{"ingredientPages": %d, "free": %d, "paid": %d, "seasonPages": %d, "dishPages": %d, '
          '"chefPages": %d, "indexes": %d, "sitemapUrls": %d, "noindexUrls": %d, "indexable": %s}'
          % (written, len(rows) - paid, paid, months, dishes, chefs,
             4 + (2 if DISHES else 0) + (2 if CHEFS else 0), shown, len(urls) - shown,
             "true" if INDEXABLE else "false"))
    if not INDEXABLE:
        print("# every page carries noindex — flip INDEXABLE in this file when the atlas opens")


if __name__ == "__main__":
    main()
