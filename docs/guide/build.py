"""Turn guide.html into docs/project-guide.pdf with Edge or Chrome: python docs/guide/build.py"""

import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "project-guide.pdf"
BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    shutil.which("google-chrome"), shutil.which("chromium"),
]


def render(browser: str, html: str):
    page = HERE / "_print.html"  # beside guide.html so its links to images and fonts work
    page.write_text(html, encoding="utf-8")
    OUT.unlink(missing_ok=True)
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            subprocess.run([browser, "--headless=new", f"--user-data-dir={profile}", "--no-first-run",
                            "--no-pdf-header-footer", "--generate-pdf-document-outline",
                            f"--print-to-pdf={OUT}", page.as_uri()], check=True, capture_output=True, timeout=120)
            for _ in range(60):  # the browser can return before the file is written
                if OUT.exists() and OUT.read_bytes()[-1024:].rstrip().endswith(b"%%EOF"):
                    return
                time.sleep(0.5)
            sys.exit("The browser did not write the PDF.")
    finally:
        page.unlink()


def main():
    browser = next((b for b in BROWSERS if b and Path(b).exists()), None)
    if not browser:
        sys.exit("Install Microsoft Edge or Google Chrome first.")
    html = (HERE / "guide.html").read_text(encoding="utf-8")
    headings = re.findall(r'<h2 id="(.+?)">(.+?)</h2>', html)

    def contents(pages: dict) -> str:
        rows = "".join(f'<li><a href="#{i}">{title} <span>{pages.get(title, "")}</span></a></li>' for i, title in headings)
        return html.replace('<ol id="contents"></ol>', f'<ol id="contents">{rows}</ol>')

    render(browser, contents({}))
    # The second pass fills in the page numbers found in the first.
    pdf = PdfReader(OUT)
    pages = {title: pdf.get_destination_page_number(pdf.named_destinations[f"/{i}" if f"/{i}" in pdf.named_destinations else i]) + 1
             for i, title in headings}
    render(browser, contents(pages))
    print(f"{OUT.name}: {len(PdfReader(OUT).pages)} pages")


if __name__ == "__main__":
    main()
