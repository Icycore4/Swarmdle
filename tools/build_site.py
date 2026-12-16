#!/usr/bin/env python3
"""Builds the Bee Swarmdle combo guide: /combos/, one page per combo, one page per bee,
plus sitemap.xml, robots.txt, llms.txt, 404.html and site.webmanifest.

Run from the repository root:  python3 tools/build_site.py
Data: data/combos.json (combo shapes, from hive-combos.mixante.workers.dev) and data/bees.json.
"""
import json, html, re, math, os, shutil, datetime

SITE = "https://swarmdle.xyz"
TODAY = datetime.date.today().isoformat()
COMBOS = json.load(open("data/combos.json"))
BEES = json.load(open("data/bees.json"))
RORDER = ["Common", "Rare", "Epic", "Legendary", "Mythic", "Event"]
RCOL = {"Common": "#ae792f", "Rare": "#dcdde4", "Epic": "#f5d010", "Legendary": "#4bf6e0", "Mythic": "#bda4ff", "Event": "#9eea6a"}
SOURCE = "https://hive-combos.mixante.workers.dev"
e = lambda s: html.escape(str(s), quote=True)
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
for c in COMBOS:
    c["slug"] = slug(c["name"])
    c["bees"] = [s["bee"] for s in c["slots"]]
    c["gifted"] = any(s["gifted"] for s in c["slots"])

def bee_word(n):
    return f"{n} Bee"

def plain_effect(c):
    return " ".join(x.strip(" •") for x in c["effect"].split("\n") if x.strip(" •"))

def needs(c):
    """One sentence on what the combo needs, in plain words."""
    counts = {}
    for b in c["bees"]:
        counts[b] = counts.get(b, 0) + 1
    parts = [f"{k} {bee_word(b)}s" if k > 1 else f"1 {bee_word(b)}" for b, k in counts.items()]
    s = f"{len(c['bees'])} bees: " + ", ".join(parts)
    extra = []
    if c["gifted"]:
        g = [s_["bee"] for s_ in c["slots"] if s_["gifted"]]
        extra.append("every bee gifted" if len(g) == len(c["slots"]) else "gifted " + ", ".join(g))
    if c["mutation"]:
        extra.append(f"every bee with the {c['mutation']} mutation")
    return s + (" (" + "; ".join(extra) + ")" if extra else "")

# ---------- hex shape drawing (same geometry as the game: columns, even columns half a hex higher) ----------
def up(c, r):
    return r * 2 + 1 if c % 2 == 0 else r * 2

def shape_svg(c, R=34, label=True, cls="shape"):
    A = R * math.sqrt(3) / 2
    pts = [((s["c"] - 1) * 1.5 * R, -up(s["c"], s["r"]) * A, s) for s in c["slots"]]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    pad = 4
    x0, y0 = min(xs) - R - pad, min(ys) - A - pad
    w, h = max(xs) - min(xs) + 2 * R + 2 * pad, max(ys) - min(ys) + 2 * A + 2 * pad + (14 if label else 0)
    hexp = lambda x, y, r: " ".join(f"{x + r * math.cos(math.pi / 3 * i):.1f},{y + r * math.sin(math.pi / 3 * i):.1f}" for i in range(6))
    out = [f'<svg class="{cls}" viewBox="{x0:.1f} {y0:.1f} {w:.1f} {h:.1f}" role="img" aria-label="{e(c["name"])} shape: {e(", ".join(c["bees"]))}">',
           f'<defs><clipPath id="hx" clipPathUnits="objectBoundingBox"><polygon points="{hexp(.5, .5, .55)}"/></clipPath></defs>']
    for x, y, s in pts:
        b = BEES[s["bee"]]
        out.append(f'<polygon points="{hexp(x, y, R)}" fill="{"#ffd509" if s["gifted"] else RCOL[b["rarity"]]}"/>')
        out.append(f'<polygon points="{hexp(x, y, R * .84)}" fill="{RCOL[b["rarity"]]}"/>')
        sz = R * 1.5
        out.append(f'<image href="/img/bees/{s["bee"].lower()}.webp" x="{x - sz / 2:.1f}" y="{y - sz / 2:.1f}" width="{sz:.1f}" height="{sz:.1f}" clip-path="url(#hx)"><title>{e(s["bee"])}{" (gifted)" if s["gifted"] else ""}</title></image>')
        if label:
            out.append(f'<text x="{x:.1f}" y="{y + A + 11:.1f}" text-anchor="middle" font-size="10" fill="#e8ecf3" font-family="Pixelify Sans, monospace">{e(s["bee"])}</text>')
    out.append("</svg>")
    return "".join(out)

# ---------- page shell ----------
FONTS = '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Press+Start+2P&family=Pixelify+Sans:wght@400;500;600&display=swap" rel="stylesheet">'
ICONS = '<link rel="icon" type="image/png" sizes="48x48" href="/icon-48.png?v=4"><link rel="icon" type="image/png" sizes="96x96" href="/icon-96.png?v=4"><link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png?v=4"><link rel="icon" href="/favicon.ico?v=4" sizes="any"><link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png?v=4"><link rel="manifest" href="/site.webmanifest"><meta name="theme-color" content="#151b25">'
LOGO = '<svg width="26" height="26" viewBox="0 0 15 15" shape-rendering="crispEdges" aria-hidden="true"><rect width="15" height="15" fill="#8b5cf6"/><g fill="#e8f4ff"><rect x="2" y="1" width="4" height="3"/><rect x="9" y="1" width="4" height="3"/></g><rect x="3" y="4" width="9" height="9" fill="#1b1b1b"/><g fill="#ffd21f"><rect x="4" y="5" width="7" height="2"/><rect x="4" y="9" width="7" height="2"/></g><rect x="4" y="7" width="7" height="2" fill="#1b1b1b"/><g fill="#fff"><rect x="5" y="5" width="1" height="1"/><rect x="9" y="5" width="1" height="1"/></g><rect x="7" y="13" width="1" height="2" fill="#1b1b1b"/></svg>'

def page(path, title, desc, body, crumbs=(), jsonld=(), ogimg="/og.png"):
    url = SITE + path
    ld = list(jsonld)
    if crumbs:
        ld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + p} for i, (n, p) in enumerate(crumbs)]})
    crumb_html = ""
    if crumbs:
        crumb_html = '<nav class="crumbs" aria-label="Breadcrumb">' + " › ".join(
            f'<a href="{p}">{e(n)}</a>' if i < len(crumbs) - 1 else f"<span>{e(n)}</span>" for i, (n, p) in enumerate(crumbs)) + "</nav>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta property="og:type" content="website"><meta property="og:site_name" content="Bee Swarmdle">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}{ogimg}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{e(title)}"><meta name="twitter:description" content="{e(desc)}"><meta name="twitter:image" content="{SITE}{ogimg}">
{ICONS}
{FONTS}
<link rel="stylesheet" href="/assets/guide.css">
{"".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)}
</head>
<body>
<header class="top"><a class="brand" href="/">{LOGO}Bee Swarmdle</a><nav><a href="/">Play</a><a href="/combos/">Combos</a><a href="/bees/">Bees</a></nav></header>
<main>
{crumb_html}
{body}
<section class="cta"><h2>Can you rebuild today's hive?</h2><p>Bee Swarmdle is a free daily puzzle: work out the hidden hive combos in 6 tries.</p><a class="btn" href="/">Play Bee Swarmdle</a></section>
</main>
<footer><p>Bee Swarmdle is a free fan-made puzzle and guide. It is not affiliated with Onett, Bee Swarm Simulator or Roblox. Combo data from <a href="{SOURCE}" rel="nofollow">hive-combos.mixante.workers.dev</a>; last updated {TODAY}.</p><p><a href="/">Play</a> · <a href="/combos/">All hive combos</a> · <a href="/bees/">Bees</a></p></footer>
</body>
</html>
"""

def write(path, text):
    full = path.lstrip("/") + ("index.html" if path.endswith("/") else "")
    os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
    open(full, "w").write(text)

def bee_chip(n, gifted=False):
    b = BEES[n]
    return (f'<a class="chip" href="/bees/{slug(n)}/"><img src="/img/bees/{n.lower()}.webp" alt="" width="28" height="28" loading="lazy" style="border-color:{RCOL[b["rarity"]]}">'
            f'{e(n)}{" ★" if gifted else ""}</a>')

# ---------- combo pages ----------
urls = [("/", "daily", "1.0"), ("/combos/", "weekly", "0.9"), ("/bees/", "weekly", "0.7")]
for c in COMBOS:
    path = f"/combos/{c['slug']}/"
    eff = plain_effect(c)
    related = sorted({o["name"]: o for o in COMBOS if o is not c and set(o["bees"]) & set(c["bees"])}.values(), key=lambda o: -len(set(o["bees"]) & set(c["bees"])))[:8]
    rows = "".join(f'<tr><td>{bee_chip(s["bee"], s["gifted"])}</td><td>{e(BEES[s["bee"]]["rarity"])}</td><td>{e(BEES[s["bee"]]["color"])}</td><td>{"Yes" if s["gifted"] else "No"}</td></tr>' for s in c["slots"])
    q1 = f"How do you get the {c['name']} hive combo in Bee Swarm Simulator?"
    a1 = f"Place {needs(c)} in your hive in the exact shape shown on this page. The shape can sit anywhere in the hive but is not rotated."
    q2 = f"What does the {c['name']} hive combo do?"
    a2 = f"{c['name']} gives: {eff}"
    faq = [(q1, a1), (q2, a2)]
    body = f"""<article>
<h1>{e(c["name"])} <small>hive combo</small></h1>
<p class="lead"><strong>{e(c["name"])}</strong> is a Bee Swarm Simulator hive combo that needs {e(needs(c))}. Effect: {e(eff)}</p>
<div class="combo-hero">{shape_svg(c, 40)}<div class="effect"><h2>Effect</h2><p>{"<br>".join(e(x.strip(" •")) for x in c["effect"].split(chr(10)) if x.strip(" •"))}</p>{f'<p class="note">Every bee needs the <b>{e(c["mutation"])}</b> mutation.</p>' if c["mutation"] else ""}{'<p class="note">★ = must be gifted.</p>' if c["gifted"] else ""}</div></div>
<h2>Bees needed</h2>
<div class="scroll"><table><thead><tr><th>Bee</th><th>Rarity</th><th>Colour</th><th>Gifted</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>How to place it</h2>
<p>Hive combos depend on where bees sit. Copy the shape above exactly: bees in the same column stack vertically, and neighbouring columns are offset by half a hex, just like the hive. The whole shape can be moved anywhere in the hive, but it can't be rotated or mirrored.</p>
<h2>Questions</h2>
{"".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in faq)}
{f'<h2>Related combos</h2><ul class="grid">' + "".join(f'<li><a href="/combos/{o["slug"]}/">{shape_svg(o, 18, False, "mini")}<b>{e(o["name"])}</b><span>{e(", ".join(o["bees"]))}</span></a></li>' for o in related) + "</ul>" if related else ""}
</article>"""
    ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}]
    title = f"{c['name']} Hive Combo – Bees, Shape & Effect | Bee Swarm Simulator"
    desc = f"{c['name']} hive combo in Bee Swarm Simulator: needs {needs(c)}. Effect: {eff}"[:300]
    write(path, page(path, title, desc, body, [("Bee Swarmdle", "/"), ("Hive combos", "/combos/"), (c["name"], path)], ld))
    urls.append((path, "monthly", "0.7"))

# ---------- combos hub ----------
cards = "".join(
    f'<li data-s="{e((c["name"] + " " + " ".join(c["bees"]) + " " + c["effect"]).lower())}"><a href="/combos/{c["slug"]}/">{shape_svg(c, 18, False, "mini")}<b>{e(c["name"])}</b><span>{e(", ".join(c["bees"]))}</span><em>{e(plain_effect(c))}</em></a></li>'
    for c in sorted(COMBOS, key=lambda c: c["name"].lower()))
hub_faq = [
    ("What are hive combos in Bee Swarm Simulator?", f"Hive combos are bonuses you get by placing specific bees in a specific shape in your hive. There are {len(COMBOS)} combos listed here, each with its own bees, shape and effect."),
    ("Do hive combos need gifted bees?", f"Some do. {sum(1 for c in COMBOS if c['gifted'])} of the {len(COMBOS)} combos need one or more gifted bees, and {sum(1 for c in COMBOS if c['mutation'])} need every bee to have a specific mutation. Each combo page says exactly what is needed."),
    ("Can a hive combo be rotated?", "No. The shape has to match exactly as shown, but it can be placed anywhere in the hive."),
    ("How many bees does a hive combo need?", f"Between {min(len(c['bees']) for c in COMBOS)} and {max(len(c['bees']) for c in COMBOS)} bees. Most combos use 3."),
]
hub = f"""<h1>All {len(COMBOS)} Bee Swarm Simulator hive combos</h1>
<p class="lead">Every hive combo with the bees it needs, the exact shape to place them in, and its effect. Tap a combo for the full layout, or search by combo name, bee or effect.</p>
<label class="search"><span>Search</span><input id="q" type="search" placeholder="e.g. Bucko, Mythic, Bomb" autocomplete="off"></label>
<p id="count" class="note">{len(COMBOS)} combos</p>
<ul class="grid" id="list">{cards}</ul>
<h2>Hive combo questions</h2>
{"".join(f"<h3>{e(q)}</h3><p>{e(a)}</p>" for q, a in hub_faq)}
<script>{{const q=document.getElementById("q"),li=[...document.querySelectorAll("#list li")],n=document.getElementById("count");q.addEventListener("input",()=>{{const t=q.value.trim().toLowerCase();let k=0;li.forEach(l=>{{const s=!t||l.dataset.s.includes(t);l.hidden=!s;k+=s}});n.textContent=k+" combos"}})}}</script>"""
hub_ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in hub_faq]},
          {"@context": "https://schema.org", "@type": "ItemList", "name": "Bee Swarm Simulator hive combos", "numberOfItems": len(COMBOS),
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": c["name"], "url": f"{SITE}/combos/{c['slug']}/"} for i, c in enumerate(sorted(COMBOS, key=lambda c: c["name"].lower()))]}]
write("/combos/", page("/combos/", f"All {len(COMBOS)} Hive Combos – Bee Swarm Simulator Combo List & Shapes",
                       f"Complete list of all {len(COMBOS)} Bee Swarm Simulator hive combos: the bees each one needs, the exact hive shape, gifted and mutation requirements, and every effect.",
                       hub, [("Bee Swarmdle", "/"), ("Hive combos", "/combos/")], hub_ld))

# ---------- bee pages ----------
names = sorted(BEES, key=lambda n: (RORDER.index(BEES[n]["rarity"]), n))
for n in names:
    b = BEES[n]
    used = [c for c in COMBOS if n in c["bees"]]
    path = f"/bees/{slug(n)}/"
    lst = "".join(f'<li><a href="/combos/{c["slug"]}/">{shape_svg(c, 18, False, "mini")}<b>{e(c["name"])}</b><span>{e(", ".join(c["bees"]))}</span><em>{e(plain_effect(c))}</em></a></li>' for c in used)
    q = f"Which hive combos use the {n} Bee?"
    a = (f"The {n} Bee is in {len(used)} hive combo{'s' if len(used) != 1 else ''}: " + ", ".join(c["name"] for c in used) + ".") if used else f"The {n} Bee is not in any hive combo listed here."
    body = f"""<h1><img class="beeimg" src="/img/bees/{n.lower()}.webp" alt="{e(n)} Bee face" width="72" height="72" style="border-color:{RCOL[b['rarity']]}">{e(n)} Bee <small>hive combos</small></h1>
<p class="lead">The {e(n)} Bee is a {e(b['rarity'])}, {e(b['color'].lower())} bee in Bee Swarm Simulator. {e(a)}</p>
{f'<ul class="grid">{lst}</ul>' if used else ""}
<h2>Questions</h2><h3>{e(q)}</h3><p>{e(a)}</p>"""
    ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}]}]
    write(path, page(path, f"{n} Bee Hive Combos ({len(used)}) – Bee Swarm Simulator",
                     f"{a} See each combo's shape, bees and effect.", body, [("Bee Swarmdle", "/"), ("Bees", "/bees/"), (f"{n} Bee", path)], ld))
    urls.append((path, "monthly", "0.5"))

bee_cards = "".join(
    f'<li><a href="/bees/{slug(n)}/"><img src="/img/bees/{n.lower()}.webp" alt="" width="56" height="56" loading="lazy" style="border-color:{RCOL[BEES[n]["rarity"]]}"><b>{e(n)} Bee</b><span>{e(BEES[n]["rarity"])} · {e(BEES[n]["color"])} · {sum(1 for c in COMBOS if n in c["bees"])} combos</span></a></li>'
    for n in names)
write("/bees/", page("/bees/", "Bee Swarm Simulator Bees and Their Hive Combos",
                     f"All {len(BEES)} Bee Swarm Simulator bees with rarity, colour and every hive combo each bee is part of.",
                     f'<h1>Bees and their hive combos</h1><p class="lead">Pick a bee to see every hive combo it belongs to.</p><ul class="grid bees">{bee_cards}</ul>',
                     [("Bee Swarmdle", "/"), ("Bees", "/bees/")]))

# ---------- 404, sitemap, robots, llms.txt, manifest ----------
open("404.html", "w").write(page("/404.html", "Page not found | Bee Swarmdle", "This page doesn't exist.",
                                 '<h1>Page not found</h1><p class="lead">That page doesn\'t exist. Try the <a href="/combos/">hive combo list</a> or play today\'s puzzle.</p>').replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex">'))
open("sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                               "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{TODAY}</lastmod><changefreq>{f}</changefreq><priority>{pr}</priority></url>\n" for p, f, pr in urls) + "</urlset>\n")
open("robots.txt", "w").write(f"""# Everyone, including AI search and answer engines, is welcome to read this site.
User-agent: *
Allow: /

Sitemap: {SITE}/sitemap.xml
""")
open("llms.txt", "w").write(f"""# Bee Swarmdle

> Bee Swarmdle ({SITE}) is a free daily browser puzzle game for Bee Swarm Simulator fans, plus a complete guide to the game's hive combos. Players rebuild hidden hive combos on a small hexagon hive in 6 tries; Easy hides 1 combo, Medium 2, Hard 3, and Unlimited is endless. No account is needed. It is also known as Bee Wordle, Bee Swarm Wordle or Beedle: a bee hex puzzle, a bit like Krillion, for Bee Swarm Simulator.

## Guide
- [All {len(COMBOS)} hive combos]({SITE}/combos/): every Bee Swarm Simulator hive combo with its bees, exact shape, gifted/mutation requirements and effect.
- [Bees and their combos]({SITE}/bees/): which hive combos each of the {len(BEES)} bees belongs to.

## Game
- [Play Bee Swarmdle]({SITE}/): daily Easy, Medium and Hard puzzles, Unlimited mode, leaderboards, levels and bee profile icons.

## Notes
- Fan-made; not affiliated with Onett, Bee Swarm Simulator or Roblox.
- Combo data from {SOURCE}.
""")
json.dump({"name": "Bee Swarmdle", "short_name": "Swarmdle", "description": "Daily Bee Swarm Simulator hive combo puzzle.", "start_url": "/", "display": "standalone",
           "background_color": "#0f141c", "theme_color": "#151b25",
           "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"}]},
          open("site.webmanifest", "w"), indent=1)
print(f"built {len(COMBOS)} combo pages, {len(BEES)} bee pages, {len(urls)} sitemap urls")
