"""Unit tests run on a temporary copy of the documents, with no AI key and no network."""

import shutil
import tempfile
from pathlib import Path

from faqbot import config

_tmp = Path(tempfile.mkdtemp(prefix="faqbot-tests-"))
shutil.copytree(config.DOCS_DIR, _tmp / "documents")
config.DOCS_DIR = _tmp / "documents"
config.DATA_DIR = _tmp / "data"
config.INDEX_DIR = config.DATA_DIR / "index"
config.REPORT_FILE = config.DATA_DIR / "test-results.json"
config.LLM = None
config.ADMIN_TOKEN = "unit-test-password"
config.ALLOWED_SITES = "https://www.example.com"


def pytest_sessionfinish():
    shutil.rmtree(_tmp, ignore_errors=True)
