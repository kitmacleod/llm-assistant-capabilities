"""Add search and sharing details that Quarto does not write itself.

Quarto runs this after each render. It is safe to run more than once.
"""
import html
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "_site"
BASE = "https://kitmacleod.github.io/llm-assistant-capabilities/"
MARK = "<!-- added by scripts/seo.py -->"


def first(pattern, text):
    found = re.search(pattern, text, re.S)
    return html.unescape(found[1]).strip() if found else ""


for page in SITE.rglob("*.html"):
    text = page.read_text(encoding="utf-8")
    if MARK in text or "</head>" not in text or "site_libs" in page.parts:
        continue
    path = page.relative_to(SITE).as_posix()
    if path == "404.html":
        extra = ['<meta name="robots" content="noindex">']
    else:
        url = BASE + ("" if path == "index.html" else path)
        report = path.startswith("models/")
        name = first(r'<h1 class="title"[^>]*>(.*?)</h1>', text)
        extra = [f'<meta property="og:url" content="{url}">',
                 f'<meta property="og:type" content="{"article" if report else "website"}">']
        data = []
        if path != "index.html":
            data.append({"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Dashboard", "item": BASE},
                {"@type": "ListItem", "position": 2, "name": name, "item": url}]})
        if report:
            data.append({
                "@type": "TechArticle", "headline": name, "url": url, "inLanguage": "en-GB",
                "description": first(r'<meta name="description" content="(.*?)">', text),
                "datePublished": first(r'<meta name="dcterms.date" content="(.*?)">', text),
                "author": {"@type": "Person", "name": "Kit Macleod", "url": "https://github.com/kitmacleod"},
                "image": BASE + "assets/social-card.png",
                "license": "https://creativecommons.org/licenses/by/4.0/"})
        if data:
            body = json.dumps({"@context": "https://schema.org", "@graph": data}).replace("</", "<\\/")
            extra.append(f'<script type="application/ld+json">{body}</script>')
    page.write_text(text.replace("</head>", "\n".join([MARK, *extra, "</head>"]), 1), encoding="utf-8")

# The dashboard's preferred address is the folder, not index.html.
sitemap = SITE / "sitemap.xml"
if sitemap.exists():
    sitemap.write_text(sitemap.read_text(encoding="utf-8").replace(BASE + "index.html<", BASE + "<"), encoding="utf-8")
