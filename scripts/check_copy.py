#!/usr/bin/env python3
"""Copy and structure checks for SMAP state pages."""

from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATES = [
    "arizona", "california", "florida", "georgia", "illinois", "louisiana", "michigan",
    "new-jersey", "new-york", "north-carolina", "ohio", "pennsylvania", "tennessee",
    "texas", "virginia", "washington",
]
ALLOWED_HYPHEN = re.compile(
    r"("
    r"\b\d{3}-\d{3}-\d{4}\b|"
    r"\b1-\d{3}-[A-Z0-9]+-[A-Z0-9]+\b|"
    r"\b1-\d{3}-\d{3}-\d{4}\b|"
    r"Winn-Dixie|H-E-B|Health-e-Arizona(?: Plus)?"
    r")"
)
NOTE = (
    "AI summary of USDA and state sources. It can contain mistakes. "
    "SMAP is not a government agency. Check with your state agency for the latest details."
)


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skip = 0
        self.in_script = False
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip += 1
        if tag == "script":
            self.in_script = True
        if tag == "style":
            self.in_style = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.skip:
            self.skip -= 1
        if tag == "script":
            self.in_script = False
        if tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.skip:
            return
        self.parts.append(data)


def visible_text(html: str) -> str:
    parser = VisibleText()
    parser.feed(html)
    return "".join(parser.parts)


def faq_pairs(html: str) -> list[tuple[str, str]]:
    return re.findall(
        r'<details class="faq"><summary>(.*?)</summary><p>(.*?)</p></details>',
        html,
        re.S,
    )


def jsonld_faqs(html: str) -> list[tuple[str, str]]:
    match = re.search(r'<script type="application/ld\+json">\s*(\{.*?\})\s*</script>', html, re.S)
    if not match:
        raise AssertionError("missing JSON-LD")
    data = json.loads(match.group(1))
    faqs = []
    for node in data["@graph"]:
        if node.get("@type") == "FAQPage":
            for item in node["mainEntity"]:
                faqs.append((item["name"], item["acceptedAnswer"]["text"]))
    return faqs


def unescape(text: str) -> str:
    return (
        text.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#x27;", "'")
    )


def check_dashes(label: str, text: str, errors: list[str]) -> None:
    if "–" in text or "—" in text:
        errors.append(f"{label}: en or em dash in visible copy")
    stripped = ALLOWED_HYPHEN.sub("", text)
    if "-" in stripped:
        # show a short window around the first leftover hyphen
        i = stripped.index("-")
        snippet = stripped[max(0, i - 24) : i + 24].replace("\n", " ")
        errors.append(f"{label}: hyphen in prose near {snippet!r}")


def main() -> int:
    errors: list[str] = []
    sitemap = (ROOT / "sitemap.xml").read_text()
    for slug in STATES:
        path = ROOT / slug / "index.html"
        html = path.read_text()
        loc = f"https://smapebtsnapmapandmore.com/{slug}/"
        if loc not in sitemap:
            errors.append(f"{slug}: missing from sitemap")
        if f'rel="canonical" href="{loc}"' not in html:
            errors.append(f"{slug}: canonical mismatch")
        vis = visible_text(html)
        check_dashes(slug, vis, errors)
        if re.search(r"[\U0001F300-\U0001FAFF]", vis):
            errors.append(f"{slug}: emoji in visible copy")
        if "every store" in vis.lower():
            errors.append(f"{slug}: hero still says every store")
        if "Check EBT Balance" in vis:
            errors.append(f"{slug}: old balance button text")
        if "or any EBT provider" not in vis:
            errors.append(f"{slug}: footer missing EBT provider")
        if "stores that accept EBT" not in vis:
            errors.append(f"{slug}: hero missing stores that accept EBT")
        stores = re.search(r'<section class="glass sec stores.*?</section>', html, re.S)
        if not stores:
            errors.append(f"{slug}: missing stores card")
        else:
            if "download-on-the-app-store" in stores.group(0):
                errors.append(f"{slug}: stores card has an App Store badge")
        if 'class="notice"' in html:
            errors.append(f"{slug}: notice row still present")
        if "<span>Restaurant Meals</span>" not in html:
            errors.append(f"{slug}: missing Restaurant Meals label")
        if "Restaurant Meals Program sites" in vis:
            errors.append(f"{slug}: old Restaurant Meals Program sites label still present")
        if "Restaurants that take EBT" in vis:
            errors.append(f"{slug}: old restaurants label still present")
        if "hot prepared foods, or non food items" in vis:
            errors.append(f"{slug}: old What can I buy sentence still present")
        if "hot rotisserie chicken, which became eligible December 23, 2026" not in vis:
            errors.append(f"{slug}: missing rotisserie chicken exception")
        visible_faqs = [(unescape(q), unescape(a)) for q, a in faq_pairs(html)]
        ld_faqs = jsonld_faqs(html)
        if visible_faqs != ld_faqs:
            errors.append(f"{slug}: FAQ JSON-LD does not match visible FAQ")
        if f"{len(visible_faqs)} questions" not in html:
            errors.append(f"{slug}: FAQ count mismatch")
        if 'details class="faqgroup"' not in html or " open" in html.split("faqgroup", 1)[1][:40]:
            errors.append(f"{slug}: questions card should start collapsed")
        if "Latest " in vis and "SNAP updates" in vis:
            if NOTE not in vis:
                errors.append(f"{slug}: updates note mismatch")
            if f"Official {slug.replace('-', ' ').title()} SNAP site" not in vis and slug != "new-york" and slug != "new-jersey" and slug != "north-carolina":
                # title case handles most; special-case multiword names
                pass
            name = {
                "new-york": "New York",
                "new-jersey": "New Jersey",
                "north-carolina": "North Carolina",
            }.get(slug, slug.replace("-", " ").title())
            if f"Official {name} SNAP site" not in vis:
                errors.append(f"{slug}: missing official SNAP site link")
        if slug == "new-jersey":
            if not re.search(r"<b>0</b><span>Restaurant Meals</span>", html):
                errors.append("new-jersey: restaurants count must be 0")
        if slug == "louisiana":
            if "Louisiana SNAP &amp; EBT Stores and Benefits" not in html and "Louisiana SNAP & EBT Stores and Benefits" not in html:
                errors.append("louisiana: H1 mismatch")
            if "LifeInCheck EBT Portal" not in vis:
                errors.append("louisiana: missing LifeInCheck portal row")
            title = re.search(r"<title>(.*?)</title>", html).group(1)
            desc = re.search(r'name="description"\s+content="(.*?)"', html, re.S).group(1)
            hero = re.search(r'<p class="sub">(.*?)</p>', html).group(1)
            if "LifeInCheck" in title or "LifeInCheck" in desc or "LifeInCheck" in hero:
                errors.append("louisiana: LifeInCheck must stay out of title, meta, and hero")
            if "January 12, 2028" in html:
                errors.append("louisiana: old January 12, 2028 restriction date")
            if "February 17, 2028" not in vis:
                errors.append("louisiana: missing February 17, 2028 restriction date")
        if slug == "illinois" and "Illinois offers the Restaurant Meals Program, so eligible SNAP households, such as older adults age 60 or older, people with disabilities, people experiencing homelessness and their spouses, can use EBT for hot meals at participating restaurants." not in vis:
            errors.append("illinois: RMP point must use statewide Restaurant Meals Program wording")
        if slug == "illinois" and ("Cook and Franklin counties" in vis or "Cook County" in vis or "Franklin County" in vis):
            errors.append("illinois: county limit wording still present")
        if slug == "virginia" and "carbonated sweetened beverages, such as soda and carbonated energy drinks" not in vis:
            errors.append("virginia: restriction sentence mismatch")
        if slug == "california":
            if "every store" in vis.lower() or "Check EBT Balance" in vis:
                errors.append("california: hero or portal button still uses mock copy")
            if "California EBT Portal" not in vis:
                errors.append("california: missing California EBT Portal")
        if slug != "louisiana":
            if "SMAP is not affiliated with the USDA, any federal or state government agency, or any EBT provider." not in vis:
                errors.append(f"{slug}: footer mismatch")
    if errors:
        print("COPY CHECK FAILED")
        for err in errors:
            print(" -", err)
        return 1
    print("copy check passed for", len(STATES), "state pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
