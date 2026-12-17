"""MkDocs hook: the site is served by Cloudflare Pages, which answers /page.html with a redirect to /page (and
/dir/index.html to /dir/). Search engines should see the final addresses, so the canonical link of every page and
the sitemap name them without ".html"; the pages themselves keep linking to .html files (use_directory_urls: false),
which keeps the old data.rotonyx.com/docs/... links working."""
import os
import re

_CLEAN = re.compile(r'(https://[^"<\s]+?)(?:/index)?\.html(?=["<])')


def _clean(text):
    return _CLEAN.sub(lambda m: m.group(1) if not m.group(0).endswith("/index.html") else m.group(1) + "/", text)


def on_post_page(output, page, config, **kwargs):
    return re.sub(r'(<link rel="canonical" href=")([^"]+)(")', lambda m: m.group(1) + _clean(m.group(2) + '"')[:-1] + m.group(3), output)


def on_post_build(config, **kwargs):
    path = os.path.join(config["site_dir"], "sitemap.xml")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(_clean(text))
