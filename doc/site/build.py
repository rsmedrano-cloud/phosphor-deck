#!/usr/bin/env python3
"""Builds site/src/content/docs/ (an Astro + Starlight site, published to
GitHub Pages) from doc/manual/*.md -- the exact same single source `phosphor
help` (in the deck) and `phosphor docs` (AGENTS.md, for AI assistants)
already read. A third reader, not a second copy: never edit the generated
pages by hand, edit the manual and run this again.

    python3 doc/site/build.py

This script only turns each manual page into a page Starlight understands
(front matter, image paths rewritten to be site-root-relative) and copies
doc/img alongside it as a public asset. The actual site (nav, search, theme,
the terminal-framed code blocks) is site/'s own Astro + Starlight build:

    cd site && npm install && npm run build

CI runs both steps (see .github/workflows/pages.yml).
"""
import os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "lib"))
import docs  # noqa: E402  (ORDER, page(): the same manual reader phosphor docs uses)

SITE = os.path.join(REPO, "site")
# doc/img is copied into site/src/assets/img (not public/img): a path
# relative to a content file there, not a site-root-absolute one, is what
# lets Astro's own image pipeline find, optimize and correctly base-prefix
# it (astro.config.mjs sets `base: '/phosphor-deck'`; a literal `/img/...`
# in markdown skips that prefix -- only Vite-processed asset imports get
# it -- and 404s once deployed; a *relative* path with no leading "/",
# on the other hand, only resolves if Astro can actually locate a real
# file there, which public/ assets aren't). A manual page's source sits at
# src/content/docs/manual/NAME.md, three levels above src/ -- so
# `../img/x.png` (doc/manual's own path, one level up to doc/) becomes
# `../../../assets/img/x.png` here.
IMG_LINK = re.compile(r"\(\.\./img/")

TOPIC_TITLES = {
    "concepts": "Concepts", "tour": "What you get", "install": "Install", "patterns": "Patterns",
    "profile": "The profile", "commands": "Commands", "keys": "Keys",
    "phones": "Screens", "workspaces": "Workspaces", "mentions": "Mentions",
    "web": "The deck in a browser", "tunnels": "Tunnels", "clipboard": "Clipboard",
    "privacy": "Privacy", "api": "What's promised", "troubleshooting": "Troubleshooting",
}


def front_matter(title, order):
    return "---\ntitle: %s\nsidebar:\n  order: %d\n---\n\n" % (title, order)


def convert_body(md):
    """../img/x.png (doc/manual's own relative path) -> a path relative to
    site/src/content/docs/manual/, where Astro's image pipeline can find
    what copy_images() below puts at site/src/assets/img/ (see IMG_LINK)."""
    return IMG_LINK.sub("(../../../assets/img/", md)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def build_index():
    """The site's first page: doc/site/landing.mdx (hand-kept), with the
    manual's topics filled in as cards from the manual's own index -- reused
    instead of a second, hand-kept list of what the manual covers."""
    readme = open(os.path.join(docs.MAN, "README.md")).read()
    table = readme.split("| topic | what it covers |", 1)[1].split("\n\n", 1)[0]
    cards = []
    for line in table.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 2 or cells[0] not in docs.ORDER:
            continue
        name, what = cells
        # A relative link (no leading "/"): this page is the site root, and a
        # literal "/" would skip astro.config.mjs's `base` (see IMG_LINK).
        cards.append('  <LinkCard title="%s" description="%s" href="manual/%s/" />'
                     % (TOPIC_TITLES[name], (what[:1].upper() + what[1:]).replace("`", "").replace('"', "&quot;"), name))
    landing = open(os.path.join(HERE, "landing.mdx")).read()
    assert "{/* MANUAL */}" in landing, "doc/site/landing.mdx lost its {/* MANUAL */} marker"
    assert "__LOGO_SVG__" in landing, "doc/site/landing.mdx lost its __LOGO_SVG__ marker"
    body = landing.replace("{/* MANUAL */}", "\n".join(cards))
    body = body.replace("__LOGO_SVG__", themed_logo().replace("'", "''"))
    write(os.path.join(SITE, "src", "content", "docs", "index.mdx"), body)


def build_pages():
    out = os.path.join(SITE, "src", "content", "docs", "manual")
    for i, name in enumerate(docs.ORDER, start=1):
        md = docs.page(name)
        md = re.sub(r"^# .+\n", "", md, count=1)  # the title becomes front matter's title instead
        body = convert_body(md)
        write(os.path.join(out, name + ".md"), front_matter(TOPIC_TITLES[name], i) + body)


def copy_images():
    src = os.path.join(REPO, "doc", "img")
    dst = os.path.join(SITE, "src", "assets", "img")
    if os.path.exists(dst):
        shutil.rmtree(dst)
    if os.path.exists(src):
        shutil.copytree(src, dst)


def themed_logo():
    """doc/img/logo/logo.svg drawn in the screen color picked on the site
    instead of fixed p31 green: its strokes take currentColor (the CSS sets
    it to the theme's accent) and its square the theme's background."""
    svg = open(os.path.join(REPO, "doc", "img", "logo", "logo.svg")).read()
    assert "#050b06" in svg and "#33ff44" in svg, "logo.svg's colors changed: update themed_logo()"
    svg = svg.replace('fill="#050b06"', 'style="fill: var(--phosphor-logo-bg, #050b06)"')
    svg = svg.replace('"#33ff44"', '"currentColor"')
    svg = svg.replace("<svg ", '<svg class="phosphor-logo" role="img" aria-label="Phosphor Deck" fill="none" ', 1)
    return re.sub(r"\n\s*", "", svg).strip()


def copy_logo():
    """The logo, in the theme's colors (themed_logo), where the site's own
    title (src/components/PhosphorSiteTitle.astro) imports it from: written
    here, so `npm run build` needs nothing outside site/ once this script
    has run. The landing's hero inlines the same SVG (build_index)."""
    dst = os.path.join(SITE, "src", "assets", "logo.svg")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    write(dst, themed_logo() + "\n")


def main():
    docs_dir = os.path.join(SITE, "src", "content", "docs")
    if os.path.exists(docs_dir):
        shutil.rmtree(docs_dir)
    os.makedirs(docs_dir)
    build_index()
    build_pages()
    copy_images()
    copy_logo()
    print("site/src/content/docs/ built: %d manual pages + index" % len(docs.ORDER))


if __name__ == "__main__":
    main()
