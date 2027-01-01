#!/usr/bin/env python3
"""Build SMAP state pages: USDA counts, online retailers, and SNAP update blocks."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "states.json").read_text())
COUNTS_PATH = ROOT / "data" / "counts.json"
SUMMARIES_PATH = ROOT / "data" / "summaries.json"
USDA = (
    "https://services1.arcgis.com/RLQu0rK7h4kbsBq5/arcgis/rest/services/"
    "snap_retailer_location_data/FeatureServer/0/query"
)
SUPABASE_RPC = "https://sfkkglyoqemerffgxheb.supabase.co/rest/v1/rpc/get_state_snap_info"
ET = ZoneInfo("America/New_York")
NOTE = (
    "AI summary of USDA and state sources. It can contain mistakes. "
    "SMAP is not a government agency. Check with your state agency for the latest details."
)
BUY_BASE = (
    "SNAP covers most groceries, like fruit, vegetables, meat, dairy, bread, and seeds and plants that grow food. "
    "It does not cover alcohol, tobacco, vitamins, hot prepared foods (except hot rotisserie chicken, which became eligible December 23, 2026; some stores may not accept it yet), or non food items."
)
RMP_YES = (
    "{name} offers the Restaurant Meals Program, so eligible SNAP households, such as older adults age 60 or older, "
    "people with disabilities, people experiencing homelessness and their spouses, can use EBT for hot meals at participating restaurants."
)
RMP_IL = (
    "Illinois offers the Restaurant Meals Program, so eligible SNAP households, "
    "such as older adults age 60 or older, people with disabilities, people experiencing homelessness and their spouses, "
    "can use EBT for hot meals at participating restaurants."
)
RMP_NO = "{name} does not offer the Restaurant Meals Program, so restaurants cannot accept SNAP for hot meals."
POINT2 = (
    "Find USDA authorized stores near you that accept EBT on the SMAP map, and see which {name} retailers take EBT online."
)
FOOTER = (
    "SMAP is not affiliated with the USDA, any federal or state government agency, or any EBT provider. "
    "Store locations come from the USDA SNAP retailer list."
)
FOOTER_LA = (
    "SMAP is not affiliated with the USDA, any federal or state government agency, or any EBT provider, "
    "including LifeInCheck. LifeInCheck is a trademark of its owner. Store locations come from the USDA SNAP retailer list."
)
PARTICLES = """      <div class="particles" aria-hidden="true">
        <i class="b" style="left:6%;top:12%;width:120px;height:120px;opacity:.55"></i>
        <i class="b" style="left:86%;top:7%;width:150px;height:150px;opacity:.5"></i>
        <i class="b" style="left:91%;top:38%;width:90px;height:90px;opacity:.45"></i>
        <i class="b" style="left:3%;top:48%;width:110px;height:110px;opacity:.4"></i>
        <i class="b" style="left:82%;top:68%;width:130px;height:130px;opacity:.4"></i>
        <i class="s" style="left:15%;top:5%;width:4px;height:4px;opacity:.8"></i>
        <i class="s" style="left:23%;top:16%;width:3px;height:3px;opacity:.7"></i>
        <i class="s" style="left:8%;top:25%;width:5px;height:5px;opacity:.75"></i>
        <i class="s" style="left:68%;top:5%;width:4px;height:4px;opacity:.75"></i>
        <i class="s" style="left:76%;top:14%;width:3px;height:3px;opacity:.65"></i>
        <i class="s" style="left:87%;top:20%;width:5px;height:5px;opacity:.7"></i>
        <i class="s" style="left:4%;top:32%;width:3px;height:3px;opacity:.7"></i>
        <i class="s" style="left:96%;top:53%;width:4px;height:4px;opacity:.65"></i>
        <i class="s" style="left:5%;top:65%;width:4px;height:4px;opacity:.6"></i>
        <i class="s" style="left:93%;top:74%;width:3px;height:3px;opacity:.6"></i>
      </div>"""
INFO_SVG = (
    '<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">'
    '<circle cx="8" cy="8" r="7.25" fill="none" stroke="currentColor" stroke-width="1.3"/>'
    '<circle cx="8" cy="4.9" r="0.95" fill="currentColor"/>'
    '<path d="M8 7.1v4.3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>'
)
APPLY_SVG = (
    '<svg class="ico" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false" fill="none" '
    'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>'
    '<path d="M8.5 12.5h7M8.5 16h5"/></svg>'
)
CARD_SVG = (
    '<svg class="ico" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" focusable="false" fill="none" '
    'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="2.75" y="5.25" width="18.5" height="13.5" rx="2.75"/><path d="M2.75 9.75h18.5"/>'
    '<path d="M6.5 14.75h4"/></svg>'
)
GO_SVG = (
    '<svg class="go" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false" fill="none" '
    'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="m9.5 6 6 6-6 6"/></svg>'
)
SPARK_SVG = (
    '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" focusable="false">'
    '<path fill="currentColor" d="M6.2 1.4c.2-.6 1-.6 1.2 0l.9 2.6c.2.6.7 1.1 1.3 1.3l2.6.9c.6.2.6 1 0 1.2l-2.6.9c-.6.2-1.1.7-1.3 1.3l-.9 2.6c-.2.6-1 .6-1.2 0l-.9-2.6a2.1 2.1 0 0 0-1.3-1.3l-2.6-.9c-.6-.2-.6-1 0-1.2l2.6-.9c.6-.2 1.1-.7 1.3-1.3l.9-2.6Z"/>'
    '<path fill="currentColor" d="M12.6 10.2c.1-.3.6-.3.7 0l.4 1.1c.1.3.3.5.6.6l1.1.4c.3.1.3.6 0 .7l-1.1.4c-.3.1-.5.3-.6.6l-.4 1.1c-.1.3-.6.3-.7 0l-.4-1.1a1 1 0 0 0-.6-.6l-1.1-.4c-.3-.1-.3-.6 0-.7l1.1-.4c.3-.1.5-.3.6-.6l.4-1.1Z"/></svg>'
)
POPOVER_JS = """  <script>
(function(){
  document.querySelectorAll('.infowrap').forEach(function(w){
    var b=w.querySelector('.info'), t=w.querySelector('.tip'), pinned=false;
    function show(on){ t.hidden=!on; b.setAttribute('aria-expanded', on?'true':'false'); }
    var byPointer=false;
    b.addEventListener('pointerdown', function(){ byPointer=true; });
    b.addEventListener('click', function(e){ e.stopPropagation(); pinned=t.hidden || !pinned; show(pinned); byPointer=false; });
    w.addEventListener('mouseenter', function(){ show(true); });
    w.addEventListener('mouseleave', function(){ if(!pinned) show(false); });
    b.addEventListener('focus', function(){ if(!byPointer) show(true); });
    b.addEventListener('blur', function(){ pinned=false; show(false); });
    document.addEventListener('keydown', function(e){ if(e.key==='Escape' && !t.hidden){ pinned=false; show(false); b.focus(); } });
    document.addEventListener('click', function(e){ if(!w.contains(e.target)){ pinned=false; show(false); } });
  });
})();
</script>"""


def e(text: str) -> str:
    return html.escape(text, quote=True)


def fmt_count(n: int) -> str:
    return f"{n:,}"


def load_json(path: Path, default):
    if path.exists():
        return json.loads(path.read_text())
    return default


def save_json(path: Path, payload) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def http_json(url: str, data=None, headers=None, timeout=45):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def usda_count(where: str) -> int:
    params = urllib.parse.urlencode({"where": where, "returnCountOnly": "true", "f": "json"})
    payload = http_json(f"{USDA}?{params}")
    if "count" not in payload:
        raise RuntimeError(f"USDA count missing for {where}: {payload}")
    return int(payload["count"])


def fetch_counts() -> dict:
    counts = {}
    for slug, st in DATA["states"].items():
        code = st["code"]
        total = usda_count(f"State='{code}'")
        rmp = usda_count(f"State='{code}' AND Store_Type='Restaurant Meals Program'")
        if code == "NJ":
            rmp = 0
        counts[slug] = {"snap_stores": total, "rmp": rmp, "source": "usda"}
    return counts


def anon_key() -> str | None:
    key = os.environ.get("SMAP_SUPABASE_ANON_KEY", "").strip()
    return key or None


def fetch_rpc(code: str, key: str) -> dict:
    body = json.dumps({"p_state": code}).encode()
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    rows = http_json(SUPABASE_RPC, data=body, headers=headers)
    if not rows:
        raise RuntimeError(f"no RPC row for {code}")
    return rows[0]


def parse_updated(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    text = value.replace("Z", "+00:00")
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def summary_usable(summary: dict | None, now: dt.datetime) -> bool:
    if not summary:
        return False
    if summary.get("national_fallback") is True:
        return False
    bullets = summary.get("bullets") or []
    if not bullets:
        return False
    updated = parse_updated(summary.get("updated_at"))
    if updated is None:
        return False
    age = now - updated.astimezone(dt.timezone.utc)
    return age <= dt.timedelta(days=14)


def format_updated(value: str) -> tuple[str, str]:
    parsed = parse_updated(value)
    local = parsed.astimezone(ET)
    label = f"{local.strftime('%b')} {local.day}, {local.year}"
    return label, local.date().isoformat()


def http_url(url: str | None) -> str | None:
    if not url:
        return None
    text = url.strip()
    if text.startswith("https://") or text.startswith("http://"):
        return text
    return None


def meta_description(st: dict) -> str:
    if st["louisiana"]:
        return (
            "Find SNAP stores and online EBT retailers in Louisiana with SMAP. "
            "See the Louisiana EBT Portal, the SNAP helpline and Louisiana Purchase Card support. Free on iPhone."
        )
    return (
        f"Find SNAP stores and online EBT retailers in {st['name']} with SMAP. "
        f"See {st['name']} EBT deposit dates, the SNAP helpline and {st['meta_card']} support. Free on iPhone."
    )


def faqs_for(st: dict, counts: dict) -> list[tuple[str, str]]:
    stores = fmt_count(counts["snap_stores"])
    online = counts["online"]
    items: list[tuple[str, str]] = []
    if st["louisiana"]:
        items.append((st["lifeincheck_q"], st["lifeincheck_a"]))
        items.append((st["balance_q"], st["balance_a"]))
        items.append((st["phone_q"], st["phone_a"]))
        items.append(
            (
                "Where can I find stores near me that accept EBT in Louisiana?",
                f"Open SMAP and use the map to find SNAP authorized stores near you anywhere in Louisiana, including {stores} stores across the state. Each store shows its address and details, so you can pick the closest one.",
            )
        )
        items.append(
            (
                st["online_q"],
                f"SMAP lists {online} online EBT retailers approved in Louisiana, including {st['online_including']}. Open SMAP to see the full list and which stores offer delivery or pickup.",
            )
        )
    else:
        items.append((st["deposit_q"], st["deposit_a"]))
        items.append((st["phone_q"], st["phone_a"]))
        items.append(
            (
                f"How do I check my {st['name']} EBT balance?",
                f"Open the {st['name']} EBT Portal on the {st['portal_site']} website, or call {st['card_faq_name']} support at {st['card_phone']}. SMAP does not show EBT balances.",
            )
        )
        items.append(
            (
                st["online_q"],
                f"SMAP lists {online} online EBT retailers approved in {st['name']}, including {st['online_including']}. Open SMAP to see the full list and which stores offer delivery or pickup.",
            )
        )
        items.append(
            (
                f"Where can I find stores near me that accept EBT in {st['name']}?",
                f"Open SMAP and use the map to find SNAP authorized stores near you anywhere in {st['name']}, including {stores} stores across the state. Each store shows its address and details, so you can pick the closest one.",
            )
        )
    buy = BUY_BASE
    if st.get("restriction"):
        buy = f"{BUY_BASE} {st['restriction']}"
    items.append((f"What can I buy with SNAP in {st['name']}?", buy))
    return items


def other_states(current: str) -> str:
    rows = []
    labels = {
        "florida": "Florida",
        "california": "California",
        "texas": "Texas",
        "new-york": "New York",
        "pennsylvania": "Pennsylvania",
        "illinois": "Illinois",
        "ohio": "Ohio",
        "michigan": "Michigan",
        "north-carolina": "North Carolina",
        "georgia": "Georgia",
        "washington": "Washington",
        "arizona": "Arizona",
        "new-jersey": "New Jersey",
        "virginia": "Virginia",
        "tennessee": "Tennessee",
        "louisiana": "Louisiana",
    }
    for slug in DATA["order"]:
        name = labels[slug]
        if slug == current:
            rows.append(f'              <li><span class="st current" aria-current="page">{e(name)}</span></li>')
        else:
            rows.append(f'              <li><a class="st" href="/{slug}/">{e(name)}</a></li>')
    return "\n".join(rows)


def updates_html(st: dict, summary: dict | None, now: dt.datetime) -> str:
    if not summary_usable(summary, now):
        return ""
    bullets = (summary.get("bullets") or [])[:5]
    items = []
    for i, bullet in enumerate(bullets, 1):
        label = (bullet.get("label") or "").strip()
        text = (bullet.get("text") or "").strip()
        if not text:
            continue
        body = f"<strong>{e(label)}:</strong> {e(text)}" if label else e(text)
        items.append(
            f'              <li><span class="unum" aria-hidden="true">{i}.</span><p>{body}</p></li>'
        )
    if not items:
        return ""
    updated_label, updated_iso = format_updated(summary["updated_at"])
    official = http_url(st["official_snap"])
    official_html = ""
    if official:
        official_html = (
            f' <a href="{e(official)}" rel="noopener" target="_blank">'
            f'Official {e(st["name"])} SNAP site<span class="sr"> (opens in a new tab)</span></a>'
        )
    sources = []
    for src in summary.get("sources") or []:
        url = http_url(src.get("url"))
        label = (src.get("label") or "").strip()
        if url and label:
            sources.append(
                f'<a href="{e(url)}" rel="noopener" target="_blank">{e(label)}'
                f'<span class="sr"> (opens in a new tab)</span></a>'
            )
    sources_html = ""
    if sources:
        joined = '<span aria-hidden="true">, </span>'.join(sources)
        sources_html = f'\n              <p class="usources">Sources: {joined}</p>'
    return f"""          <!-- updates:start -->
          <section class="glass sec updates" aria-labelledby="updates-h">
            <div class="uhead">
              <h2 id="updates-h">Latest {e(st["name"])} SNAP updates</h2>
              <span class="aitag">{SPARK_SVG}AI summary</span>
            </div>
            <ol class="ulist">
{chr(10).join(items)}
            </ol>
            <div class="umeta">
              <p class="uupdated">Updated <time datetime="{updated_iso}">{e(updated_label)}</time></p>
              <p class="unote">{e(NOTE)}{official_html}</p>{sources_html}
            </div>
          </section>
          <!-- updates:end -->
"""


def render_page(slug: str, st: dict, counts: dict, summary: dict | None, now: dt.datetime) -> str:
    title = st["title"]
    title_short = title.replace(" | SMAP", "")
    desc = meta_description(st)
    faqs = faqs_for(st, counts)
    faq_ld = []
    for q, a in faqs:
        faq_ld.append(
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
        )
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": f"https://smapebtsnapmapandmore.com/{slug}/",
                "url": f"https://smapebtsnapmapandmore.com/{slug}/",
                "name": title_short,
                "description": desc,
                "inLanguage": "en-US",
                "isPartOf": {
                    "@type": "WebSite",
                    "name": "SMAP: EBT, SNAP Map & more",
                    "url": "https://smapebtsnapmapandmore.com/",
                },
                "about": {
                    "@type": "SoftwareApplication",
                    "name": "SMAP: EBT, SNAP Map & more",
                    "operatingSystem": "iOS",
                    "applicationCategory": "LifestyleApplication",
                    "downloadUrl": f"https://apps.apple.com/app/apple-store/id6848365000?pt=126731534&ct=smap_web_state_{st['token']}&mt=8",
                    "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                },
                "breadcrumb": {"@id": f"https://smapebtsnapmapandmore.com/{slug}/#breadcrumb"},
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"https://smapebtsnapmapandmore.com/{slug}/#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://smapebtsnapmapandmore.com/"},
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": f"{st['name']} SNAP Benefits" if not st["louisiana"] else "Louisiana SNAP Benefits",
                        "item": f"https://smapebtsnapmapandmore.com/{slug}/",
                    },
                ],
            },
            {"@type": "FAQPage", "mainEntity": faq_ld},
        ],
    }
    ld = json.dumps(graph, indent=2, ensure_ascii=False)
    chips = "\n".join(f"                <li>{e(c)}</li>" for c in st["chips"])
    more_desk = max(counts["online"] - 6, 0)
    more_mob = max(counts["online"] - 4, 0)
    if slug == "illinois":
        rmp_point = RMP_IL
    elif st["rmp"]:
        rmp_point = RMP_YES.format(name=st["name"])
    else:
        rmp_point = RMP_NO.format(name=st["name"])
    point2 = POINT2.format(name=st["name"])
    faq_html = "\n".join(
        f'              <details class="faq"><summary>{e(q)}</summary><p>{e(a)}</p></details>'
        for q, a in faqs
    )
    if st["louisiana"]:
        first_tile = f"""              <div class="fact">
                <dt class="lbl">EBT portal</dt>
                <dd>LifeInCheck</dd>
                <dd class="note">{e(st["deposit_note"])}</dd>
              </div>"""
        glance_h = "Louisiana SNAP at a Glance"
    else:
        first_tile = f"""              <div class="fact">
                <dt class="lbl">Monthly deposits</dt>
                <dd class="big">{e(st["deposit_big"])}</dd>
                <dd class="note">{e(st["deposit_note"])}</dd>
              </div>"""
        glance_h = f"{st['name']} SNAP at a Glance"
    apply_label = f"Apply for {st['name']} SNAP" if not st["louisiana"] else "Apply for Louisiana SNAP"
    footer = FOOTER_LA if st["louisiana"] else FOOTER
    token = st["token"]
    store_href = f"https://apps.apple.com/app/apple-store/id6848365000?pt=126731534&amp;ct=smap_web_state_{token}&amp;mt=8"
    updates = updates_html(st, summary, now)
    n_faq = len(faqs)
    hair = '<span class="hair" aria-hidden="true"></span>'
    snap_stat = (
        f'<div class="stat"><b>{fmt_count(counts["snap_stores"])}</b>'
        f'<span>SNAP stores in {e(st["name"])}</span></div>'
    )
    online_stat = (
        f'<div class="stat"><b>{fmt_count(counts["online"])}</b>'
        f'<span>Online EBT retailers</span></div>'
    )
    rmp_stat = (
        f'<div class="stat"><b>{fmt_count(counts["rmp"])}</b>'
        f'<span>Restaurant Meals</span></div>'
    )
    rmp_mid = counts["rmp"] > 0
    stats_cls = "stats stats3 rmp-mid" if rmp_mid else "stats stats3"
    mid_stat, last_stat = (rmp_stat, online_stat) if rmp_mid else (online_stat, rmp_stat)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{e(title)}</title>
    <meta
      name="description"
      content="{e(desc)}"
    />
    <meta name="apple-itunes-app" content="app-id=6848365000" />
    <meta name="theme-color" content="#1B53CB" />
    <link rel="canonical" href="https://smapebtsnapmapandmore.com/{slug}/" />
    <link rel="icon" type="image/png" href="/favicon.png" />
    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />

    <meta property="og:type" content="website" />
    <meta property="og:site_name" content="SMAP: EBT, SNAP Map &amp; more" />
    <meta property="og:title" content="{e(title_short)}" />
    <meta property="og:description" content="{e(desc)}" />
    <meta property="og:url" content="https://smapebtsnapmapandmore.com/{slug}/" />
    <meta property="og:image" content="https://smapebtsnapmapandmore.com/og-image.png" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="{e(title_short)}" />
    <meta name="twitter:description" content="{e(desc)}" />
    <meta name="twitter:image" content="https://smapebtsnapmapandmore.com/og-image.png" />

    <script type="application/ld+json">
{ld}
    </script>
    <link rel="stylesheet" href="/assets/index-dP_gqhsZ.css" />
    <link rel="stylesheet" href="/assets/state.css" />
    <link rel="stylesheet" href="/assets/glance.css" />
    <link rel="stylesheet" href="/assets/updates.css" />
    <link rel="stylesheet" href="/assets/full.css" />
  </head>
  <body>
    <div class="page">
{PARTICLES}

      <header class="top">
        <a class="brand" href="/">
          <img src="/assets/smap-icon.png" width="36" height="36" alt="" />
          <span>SMAP: EBT, SNAP Map &amp; more</span>
        </a>
        <a class="dl" href="{store_href}">Download</a>
      </header>

      <main>
        <nav class="crumbs" aria-label="Breadcrumb">
          <ol>
            <li><a href="/">Home</a></li>
            <li aria-hidden="true" class="sep">/</li>
            <li><span aria-current="page">{e(st["name"])}</span></li>
          </ol>
        </nav>

        <section class="hero statehero">
          <div class="lock">
            <img src="/assets/smap-icon.png" width="44" height="44" alt="" />
            <span>SMAP: EBT, SNAP Map &amp; more</span>
          </div>
          <h1>{e(st["h1"])}</h1>
          <p class="sub">{e(st["hero"])}</p>
          <div class="cta">
            <span class="cta-note cta-free">Free</span>
            <a class="badge" href="{store_href}"><img src="/assets/download-on-the-app-store.svg" width="150" height="50" alt="Download on the App Store" /></a>
            <span class="cta-note cta-usa">Built in the USA</span>
          </div>
        </section>

        <div class="wrap">
          <section class="glass sec stores d rmp lay-a" aria-labelledby="stores-h">
            <div class="storestxt">
              <h2 id="stores-h">SNAP and EBT Stores in {e(st["name"])}</h2>
              <div class="{stats_cls}">
                {snap_stat}
                {hair}
                {mid_stat}
                {hair}
                {last_stat}
              </div>
              <ol class="cardpoints"><li>{e(rmp_point)}</li><li>{e(point2)}</li></ol>
              <div class="chiprow">
                <ul class="chips" aria-label="Online EBT retailers in {e(st["name"])}">
{chips}
                <li class="moretxt desk">and {more_desk} more in SMAP</li><li class="moretxt mob">and {more_mob} more in SMAP</li>
              </ul>
              </div>
            </div>
            <div class="storesimg" aria-hidden="true">
              <picture>
                <source srcset="/assets/phone-map.webp" type="image/webp" />
                <img src="/assets/phone-map.png" width="780" height="1654" alt="" loading="lazy" />
              </picture>
            </div>
          </section>

          <section class="glass sec glance" aria-labelledby="glance-h">
            <h2 id="glance-h">{e(glance_h)}</h2>
            <dl class="facts">
{first_tile}
              <div class="fact prog">
                <dt class="lbl">SNAP program<span class="infowrap"><button type="button" class="info" aria-label="About the SNAP program name" aria-expanded="false" aria-describedby="prog-tip">{INFO_SVG}</button><span class="tip" role="tooltip" id="prog-tip" hidden>{e(st["program_tip"])}</span></span></dt>
                <dd>{e(st["program_tile"])}</dd>
                <dd class="note">Loaded onto the {e(st["card_loaded"])}</dd>
              </div>
              <div class="fact">
                <dt class="lbl">SNAP helpline</dt>
                <dd><a href="tel:{e(st["helpline_tel"])}">{e(st["helpline"])}</a></dd>
                <dd class="note">{e(st["card_support_label"])} <a href="tel:{e(st["card_tel"])}">{e(st["card_phone"])}</a></dd>
              </div>
            </dl>
            <div class="actions">
              <a class="action" href="{e(st["apply_href"])}" rel="noopener" target="_blank">{APPLY_SVG}<span class="t">{e(apply_label)}</span>{GO_SVG}<span class="sr"> (opens in a new tab)</span></a>
              <a class="action" href="{e(st["balance_href"])}" rel="noopener" target="_blank">{CARD_SVG}<span class="t">{e(st["portal_row"])}</span>{GO_SVG}<span class="sr"> (opens in a new tab)</span></a>
            </div>
          </section>

{updates}          <section class="glass sec" aria-labelledby="faq-h">
            <details class="faqgroup">
            <summary>
              <h2 id="faq-h">{e(st["faq_h"])}</h2>
              <span class="faqcount">{n_faq} questions</span>
            </summary>
            <div class="faqs">
{faq_html}
            </div>
            </details>
          </section>

          <section class="glass sec statesec" aria-labelledby="states-h">
            <h2 id="states-h">Other Primary SNAP States</h2>
            <ul class="states">
{other_states(slug)}
            </ul>
          </section>
        </div>
      </main>

      <footer>
        <div class="frow">
          <div class="fl">
            <img src="/assets/smap-icon.png" width="28" height="28" alt="" />
            <span>SMAP: EBT, SNAP Map &amp; more · Made by helpd</span>
          </div>
          <nav class="flinks" aria-label="Footer">
            <a href="https://helpd.me/smap/privacy">Privacy Policy</a>
            <span aria-hidden="true">·</span>
            <a href="https://helpd.me/smap/terms">Terms</a>
            <span aria-hidden="true">·</span>
            <a href="https://helpd.me/smap/support">Support</a>
          </nav>
        </div>
        <p class="disc">
          {e(footer)}
        </p>
      </footer>
    </div>
{POPOVER_JS}
  </body>
</html>
"""


def existing_updates_block(path: Path) -> str | None:
    if not path.exists():
        return None
    text = path.read_text()
    match = re.search(r"<!-- updates:start -->.*?<!-- updates:end -->\n?", text, re.S)
    return match.group(0) if match else None


def refresh(fetch_live: bool) -> dict:
    now = dt.datetime.now(dt.timezone.utc)
    counts = load_json(COUNTS_PATH, {})
    summaries = load_json(SUMMARIES_PATH, {})
    warnings = []

    if fetch_live:
        try:
            live_counts = fetch_counts()
            for slug, row in live_counts.items():
                prev = counts.get(slug, {})
                counts[slug] = {
                    "snap_stores": row["snap_stores"],
                    "rmp": row["rmp"],
                    "online": prev.get("online"),
                    "source": "usda",
                }
        except Exception as exc:
            warnings.append(f"USDA counts failed: {exc}")

    key = anon_key()
    if fetch_live and key:
        for slug, st in DATA["states"].items():
            try:
                row = fetch_rpc(st["code"], key)
                online = row.get("online_retailers") or []
                counts.setdefault(slug, {})
                counts[slug]["online"] = len(online)
                summary = row.get("ai_summary")
                if summary_usable(summary, now):
                    summaries[slug] = summary
                elif summary and summary.get("national_fallback"):
                    warnings.append(f"{slug}: national_fallback, keeping last summary if any")
                else:
                    # Hide when unusable and do not keep a stale unusable summary forever
                    # unless the fetch itself failed. Unusable live data hides the block.
                    summaries.pop(slug, None)
            except Exception as exc:
                warnings.append(f"{slug}: RPC failed, keeping last good summary ({exc})")
    elif fetch_live and not key:
        warnings.append("SMAP_SUPABASE_ANON_KEY missing; keeping last summaries and hiding blocks with no data")

    for slug, st in DATA["states"].items():
        row = counts.get(slug) or {}
        if not row.get("snap_stores") or row.get("online") is None:
            raise SystemExit(f"missing counts for {slug}")
        html_out = render_page(slug, st, row, summaries.get(slug), now)
        path = ROOT / slug / "index.html"
        path.write_text(html_out)

    save_json(COUNTS_PATH, counts)
    # Store only display fields, never the API key.
    slim = {}
    for slug, summary in summaries.items():
        slim[slug] = {
            "bullets": summary.get("bullets") or [],
            "sources": summary.get("sources") or [],
            "updated_at": summary.get("updated_at"),
            "national_fallback": bool(summary.get("national_fallback")),
            "scope": summary.get("scope"),
        }
    save_json(SUMMARIES_PATH, slim)

    sitemap_path = ROOT / "sitemap.xml"
    existing_sitemap = sitemap_path.read_text() if sitemap_path.exists() else ""
    lastmods = dict(re.findall(r"<loc>https://smapebtsnapmapandmore.com/([^<]+)/</loc>\s*<lastmod>([^<]+)</lastmod>", existing_sitemap))
    today = dt.datetime.now(ET).date().isoformat()
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', "  <url>", "    <loc>https://smapebtsnapmapandmore.com/</loc>", "  </url>"]
    for slug in DATA["order"]:
        page = (ROOT / slug / "index.html").read_text()
        old_page_path = ROOT / slug / "index.html"
        # lastmod moves only when this build actually changed the page, or on a live refresh.
        stamp = today if fetch_live else lastmods.get(slug, today)
        if not fetch_live:
            stamp = lastmods.get(slug, today)
        sitemap += [
            "  <url>",
            f"    <loc>https://smapebtsnapmapandmore.com/{slug}/</loc>",
            f"    <lastmod>{stamp}</lastmod>",
            "  </url>",
        ]
        _ = page, old_page_path
    sitemap.append("</urlset>")
    sitemap_path.write_text("\n".join(sitemap) + "\n")
    return {"warnings": warnings, "counts": counts}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Rebuild HTML from committed counts and summaries")
    args = parser.parse_args()
    result = refresh(fetch_live=not args.offline)
    for warning in result["warnings"]:
        print("WARN:", warning, file=sys.stderr)
    print("built", len(DATA["states"]), "state pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
