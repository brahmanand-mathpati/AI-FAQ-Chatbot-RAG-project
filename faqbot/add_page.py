"""Save a page from the business's own website as a document:

    python -m faqbot.add_page https://www.example.com/faq
"""

import re
import sys
from urllib.parse import urlparse

import httpx

from . import config
from .documents import read_document
from .search import build_index


def main():
    if len(sys.argv) != 2 or urlparse(sys.argv[1]).scheme not in ("http", "https"):
        raise SystemExit(__doc__)
    url = sys.argv[1]
    try:
        page = httpx.get(url, follow_redirects=True, timeout=20).raise_for_status()
    except httpx.HTTPError as error:
        raise SystemExit(f"Could not open that page: {error}")
    if "html" not in page.headers.get("content-type", ""):
        raise SystemExit("That link is not a web page. Download the file into documents/ instead.")
    parts = urlparse(url)
    name = re.sub(r"[^a-z0-9]+", "-", f"{parts.netloc}{parts.path}".lower()).strip("-")[:80] + ".html"
    path = config.DOCS_DIR / name
    path.write_text(page.text, encoding="utf-8")
    try:
        doc = read_document(path)
    except ValueError as error:
        path.unlink()
        raise SystemExit(f"Nothing to read on that page ({error}). It may be built with JavaScript.")
    result = build_index()
    print(f"Saved {name} with {len(doc.sections)} sections. The index now has {result['passages']} passages.")


if __name__ == "__main__":
    main()
