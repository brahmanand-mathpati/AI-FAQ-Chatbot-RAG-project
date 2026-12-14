import pytest

from faqbot import add_page, config
from faqbot.documents import load_documents, read_document


def test_demo_documents_have_titles_dates_and_sections():
    docs = {p.name: read_document(p) for p in config.DOCS_DIR.iterdir()}
    assert {p.rsplit(".", 1)[1] for p in docs} == {"pdf", "docx", "html", "md", "xlsx"}
    for name, doc in docs.items():
        assert doc.title and doc.updated, name
        assert len(doc.sections) >= 5, name
    fees = docs["fees-and-payments.pdf"]
    assert fees.sections[0].heading == "General physician consultation"
    assert "Rs 600" in " ".join(fees.sections[0].paragraphs)


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1252"])
def test_faq_sheet_from_excel_on_windows(tmp_path, encoding):
    path = tmp_path / "parking-questions.csv"
    path.write_bytes('Topic,Question,Answer\nCars,Is parking free?,"Yes – for 2 hours, then Rs 30."\n,,\nCars,No answer yet?,\n'.encode(encoding))
    doc = read_document(path)
    assert [s.heading for s in doc.sections] == ["Is parking free?"]
    assert doc.sections[0].paragraphs == ["Yes – for 2 hours, then Rs 30."]


def test_sheet_without_the_right_columns_is_refused(tmp_path):
    path = tmp_path / "prices.csv"
    path.write_text("Name,Price\nTea,20\n")
    with pytest.raises(ValueError, match="Question"):
        read_document(path)


class Page:
    headers = {"content-type": "text/html; charset=utf-8"}
    text = "<html><head><title>Help</title></head><body><h2>Returns</h2><p>Bring it back within 14 days.</p></body></html>"

    def raise_for_status(self):
        return self


def test_add_page_saves_and_indexes_a_web_page(monkeypatch):
    monkeypatch.setattr(add_page.httpx, "get", lambda *a, **k: Page())
    monkeypatch.setattr(add_page.sys, "argv", ["add_page", "https://shop.example.com/help/returns"])
    add_page.main()
    saved = config.DOCS_DIR / "shop-example-com-help-returns.html"
    assert read_document(saved).sections[0].heading == "Returns"
    saved.unlink()


def test_add_page_refuses_other_kinds_of_address(monkeypatch):
    monkeypatch.setattr(add_page.sys, "argv", ["add_page", "file:///etc/passwd"])
    with pytest.raises(SystemExit):
        add_page.main()


def test_load_documents_reports_a_broken_file_and_keeps_the_rest():
    broken = config.DOCS_DIR / "broken.pdf"
    broken.write_bytes(b"not a pdf")
    try:
        docs, problems = load_documents(config.DOCS_DIR)
    finally:
        broken.unlink()
    assert len(docs) == 6
    assert len(problems) == 1 and "broken.pdf" in problems[0]
