#!/usr/bin/env python3
"""Build the Manic Medic static site from content/*.json.

Run from the repository root:  python3 tools/build.py
Writes: index.html, news/*, category/*, about/*, 404.html, feed.xml,
sitemap.xml and llms.txt. cpd/index.html is left alone.
Standard library only.
"""
import json
import pathlib
import re
import shutil
from datetime import datetime
from email.utils import format_datetime
from html import escape as esc

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://manicmedic.com"
SITE = "Manic Medic"
TAGLINE = "Healthcare news from around the world, with the sources"

CATEGORIES = {
    "global-health": ("Global health", "Outbreaks, vaccines, guidelines and public health news from around the world."),
    "ai-in-medicine": ("AI in medicine", "How artificial intelligence is being used, tested and regulated in healthcare."),
    "cancer": ("Cancer", "Screening, diagnosis and treatment research and news."),
    "heart-chronic": ("Heart & chronic disease", "Cardiovascular disease, diabetes, obesity and long-term conditions."),
    "mental-health": ("Mental health", "Data, services and policy on mental health worldwide."),
    "health-systems": ("Health systems & policy", "Hospitals, workforce, funding and the way care is organised."),
    "prehospital": ("Prehospital & emergency", "Paramedic, ambulance and emergency care research and news."),
    "drugs-devices": ("Drugs & devices", "Regulatory decisions, approvals and new treatments."),
    "pregnancy-obstetrics": ("Pregnancy & obstetrics", "Antenatal care, pre-eclampsia, birth, midwifery and maternal health research and policy."),
    "newborn": ("Newborn & neonatal", "Preterm birth, neonatal intensive care, kangaroo mother care and the first month of life."),
    "womens-health": ("Women's health & gynaecology", "Gynaecology, endometriosis, menopause, fertility and screening."),
    "child-adolescent": ("Children & adolescents", "Paediatrics, child development, school-age and teenage health."),
    "ageing": ("Ageing & aged care", "Older people's health, dementia, falls, geriatrics and aged care services."),
    "palliative": ("Palliative & end of life", "Palliative care, hospice, symptom relief and end-of-life care at every age."),
    "allied-health": ("Allied health", "Physiotherapy, occupational therapy, speech pathology, podiatry, dietetics, chiropractic and rehabilitation."),
    "nursing": ("Nursing & midwifery", "Nurses, midwives, workforce, education and practice."),
    "imaging": ("Medical imaging", "Radiology, sonography and ultrasound, radiography, nuclear medicine and AI in imaging."),
    "dentistry": ("Dentistry & oral health", "Dentists, dental hygiene, oral disease, public oral health and dental policy."),
}

GROUPS = [
    ("Across the whole of life", ["pregnancy-obstetrics", "newborn", "child-adolescent", "womens-health", "ageing", "palliative"]),
    ("Professions and services", ["allied-health", "nursing", "imaging", "dentistry", "prehospital", "health-systems"]),
    ("Conditions, research and regulation", ["global-health", "cancer", "heart-chronic", "mental-health", "ai-in-medicine", "drugs-devices"]),
]

ARCHIVE_FROM = 2027  # the archive starts with 2027; 2026 stories stay on the homepage and topic pages

DISCLAIMER = ("Manic Medic summarises published news and research for general information. It is not medical advice "
              "and does not replace clinical judgement, local protocols or advice from a health professional. "
              "Always check the original sources.")

LOGO = ("<svg width='30' height='30' viewBox='0 0 100 100' aria-hidden='true'><rect width='100' height='100' rx='24' fill='#18263c'/>"
        "<polyline points='12,56 34,56 42,34 52,74 60,46 66,56 88,56' fill='none' stroke='#ffc72c' stroke-width='8' "
        "stroke-linecap='round' stroke-linejoin='round'/></svg>")


def load_stories():
    stories = []
    for p in sorted((ROOT / "content").glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        s["dt"] = datetime.strptime(s["date"], "%Y-%m-%d")
        stories.append(s)
    stories.sort(key=lambda s: (-s["dt"].toordinal(), s.get("rank", 99)))
    return stories


def slugify(x):
    return re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-")


def crumbs_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}


def tag_map(stories):
    m = {}
    for s in stories:
        for tg in s.get("tags", []):
            m.setdefault(slugify(tg), (tg, []))[1].append(s)
    return m


def tag_pages(stories):
    """Tags with two or more stories get their own page, so no thin pages are published."""
    return {k: v for k, v in tag_map(stories).items() if len(v[1]) >= 2}


def cpd_minutes(s):
    """Suggested claimable CPD time: reading the summary (200 wpm) plus about 4 minutes per source checked, to the nearest 5, minimum 15."""
    if s.get("cpd_minutes"):
        return s["cpd_minutes"]
    words = sum(len(x.split()) for x in [s["standfirst"], s["matters"]] + s["points"] + s["body"])
    raw = words / 200 + 4 * len(s["sources"])
    return max(15, int(round(raw / 5.0)) * 5)


def nice_date(dt):
    return f"{dt.day} {dt.strftime('%B %Y')}"


def head(title, desc, canonical, og_type="website", jsonld=None, depth=0, feed=None):
    prefix = "../" * depth
    lds = jsonld if isinstance(jsonld, list) else ([jsonld] if jsonld else [])
    ld = "".join(f'\n  <script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in lds)
    extra_feed = f'\n  <link rel="alternate" type="application/rss+xml" title="{esc(feed[0], quote=True)}" href="{feed[1]}">' if feed else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="msvalidate.01" content="FB4460FD8FEEBB896032B8892087FCF6">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc, quote=True)}">
  <link rel="canonical" href="{canonical}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="{SITE}">
  <meta property="og:title" content="{esc(title, quote=True)}">
  <meta property="og:description" content="{esc(desc, quote=True)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{BASE}/colin.webp">
  <meta name="twitter:card" content="summary">
  <meta name="theme-color" content="#0f1b2d">
  <link rel="alternate" type="application/rss+xml" title="{SITE}" href="{BASE}/feed.xml">{extra_feed}
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='24' fill='%230f1b2d'/><polyline points='12,56 34,56 42,34 52,74 60,46 66,56 88,56' fill='none' stroke='%23ffc72c' stroke-width='8' stroke-linecap='round' stroke-linejoin='round'/></svg>">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/assets/style.css">{ld}
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
"""


def header(current=""):
    items = [("/", "News", "home"), ("/topics/", "Topics", "topics"),
             ("/cpd/", "CPD templates", "cpd"), ("/about/", "About", "about")]
    if current in CATEGORIES:
        current = "topics"
    lis = ""
    for href, label, key in items:
        cur = ' aria-current="page"' if key == current else ""
        lis += f'<li><a href="{href}"{cur}>{esc(label)}</a></li>'
    return f"""  <header class="site">
    <div class="wrap nav">
      <a class="brand" href="/" aria-label="{SITE} home">{LOGO}<span>MANIC MEDIC</span></a>
      <nav aria-label="Main"><ul>{lis}</ul></nav>
    </div>
  </header>
"""


def footer():
    cats = '<a href="/topics/">All topics</a>' + ('<a href="/archive/">Archive</a>' if archive_years() else "")
    return f"""  <footer class="site">
    <div class="wrap">
      <nav aria-label="Footer"><a href="/">News</a>{cats}<a href="/cpd/">CPD templates</a><a href="/about/">About</a><a href="/editorial-policy/">Editorial policy</a><a href="/feed.xml">RSS</a></nav>
      <p class="disc">{esc(DISCLAIMER)}</p>
      <p>&copy; 2026 Manic Medic. <a href="https://colinbamforth.com" rel="noopener">Colin Bamforth</a> &middot; <a href="https://boundtext.com" rel="noopener">Bound Text Publishing</a> &middot; <a href="https://www.youtube.com/@RealAmbulanceCalls" rel="noopener">YouTube</a></p>
    </div>
  </footer>
</body>
</html>
"""


def card(s, lead=False):
    name = CATEGORIES[s["category"]][0]
    cls = "card lead" if lead else "card"
    return (f'<article class="{cls}"><a class="chip" href="/category/{s["category"]}/">{esc(name)}</a>'
            f'<h3><a href="/news/{s["slug"]}/">{esc(s["title"])}</a></h3>'
            f'<p>{esc(s["standfirst"] if lead else s["description"])}</p>'
            f'<span class="meta">{nice_date(s["dt"])} &middot; {len(s["sources"])} sources &middot; CPD about {cpd_minutes(s)} min</span></article>')


def cpd_promo():
    return """<div class="promo">
        <div>
          <h2>Paramedic? Keep your CPD in order.</h2>
          <p>Record-keeping templates for paramedics in New Zealand, Australia, the UK and the USA, plus a free one-page reflection template.</p>
        </div>
        <div class="btns"><a class="btn btn-primary" href="/cpd/#pack">See the CPD pack</a><a class="btn btn-ghost" href="/cpd/#free">Free reflection template</a></div>
      </div>"""


def archive_years():
    return sorted({s["dt"].year for s in ALL_STORIES if s["dt"].year >= ARCHIVE_FROM}, reverse=True)


ALL_STORIES = []


def topic_groups(stories):
    out = ""
    for gname, slugs in GROUPS:
        out += f'<h3 class="grp" style="margin:26px 0 12px;color:var(--navy)">{esc(gname)}</h3><div class="grid">'
        for slug in slugs:
            name, blurb = CATEGORIES[slug]
            n = sum(1 for s in stories if s["category"] == slug)
            out += (f'<div class="card"><h3><a href="/category/{slug}/">{esc(name)}</a></h3><p>{esc(blurb)}</p>'
                    f'<span class="meta">{n} {"story" if n == 1 else "stories"}</span></div>')
        out += "</div>"
    return out


def write(path, text):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def build_home(stories):
    ld = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE, "url": BASE + "/",
          "description": TAGLINE, "publisher": {"@type": "Organization", "name": SITE, "url": BASE + "/"}}
    org = {"@context": "https://schema.org", "@type": "Organization", "name": SITE, "url": BASE + "/", "logo": BASE + "/colin.webp",
           "founder": {"@type": "Person", "name": "Colin Bamforth", "url": "https://colinbamforth.com"},
           "sameAs": ["https://www.youtube.com/@RealAmbulanceCalls", "https://colinbamforth.com", "https://boundtext.com"]}
    ld = [ld, org]
    latest = stories[:13]
    cards = card(latest[0], lead=True) + "".join(card(s) for s in latest[1:])
    more = '<p style="margin-top:22px"><a class="btn btn-ghost" href="/archive/">All stories (archive)</a></p>' if archive_years() else ""
    html = head(f"{SITE}: global medical news with sources",
                "Healthcare news from around the world for every age and every profession: pregnancy, newborns, children, ageing and palliative care, nursing, allied health, imaging, dentistry, cancer, mental health and more. Sources linked.",
                BASE + "/", jsonld=ld)
    html += header("home")
    html += f"""  <main id="main">
    <section class="hero">
      <div class="wrap">
        <span class="eyebrow">HEALTHCARE NEWS &middot; WORLDWIDE</span>
        <h1>The healthcare news that matters, <em>with the sources</em>.</h1>
        <p class="lead">Short, plain summaries of news from every part of healthcare and every part of the world. Every story links to where it came from so you can check it yourself.</p>
      </div>
    </section>
    <section><div class="wrap"><h2 class="sec">Latest stories</h2><div class="grid">{cards}</div>{more}</div></section>
    <section class="alt"><div class="wrap"><h2 class="sec">Browse by topic</h2>{topic_groups(stories)}</div></section>
    <section><div class="wrap">{cpd_promo()}</div></section>
  </main>
"""
    html += footer()
    write("index.html", html)


def build_story(s, stories):
    name = CATEGORIES[s["category"]][0]
    url = f"{BASE}/news/{s['slug']}/"
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": s["title"],
          "description": s["description"], "datePublished": s["date"], "dateModified": s["date"],
          "mainEntityOfPage": url, "articleSection": name,
          "author": {"@type": "Organization", "name": SITE},
          "publisher": {"@type": "Organization", "name": SITE, "url": BASE + "/"},
          "image": BASE + "/colin.webp", "inLanguage": "en",
          "citation": [x["url"] for x in s["sources"]]}
    if s.get("tags"):
        ld["keywords"] = ", ".join(s["tags"])
    tp = tag_pages(ALL_STORIES)
    tl = ", ".join((f'<a href="/tag/{slugify(x)}/">{esc(x)}</a>' if slugify(x) in tp else esc(x)) for x in s.get("tags", []))
    tagline = f'<p class="tags" style="color:var(--muted);font-size:.9rem">Tags: {tl}</p>' if s.get("tags") else ""
    bc = crumbs_ld([("News", BASE + "/"), (name, f"{BASE}/category/{s['category']}/"), (s["title"], url)])
    html = head(f"{s['seo_title']} | {SITE}", s["description"], url, og_type="article", jsonld=[ld, bc], depth=2)
    html += header(s["category"])
    points = "".join(f"<li>{esc(p)}</li>" for p in s["points"])
    body = "".join(f"<p>{esc(p)}</p>" for p in s["body"])
    sources = "".join(
        f'<li><a href="{esc(x["url"], quote=True)}" rel="noopener" target="_blank">{esc(x["title"])}</a>'
        f'<span class="pub">{esc(x["publisher"])}</span></li>' for x in s["sources"])
    related = [r for r in stories if r["slug"] != s["slug"]]
    mine = {slugify(x) for x in s.get("tags", [])}
    related.sort(key=lambda r: (-len(mine & {slugify(x) for x in r.get("tags", [])}), r["category"] != s["category"]))
    rel = "".join(card(r) for r in related[:2])
    html += f"""  <main id="main">
    <article class="story"><div class="narrow">
      <p class="crumbs"><a href="/">News</a> / <a href="/category/{s['category']}/">{esc(name)}</a></p>
      <a class="chip" href="/category/{s['category']}/">{esc(name)}</a>
      <h1>{esc(s['title'])}</h1>
      <p class="byline">Compiled by {SITE} &middot; <a href="/editorial-policy/">How we work</a> &middot; Added <time datetime="{s['date']}">{nice_date(s['dt'])}</time> &middot; {len(s['sources'])} sources</p>
      <p class="standfirst">{esc(s['standfirst'])}</p>
      {tagline}
      <div class="glance"><h2>At a glance</h2><ul>{points}</ul></div>
      {body}
      <div class="matters"><strong>Why it matters.</strong> {esc(s['matters'])}</div>
      <section class="sources" aria-labelledby="src"><h2 id="src">Sources</h2><ol>{sources}</ol></section>
      <p class="note"><strong>How this was put together.</strong> {esc(s['note'])}</p>
      <p class="note">{esc(DISCLAIMER)}</p>
      <div class="cpdbox"><h2>Suggested CPD time: about {cpd_minutes(s)} minutes</h2><p>That allows for reading this summary and checking the {len(s['sources'])} linked sources. It is a suggestion only: claim the time you actually spend, write a short reflection on what you learned and what you will change in practice, and check your registration body's rules on reading and self-directed learning.</p><p>Record it with templates for NZ, Australia, UK and USA requirements.</p><a class="btn btn-primary" href="/cpd/#free">Get the free reflection template</a></div>
    </div></article>
    <section class="alt"><div class="wrap"><h2 class="sec">More stories</h2><div class="grid">{rel}</div></div></section>
  </main>
"""
    html += footer()
    write(f"news/{s['slug']}/index.html", html)


def build_category(slug, stories):
    name, blurb = CATEGORIES[slug]
    items = [s for s in stories if s["category"] == slug]
    url = f"{BASE}/category/{slug}/"
    cl = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{name} news", "url": url, "description": blurb,
          "mainEntity": {"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{BASE}/news/{x['slug']}/"} for i, x in enumerate(items)]}}
    bc = crumbs_ld([("News", BASE + "/"), (name, url)])
    html = head(f"{name} news | {SITE}", f"{blurb} Short summaries with the sources linked.", url, jsonld=[cl, bc], depth=2, feed=(f"{SITE}: {name}", f"{BASE}/feed/{slug}.xml"))
    html += header(slug)
    cards = "".join(card(s) for s in items) or "<p>No stories yet.</p>"
    html += f"""  <main id="main">
    <section><div class="wrap"><p class="crumbs"><a href="/">News</a> / {esc(name)}</p><h1 style="margin:0 0 8px;color:var(--navy)">{esc(name)}</h1>
    <p style="color:var(--muted);margin:0 0 26px">{esc(blurb)} Reading every story here is about {sum(cpd_minutes(x) for x in items)} minutes of suggested CPD time.</p><div class="grid">{cards}</div></div></section>
  </main>
"""
    html += footer()
    write(f"category/{slug}/index.html", html)


def build_topics(stories):
    url = BASE + "/topics/"
    html = head(f"All topics | {SITE}", "Browse healthcare news by topic and life stage: pregnancy, newborns, children, ageing, palliative care, nursing, allied health, imaging, dentistry, cancer, mental health and more.", url, depth=1)
    html += header("topics")
    cards = topic_groups(stories)
    html += f"""  <main id="main">
    <section><div class="wrap"><p class="crumbs"><a href="/">News</a> / Topics</p><h1 style="margin:0 0 8px;color:var(--navy)">Topics</h1>
    <p style="color:var(--muted);margin:0 0 6px">Healthcare news from every region, for every age and every profession.</p>{cards}</div></section>
  </main>
"""
    html += footer()
    write("topics/index.html", html)


def build_about():
    url = BASE + "/about/"
    html = head(f"About {SITE}", "Manic Medic is a global healthcare news site with short summaries and linked sources, run by paramedic and author Colin Bamforth.", url, depth=1)
    html += header("about")
    html += f"""  <main id="main">
    <article class="story"><div class="narrow">
      <h1>About {SITE}</h1>
      <p class="standfirst">Healthcare news from around the world, summarised plainly, with every source linked.</p>
      <p>Manic Medic is run by Colin Bamforth, a paramedic with nearly 40 years on the road and an author of fiction and non-fiction books. The site covers all areas of healthcare in every region and at every age, from pregnancy and newborn care through childhood and adult health to ageing, aged care and end of life. It also follows the professions: nursing and midwifery, allied health, medical imaging, dentistry and paramedic care, along with outbreaks, cancer, heart and chronic disease, mental health, health systems, AI in medicine, and drug and device decisions.</p>
      <h2>How stories are written</h2>
      <p>Each story is a short summary in our own words, with the original sources linked underneath so you can read them in full. Each one says how it was put together, including where only a headline or abstract was read. If a source is wrong, or we get something wrong, the correction goes on the page.</p>
      <h2>What this site is not</h2>
      <p>{esc(DISCLAIMER)}</p>
      <p>Manic Medic is not affiliated with or endorsed by any regulator, ambulance service or health body mentioned in its stories.</p>
      <h2>CPD templates for paramedics</h2>
      <p>The original Manic Medic shop is still here: record-keeping templates for paramedics in New Zealand, Australia, the UK and the USA. <a href="/cpd/">See the CPD templates</a>.</p>
      <h2>Contact</h2>
      <p><a href="mailto:contact@manicmedic.com">contact@manicmedic.com</a></p>
    </div></article>
  </main>
"""
    html += footer()
    write("about/index.html", html)


def rss_xml(title, link, desc, items_):
    items = ""
    for s in items_:
        items += (f"<item><title>{esc(s['title'])}</title><link>{BASE}/news/{s['slug']}/</link>"
                  f"<guid isPermaLink=\"true\">{BASE}/news/{s['slug']}/</guid>"
                  f"<pubDate>{format_datetime(s['dt'].replace(hour=9))}</pubDate>"
                  f"<description>{esc(s['description'])}</description></item>\n")
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{esc(title)}</title>'
            f'<link>{link}</link><description>{esc(desc)}</description><language>en</language>\n{items}</channel></rss>\n')


def build_topic_feeds(stories):
    shutil.rmtree(ROOT / "feed", ignore_errors=True)
    for slug, (name, blurb) in CATEGORIES.items():
        its = [s for s in stories if s["category"] == slug]
        write(f"feed/{slug}.xml", rss_xml(f"{SITE}: {name}", f"{BASE}/category/{slug}/", blurb, its))


def build_tags(stories):
    shutil.rmtree(ROOT / "tag", ignore_errors=True)
    tp = tag_pages(stories)
    for key, (label, items) in tp.items():
        url = f"{BASE}/tag/{key}/"
        desc = f"{label}: {len(items)} healthcare news summaries with the sources linked."
        h = head(f"{label} news | {SITE}", desc, url, jsonld=crumbs_ld([("News", BASE + "/"), (label, url)]), depth=2)
        h += header("topics")
        cards = "".join(card(s) for s in items)
        h += f"""  <main id="main"><section><div class="wrap"><p class="crumbs"><a href="/">News</a> / {esc(label)}</p>
    <h1 style="margin:0 0 8px;color:var(--navy)">{esc(label)}</h1>
    <p style="color:var(--muted);margin:0 0 26px">Stories tagged {esc(label)}.</p><div class="grid">{cards}</div></div></section></main>
"""
        h += footer()
        write(f"tag/{key}/index.html", h)


def build_editorial():
    url = BASE + "/editorial-policy/"
    html = head(f"Editorial policy and corrections | {SITE}", "How Manic Medic chooses, checks and corrects its healthcare news summaries, and how the site is funded.", url,
                jsonld=crumbs_ld([("News", BASE + "/"), ("Editorial policy", url)]), depth=1)
    html += header("about")
    html += f"""  <main id="main">
    <article class="story"><div class="narrow">
      <h1>Editorial policy and corrections</h1>
      <p class="standfirst">How stories are chosen, checked and corrected.</p>
      <h2>What we cover</h2>
      <p>Healthcare news from every region and every stage of life, from pregnancy and newborn care through childhood and adult health to ageing and end of life. We also follow the professions: nursing and midwifery, allied health, medical imaging, dentistry and paramedic care.</p>
      <h2>How stories are chosen</h2>
      <p>We look for recent reports from health bodies, regulators, journals, universities and professional organisations, and prefer stories that matter to patients, clinicians or health services. Coverage is rotated across topics and regions so no single country or specialty dominates.</p>
      <h2>How stories are checked</h2>
      <p>Numbers, dates and names are checked against the source. Each story says how it was put together, including where only an abstract or a press release was read. Stories are summaries in our own words, with the sources linked so you can read them in full. They are not medical advice.</p>
      <h2>Corrections</h2>
      <p>If we get something wrong, we correct the page and add a dated note saying what changed. To report an error, email <a href="mailto:contact@manicmedic.com">contact@manicmedic.com</a> with the page address and the source.</p>
      <h2>Independence and funding</h2>
      <p>Stories are not paid for and are not sponsored. Manic Medic also sells record-keeping templates for paramedics, shown separately on the <a href="/cpd/">CPD page</a> and in boxes on story pages. We link to sources; we do not sell links or accept payment to feature a product or study.</p>
      <h2>Who runs it</h2>
      <p>Manic Medic is run by Colin Bamforth, a paramedic and author. See the <a href="/about/">About page</a>.</p>
    </div></article>
  </main>
"""
    html += footer()
    write("editorial-policy/index.html", html)


def build_archive(stories):
    years = archive_years()
    if not years:
        return
    url = BASE + "/archive/"
    html = head(f"Archive | {SITE}", "Every story by year, with title, date and topic.", url, depth=1)
    html += header("archive")
    lis = "".join(f'<li><a href="/archive/{y}/">{y}</a> <span class="meta">{sum(1 for s in stories if s["dt"].year == y)} stories</span></li>' for y in years)
    html += f"""  <main id="main"><section><div class="wrap"><p class="crumbs"><a href="/">News</a> / Archive</p>
    <h1 style="margin:0 0 8px;color:var(--navy)">Archive</h1>
    <p style="color:var(--muted)">Every story by year. Recent stories are on the <a href="/">homepage</a>.</p><ul>{lis}</ul></div></section></main>
"""
    html += footer()
    write("archive/index.html", html)
    for y in years:
        yr = [s for s in stories if s["dt"].year == y]
        rows = ""
        month = None
        for s in yr:
            m = s["dt"].strftime("%B")
            if m != month:
                rows += (f"</ul>" if month else "") + f'<h2 style="margin:22px 0 6px;color:var(--navy)">{m}</h2><ul class="arch">'
                month = m
            rows += (f'<li><a href="/news/{s["slug"]}/">{esc(s["title"])}</a> '
                     f'<span class="meta">{nice_date(s["dt"])} &middot; {esc(CATEGORIES[s["category"]][0])}</span></li>')
        rows += "</ul>"
        h = head(f"{y} archive | {SITE}", f"All {SITE} stories from {y}.", f"{BASE}/archive/{y}/", depth=2)
        h += header("archive")
        h += f"""  <main id="main"><section><div class="wrap"><p class="crumbs"><a href="/">News</a> / <a href="/archive/">Archive</a> / {y}</p>
    <h1 style="margin:0 0 8px;color:var(--navy)">{y}</h1>{rows}</div></section></main>
"""
        h += footer()
        write(f"archive/{y}/index.html", h)


def build_404():
    html = head(f"Page not found | {SITE}", "That page could not be found.", BASE + "/404.html")
    html += header()
    html += """  <main id="main"><article class="story"><div class="narrow"><h1>Page not found</h1>
  <p>That page has moved or never existed. <a href="/">Go to the latest stories</a> or see the <a href="/cpd/">CPD templates</a>.</p></div></article></main>
"""
    html += footer()
    write("404.html", html)


def build_feeds(stories):
    write("feed.xml", rss_xml(SITE, BASE + "/", TAGLINE, stories))

    urls = [(BASE + "/", max(s["date"] for s in stories)), (BASE + "/topics/", "2026-12-06"), (BASE + "/about/", "2026-12-06"), (BASE + "/cpd/", "2026-11-02")]
    urls += [(f"{BASE}/category/{c}/", max([s["date"] for s in stories if s["category"] == c] or ["2026-12-06"])) for c in CATEGORIES]
    urls += [(f"{BASE}/news/{s['slug']}/", s["date"]) for s in stories]
    urls.append((BASE + "/editorial-policy/", "2026-12-06"))
    urls += [(f"{BASE}/tag/{k}/", max(x["date"] for x in v[1])) for k, v in tag_pages(stories).items()]
    if archive_years():
        urls.append((BASE + "/archive/", max(s["date"] for s in stories)))
        urls += [(f"{BASE}/archive/{y}/", max(s["date"] for s in stories if s["dt"].year == y)) for y in archive_years()]
    sm = "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n" for u, d in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n')

    lines = [f"# {SITE}", "",
             "> Healthcare news from around the world across all specialties, summarised plainly with every source linked. Run by Colin Bamforth, a paramedic with nearly 40 years on the road.", "",
             "## Latest stories", ""]
    lines += [f"- [{s['title']}]({BASE}/news/{s['slug']}/): {s['description']}" for s in stories]
    lines += ["", "## Topics", ""]
    lines += [f"- [{n}]({BASE}/category/{s}/): {b}" for s, (n, b) in CATEGORIES.items()]
    lines += ["", "## Other pages", "",
              f"- [CPD templates]({BASE}/cpd/): record-keeping templates for paramedics in New Zealand, Australia, the UK and the USA.",
              f"- [About]({BASE}/about/): who runs the site and how stories are written.", "",
              "## Note", "", DISCLAIMER, ""]
    write("llms.txt", "\n".join(lines))


def main():
    stories = load_stories()
    ALL_STORIES[:] = stories
    for d in ("news", "category", "about", "topics", "archive", "editorial-policy"):
        shutil.rmtree(ROOT / d, ignore_errors=True)
    build_home(stories)
    for s in stories:
        build_story(s, stories)
    for slug in CATEGORIES:
        build_category(slug, stories)
    build_topics(stories)
    build_archive(stories)
    build_topic_feeds(stories)
    build_tags(stories)
    build_editorial()
    build_about()
    build_404()
    build_feeds(stories)
    print(f"Built {len(stories)} stories.")


if __name__ == "__main__":
    main()
