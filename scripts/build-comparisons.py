"""Render the six approved comparisons with the site's native article shell.

Run after normal locale changes, or standalone to update the comparison editorial.
Existing non-comparison HTML is not reserialized: only add one shared footer link.
"""
from copy import deepcopy
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from xml.etree import ElementTree as XML

from lxml import etree, html

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://rancana.id"
HUB = {"id": "bandingkan", "en": "compare"}
LOCALES = ("id", "en")
EDITORIAL_DATE = "2026-12-17"
COPY = {
    "id": {
        "label": "Bandingkan aplikasi",
        "title": "Bandingkan aplikasi belajar",
        "meta_title": "Bandingkan Aplikasi Belajar untuk Pelajar | Rancana",
        "intro": "Cari yang cocok dengan rutinitasmu. Lihat perbedaan Rancana dan aplikasi lain untuk jadwal, PR, fokus, dan hafalan.",
        "view": "Baca perbandingan",
        "back": "Semua perbandingan",
        "answer": "Jawaban singkat",
        "other": "Cara kerja {name}",
        "trial": "Coba dengan rutinitasmu sendiri",
        "sources": "Sumber",
        "checked": "Dirujuk 17 Desember 2026. Fitur aplikasi dapat berubah.",
        "action": "Buka Rancana di Google Play",
        "other_pages": "Perbandingan lain",
        "cover": "Ilustrasi Ranca untuk perbandingan dengan {name}.",
        "conflict": "Panduan ini ditulis oleh tim Rancana berdasarkan informasi publik dari masing-masing aplikasi.",
    },
    "en": {
        "label": "Compare apps",
        "title": "Compare study apps",
        "meta_title": "Compare Study Apps for Students | Rancana",
        "intro": "Find a better fit for your routine. See how Rancana and other apps handle class schedules, homework, focus, and revision.",
        "view": "Read the comparison",
        "back": "All comparisons",
        "answer": "Short answer",
        "other": "How {name} works",
        "trial": "Try it with your own routine",
        "sources": "Sources",
        "checked": "Referenced December 17, 2026. App features may change.",
        "action": "Open Rancana on Google Play",
        "other_pages": "More comparisons",
        "cover": "A Ranca illustration for the comparison with {name}.",
        "conflict": "Rancana’s team wrote this guide using each app’s publicly available information.",
    },
}
SOURCES = json.loads((ROOT / "editorial" / "comparisons.json").read_text())
assert [a["s"] for a in SOURCES] == ["folderly", "ypt", "mystudylife", "google-calendar", "notion", "quizlet"]
XL = {"d": "http://www.sitemaps.org/schemas/sitemap/0.9"}
SITEMAP = ROOT / "sitemap.xml"


def slug(article, lang):
    return "rancana-vs-" + article["s"] if article else HUB[lang]


def route(article, lang):
    return "/" + lang + "/" + slug(article, lang)


def cover(article):
    return "/assets/comparisons/rancana-vs-" + article["s"] + ".webp"


def write_if_changed(path, value):
    if not path.is_file() or path.read_text() != value:
        path.write_text(value)


def preserve_footers():
    pattern = re.compile(r'<footer\b[^>]*\bclass="preview-footer"[^>]*>.*?</footer>', re.S)
    articles = re.compile(r'<a href="/(?:id|en)/articles"[^>]*>[^<]+</a>')
    old = re.compile(r'<a href="/(?:id/bandingkan|en/compare)"[^>]*>[^<]+</a>')
    paths = sorted(ROOT.glob("*.html"))
    for loc in LOCALES:
        paths.extend(sorted((ROOT / loc).glob("*.html")))
    for path in paths:
        # Keep the unlisted exit survey outside marketing navigation.
        if path.name == "berhenti.html":
            continue
        loc = path.parent.name
        if loc in LOCALES and (path.stem == HUB[loc] or path.stem.startswith("rancana-vs-")):
            continue
        def update(m):
            footer = old.sub("", m[0])
            if loc in LOCALES:
                link = '<a href="' + route(None, loc) + '">' + COPY[loc]["label"] + '</a>'
            elif path.name in {"tka-2026.html", "jadwal-belajar-ujian.html"}:
                link = '<a href="/id/bandingkan">Bandingkan aplikasi</a>'
            else:
                link = '<a href="/id/bandingkan" data-locale-page="compare" data-id="Bandingkan aplikasi" data-en="Compare apps">Compare apps</a>'
            return articles.sub(lambda a: a[0] + link, footer, count=1)
        text = path.read_text()
        write_if_changed(path, pattern.sub(update, text, count=1))


def append(parent, tag, value=None, **attrs):
    node = etree.SubElement(parent, tag, {k.replace("_", "-"): v for k, v in attrs.items()})
    node.text = value
    return node


def shared_shell(lang):
    doc = html.fromstring((ROOT / lang / "articles.html").read_text())
    head = doc.find("head")
    for e in head.xpath('link[@rel="canonical"] | link[@hreflang] | meta[starts-with(@property,"og:")] | meta[starts-with(@name,"twitter:")] | script[@type="application/ld+json"]'):
        e.getparent().remove(e)
    append(head, "link", rel="stylesheet", href="../comparisons.css")
    return doc


def metadata(doc, article, lang):
    c = COPY[lang]
    title, desc = article[lang][1:3] if article else (c["meta_title"], c["intro"])
    head = doc.find("head")
    canonical = ORIGIN + route(article, lang)
    head.find("title").text = title
    head.xpath('meta[@name="description"]')[0].set("content", desc)
    append(head, "link", rel="canonical", href=canonical)
    for alt, loc in (("id", "id"), ("en", "en"), ("x-default", "id")):
        append(head, "link", rel="alternate", hreflang=alt, href=ORIGIN + route(article, loc))
    art = ORIGIN + (cover(article) if article else "/assets/rancana-og-mascot-square-20261017.png")
    art_alt = c["cover"].format(name=article["n"]) if article else "Ranca"
    for key, val in {
        "type": "article" if article else "website", "site_name": "Rancana", "title": title,
        "description": desc, "url": canonical, "locale": "id_ID" if lang == "id" else "en_US",
        "image": art, "image:width": "1200", "image:height": "630" if article else "1200", "image:alt": art_alt,
    }.items():
        append(head, "meta", property="og:" + key, content=val)
    for key, val in {"card": "summary_large_image" if article else "summary", "image": art, "image:alt": art_alt}.items():
        append(head, "meta", name="twitter:" + key, content=val)
    org = {"@id": ORIGIN + "/#organization"}
    trail = {
        "@type": "BreadcrumbList", "@id": canonical + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Beranda" if lang == "id" else "Home", "item": ORIGIN + "/" + lang + "/"},
            {"@type": "ListItem", "position": 2, "name": c["title"], "item": ORIGIN + route(None, lang)},
        ],
    }
    node = {
        "@type": "Article" if article else "CollectionPage", "@id": canonical + "#webpage",
        "name": title, "description": desc, "url": canonical, "inLanguage": lang,
        "isPartOf": {"@id": ORIGIN + "/#website"}, "breadcrumb": {"@id": trail["@id"]},
    }
    graph = [
        {"@type": "WebSite", "@id": ORIGIN + "/#website", "name": "Rancana", "url": ORIGIN + "/", "publisher": org},
        node, {"@type": "Organization", **org, "name": "Rancana", "url": ORIGIN + "/"}, trail,
    ]
    if article:
        header = article[lang][0]
        node.update({"headline": header, "image": art, "author": org, "publisher": org,
                     "mainEntityOfPage": canonical})
        trail["itemListElement"].append({"@type": "ListItem", "position": 3, "name": header, "item": canonical})
    else:
        node["mainEntity"] = {"@type": "ItemList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": a[lang][0], "url": ORIGIN + route(a, lang)}
            for i, a in enumerate(SOURCES, start=1)
        ]}
    append(head, "script", json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("<", "\\u003c"),
           type="application/ld+json")
    for link in doc.xpath('//a[contains(concat(" ",normalize-space(@class)," ")," lang-btn ")]'):
        loc = link.get("hreflang")
        if loc in LOCALES:
            link.set("href", route(article, loc))


def image(parent, article, lang, hero=False):
    src = cover(article)
    if not (ROOT / src[1:]).is_file():
        raise ValueError("Missing approved cover " + src)
    attrs = dict(src=src, alt=COPY[lang]["cover"].format(name=article["n"]) if hero else "", width="1200", height="630", decoding="async")
    if hero:
        attrs["fetchpriority"] = "high"
    else:
        attrs["loading"] = "lazy"
    return append(parent, "img", **attrs)


def finish(doc, article, lang):
    target = ROOT / lang / (slug(article, lang) + ".html")
    write_if_changed(target, '<!doctype html>\n' + html.tostring(doc, encoding="unicode", method="html"))


def render_hub(lang):
    doc = shared_shell(lang)
    c = COPY[lang]
    main = doc.xpath("//main")[0]
    main.clear()
    main.set("class", "article-main article-hub comparison-hub")
    header = append(main, "header")
    header.set("data-nav-boundary", "")
    p = append(header, "p", "Rancana")
    p.set("class", "article-kicker")
    append(header, "h1", c["title"])
    p = append(header, "p", c["intro"])
    p.set("class", "article-lede")
    grid = append(main, "div")
    grid.set("class", "article-grid comparison-grid")
    for a in SOURCES:
        item = append(grid, "a", href=route(a, lang))
        item.set("class", "article-card comparison-card")
        image(item, a, lang)
        append(item, "h2", a[lang][0])
        append(item, "p", a[lang][2])
        append(item, "span", c["view"] + " →")
    note = append(main, "p", c["conflict"])
    note.set("class", "comparison-disclosure")
    metadata(doc, None, lang)
    finish(doc, None, lang)


def render_article(a, lang):
    doc = shared_shell(lang)
    c = COPY[lang]
    title, _, _, answer, scene_title, scene, alternative, trial = a[lang]
    main = doc.xpath("//main")[0]
    main.clear()
    main.set("class", "article-main comparison-page")
    article = append(main, "article")
    header = append(article, "header")
    header.set("data-nav-boundary", "")
    back = append(header, "a", "← " + c["back"], href=route(None, lang))
    back.set("class", "article-back")
    append(header, "h1", title)
    block = append(header, "div")
    block.set("class", "guide-example comparison-answer")
    append(block, "h2", c["answer"])
    append(block, "p", answer)
    start = append(block, "a", a["start_cta"][lang] + " →", href="/go/play")
    start.set("class", "comparison-early-cta")
    figure = append(header, "figure")
    figure.set("class", "comparison-hero")
    image(figure, a, lang, hero=True)
    for heading, copy in [(scene_title, scene), (c["other"].format(name=a["n"]), alternative), (c["trial"], trial)]:
        section = append(article, "section")
        append(section, "h2", heading)
        append(section, "p", copy)
    cta = append(article, "p")
    cta.set("class", "article-end")
    link = append(cta, "a", c["action"], href="/go/play")
    link.set("class", "pill pill-dark")
    sources = append(article, "section")
    sources.set("class", "comparison-sources")
    append(sources, "h2", c["sources"])
    append(sources, "p", c["checked"])
    append(sources, "p", c["conflict"])
    links = append(sources, "ul")
    for name, href in a["src"]:
        if urlparse(href).scheme != "https" or not urlparse(href).hostname:
            raise ValueError("Invalid editorial source " + href)
        append(append(links, "li"), "a", name, href=href, rel="noopener noreferrer", referrerpolicy="no-referrer")
    related = append(article, "section")
    append(related, "h2", c["other_pages"])
    items = append(related, "ul")
    items.set("class", "article-related")
    order = SOURCES.index(a)
    for offset in (1, 2):
        other = SOURCES[(order + offset) % len(SOURCES)]
        append(append(items, "li"), "a", "Rancana vs " + other["n"], href=route(other, lang))
    metadata(doc, a, lang)
    finish(doc, a, lang)


def update_sitemap():
    new_urls = [ORIGIN + route(a, lang) for lang in LOCALES for a in [None, *SOURCES]]
    raw = SITEMAP.read_text()
    old_urls = [node.findtext("d:loc", namespaces=XL) for node in XML.fromstring(raw)]
    if set(new_urls) & set(old_urls):
        for url in new_urls:
            raw = re.sub(r'<url><loc>' + re.escape(url) + r'</loc><lastmod>[^<]+</lastmod></url>', "", raw)
    addition = "".join("<url><loc>" + escape(url) + "</loc><lastmod>" + EDITORIAL_DATE + "</lastmod></url>" for url in new_urls)
    write_if_changed(SITEMAP, raw.replace("</urlset>", addition + "</urlset>"))


if __name__ == "__main__":
    preserve_footers()
    for loc in LOCALES:
        render_hub(loc)
        for article in SOURCES:
            render_article(article, loc)
    update_sitemap()
    print("Built 14 comparison pages and localized one-link footer navigation.")
