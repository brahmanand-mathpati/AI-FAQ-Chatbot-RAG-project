"""The Streamlit page, run without a browser. Skipped when Streamlit is not installed."""

import importlib

import pytest

from faqbot import config

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


@pytest.fixture
def page(monkeypatch):
    # The page reads its settings again at start. Here that would undo the test settings in conftest.py.
    monkeypatch.setattr(importlib, "reload", lambda module: module)
    at = AppTest.from_file(str(config.ROOT / "streamlit_app.py"), default_timeout=120).run()
    assert not at.exception
    return at


def ask(at, question):
    at.chat_input(key="question").set_value(question).run()
    assert not at.exception
    return at


def test_first_screen(page):
    assert page.title[0].value == "Ask before you visit"
    assert [b.label for b in page.button] == config.BUSINESS["starters"]
    assert any("not a person" in m.value for m in page.markdown)


def test_answer_shows_its_passage(page):
    page.button(key="starter_0").click().run()
    assert not page.exception
    assert page.expander[0].label.startswith("1\\. Fees and payments")
    assert any("600" in m.value for m in page.expander[0].markdown)


def test_emergency_gives_the_number_to_call(page):
    ask(page, "my father has chest pain")
    assert page.subheader[0].value == f"Call {config.BUSINESS['emergency']} now"
    assert page.link_button[0].url == f"tel:{config.BUSINESS['emergency']}"


def test_new_chat_goes_back_to_the_first_screen(page):
    ask(page, "hello")
    page.button(key="new_chat").click().run()
    assert page.title[0].value == "Ask before you visit"


def test_questions_per_minute_are_limited(page):
    for _ in range(20):
        ask(page, "hello")
    assert not any("wait a minute" in w.value for w in page.warning)
    ask(page, "hello")
    assert any("wait a minute" in w.value for w in page.warning)


def test_visitor_text_is_not_treated_as_formatting(page):
    ask(page, "**hi** :red[x]")
    assert any(m.value == r"\*\*hi\*\* \:red\[x\]" for m in page.markdown)
