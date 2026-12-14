import json

import pytest
from fastapi.testclient import TestClient

from faqbot import config, server

STAFF = {"Authorization": f"Bearer {config.ADMIN_TOKEN}"}


@pytest.fixture
def web():
    server.recent.clear()
    for path in (server.SAVED_CHATS, server.FEEDBACK):
        path.unlink(missing_ok=True)
    return TestClient(server.app)


def test_pages_load_and_only_the_chat_can_be_embedded(web):
    for path in ("/", "/staff", "/widget-example", "/static/widget.js"):
        page = web.get(path)
        assert page.status_code == 200, path
        allowed = "https://www.example.com" in page.headers["content-security-policy"]
        assert allowed == (path == "/")


def test_answer_names_its_document(web):
    result = web.post("/api/ask", json={"question": "What are the parking charges?"}).json()
    assert result["sources"][0]["title"] == "About the clinic"
    assert result["sources"][0]["updated"]


def test_chats_are_saved_only_with_consent(web):
    web.post("/api/ask", json={"question": "What is the Wi-Fi password?"})
    assert not server.SAVED_CHATS.exists()
    web.post("/api/ask", json={"question": "Do you sell spectacles?", "save": True})
    saved = [json.loads(line) for line in server.SAVED_CHATS.read_text(encoding="utf-8").splitlines()]
    assert [s["question"] for s in saved] == ["Do you sell spectacles?"]


def test_votes_keep_the_question_only_with_consent(web):
    vote = {"helpful": False, "question": "secret", "sections": [["fees-and-payments.pdf", 0], ["nope.pdf", 2]]}
    web.post("/api/feedback", json=vote)
    assert "secret" not in server.FEEDBACK.read_text(encoding="utf-8")
    web.post("/api/feedback", json={**vote, "save": True, "helpful": True})
    seen = web.get("/api/staff/overview", headers=STAFF).json()["feedback"]
    assert seen == {"yes": 1, "no": 1, "weak_topics": [["Fees and payments: General physician consultation", 1]]}


def test_too_many_questions_are_slowed_down(web):
    codes = [web.post("/api/ask", json={"question": "hello"}).status_code for _ in range(21)]
    assert codes == [200] * 20 + [429]


def test_staff_needs_the_password(web):
    assert web.get("/api/staff/overview").status_code == 401
    assert web.get("/api/staff/overview", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert web.delete("/api/staff/documents/fees-and-payments.pdf").status_code == 401


def test_guessing_the_password_is_slowed_down(web):
    codes = [web.post("/api/staff/reindex", headers={"Authorization": f"Bearer {n}"}).status_code for n in range(22)]
    assert codes[-1] == 429


def test_staff_can_add_replace_and_remove_a_document(web):
    def upload(answer):
        body = f"Question,Answer\nDo you have a lift?,{answer}\n"
        return web.post("/api/staff/documents", headers=STAFF, files={"file": ("../lift.csv", body.encode())})

    ask = lambda: web.post("/api/ask", json={"question": "Do you have a lift?"}).json()["parts"][0]["text"]
    assert upload("Yes next to the pharmacy.").json()["file"] == "lift.csv"
    assert ask() == "Yes next to the pharmacy."
    upload("It is being repaired.")
    assert ask() == "It is being repaired."
    assert web.delete("/api/staff/documents/lift.csv", headers=STAFF).status_code == 200
    assert not (config.DOCS_DIR / "lift.csv").exists()


def test_an_unreadable_upload_never_replaces_a_good_file(web):
    before = (config.DOCS_DIR / "fees-and-payments.pdf").read_bytes()
    answer = web.post("/api/staff/documents", headers=STAFF, files={"file": ("fees-and-payments.pdf", b"broken")})
    assert answer.status_code == 422
    assert (config.DOCS_DIR / "fees-and-payments.pdf").read_bytes() == before
    assert web.post("/api/staff/documents", headers=STAFF, files={"file": ("run.exe", b"x")}).status_code == 422


def test_files_outside_the_documents_folder_stay_private(web):
    for name in ("..%2fbusiness.json", "..%5c.env", ".env", "%2e%2e%2f.env"):
        assert web.get(f"/documents/{name}").status_code == 404
    assert "attachment" in web.get("/documents/about-the-clinic.html").headers["content-disposition"]
