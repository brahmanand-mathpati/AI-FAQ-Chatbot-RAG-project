"""The web app: python -m faqbot.server"""

import json
import os
import re
import secrets
import threading
import time
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .answer import Bot
from .documents import SUPPORTED, read_document
from .search import build_index

WEB = config.ROOT / "web"
SAVED_CHATS = config.DATA_DIR / "saved-chats.jsonl"
FEEDBACK = config.DATA_DIR / "feedback.jsonl"
MAX_UPLOAD = 10 * 1024 * 1024
QUESTIONS_PER_MINUTE = 20

app = FastAPI(title=f"{config.BUSINESS['name']} assistant", docs_url=None, redoc_url=None, openapi_url=None)
bot = Bot()
recent: dict[str, deque] = defaultdict(deque)
indexing = threading.Lock()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
        f"frame-ancestors 'self' {config.ALLOWED_SITES if request.url.path == '/' else ''}".strip())
    if request.url.path.startswith(("/static", "/staff", "/widget")) or request.url.path == "/":
        response.headers["Cache-Control"] = "no-cache"
    return response


def append(path: Path, record: dict):
    config.DATA_DIR.mkdir(exist_ok=True)
    record = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def limit(request: Request):
    """Simple per-visitor limit. Behind a proxy, set FORWARDED_ALLOW_IPS so visitors are told apart."""
    now, who = time.monotonic(), request.client.host if request.client else "unknown"
    if len(recent) > 5000:
        recent.clear()
    times = recent[who]
    while times and now - times[0] > 60:
        times.popleft()
    if len(times) >= QUESTIONS_PER_MINUTE:
        raise HTTPException(429, "That's a lot of questions at once. Please wait a minute and try again.")
    times.append(now)


class Turn(BaseModel):
    question: str = Field(max_length=400)
    answer: str = Field(max_length=2000)


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=400)
    history: list[Turn] = Field(default=[], max_length=10)
    save: bool = False


@app.get("/api/info")
def info():
    return {**config.BUSINESS, "ai": bot.client is not None}


@app.post("/api/ask", dependencies=[Depends(limit)])
def ask(body: Ask):
    if not body.question.strip():
        raise HTTPException(422, "Please type a question.")
    result = bot.ask(body.question, [t.model_dump() for t in body.history])
    if body.save:  # only when the visitor ticked the box
        append(SAVED_CHATS, {"question": body.question.strip(), "kind": result["kind"],
                             "answer": " ".join(p["text"] for p in result["parts"])})
    return result


class Feedback(BaseModel):
    helpful: bool
    question: str = Field(min_length=1, max_length=400)
    sections: list[tuple[str, int]] = Field(default=[], max_length=10)
    save: bool = False


@app.post("/api/feedback", dependencies=[Depends(limit)])
def feedback(body: Feedback):
    """Always keep the vote and which sections were used. Keep the question only with consent."""
    known = {d["file"]: d for d in bot.index.docs}
    topics = [f"{known[f]['title']}: {known[f]['sections'][n]['heading']}" for f, n in body.sections
              if f in known and 0 <= n < len(known[f]["sections"])]
    append(FEEDBACK, {"helpful": body.helpful, "topics": topics,
                      **({"question": body.question.strip()} if body.save else {})})
    return {"ok": True}


@app.get("/api/documents")
def documents():
    return bot.index.docs


def document_path(name: str) -> Path:
    path = config.DOCS_DIR / name
    if Path(name).name != name or path.suffix.lower() not in SUPPORTED or not path.is_file():
        raise HTTPException(404, "That document does not exist.")
    return path


@app.get("/documents/{name}")
def original(name: str):
    path = document_path(name)
    # PDFs open in the browser. Everything else downloads, so an HTML file cannot run on this site.
    inline = path.suffix.lower() == ".pdf"
    return FileResponse(path, headers={
        "Content-Disposition": f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(name)}"})


def staff(authorization: str = Header(default=""), _=Depends(limit)):  # limited, so passwords cannot be guessed quickly
    if not config.ADMIN_TOKEN:
        raise HTTPException(403, "The staff page is switched off. Set ADMIN_TOKEN in .env to turn it on.")
    if not secrets.compare_digest(authorization.encode(), f"Bearer {config.ADMIN_TOKEN}".encode()):
        raise HTTPException(401, "That password is not right.")


@app.get("/api/staff/overview", dependencies=[Depends(staff)])
def overview():
    try:
        report = json.loads(config.REPORT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        report = None
    unanswered = [{"at": c["at"], "question": c["question"]} for c in read_lines(SAVED_CHATS) if c["kind"] == "unknown"]
    votes = read_lines(FEEDBACK)
    unhelpful = Counter(t for v in votes if not v["helpful"] for t in v["topics"])
    return {
        "built": bot.index.built, "passages": len(bot.index.chunks),
        "documents": [{"file": d["file"], "title": d["title"], "updated": d["updated"],
                       "sections": len(d["sections"])} for d in bot.index.docs],
        "usage": {**bot.usage.read(), "cap": config.MONTHLY_QUESTION_CAP},
        "model": config.LLM["model"] if bot.client else None, "provider": config.PROVIDER if bot.client else None,
        "report": report and {**report["summary"], "failed": [r["q"] for r in report["rows"] if not r["ok"]]},
        "unanswered": unanswered[-50:][::-1],
        "feedback": {"yes": sum(v["helpful"] for v in votes), "no": sum(not v["helpful"] for v in votes),
                     "weak_topics": unhelpful.most_common(5)},
    }


def reindex() -> dict:
    with indexing:  # two uploads at once would write the same index folder
        result = build_index()
        bot.reload()
    return result


@app.post("/api/staff/documents", dependencies=[Depends(staff)])
def upload(file: UploadFile):
    name = re.sub(r"[^\w.\- ]", "", Path(file.filename or "").name).strip(" .")
    if Path(name).suffix.lower() not in SUPPORTED:
        raise HTTPException(422, "Please choose a PDF, Word (.docx), Excel (.xlsx), CSV, HTML, Markdown or text file.")
    content = file.file.read(MAX_UPLOAD + 1)
    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, "That file is over 10 MB.")
    config.DATA_DIR.mkdir(exist_ok=True)
    trial = config.DATA_DIR / f"upload-{secrets.token_hex(4)}{Path(name).suffix.lower()}"
    trial.write_bytes(content)
    try:
        read_document(trial)  # a file we cannot read never replaces a good one
    except Exception as error:
        trial.unlink(missing_ok=True)
        raise HTTPException(422, f"We could not read {name}: {error}") from error
    trial.replace(config.DOCS_DIR / name)
    return {"file": name, **reindex()}


@app.delete("/api/staff/documents/{name}", dependencies=[Depends(staff)])
def remove(name: str):
    path = document_path(name)
    if len(bot.index.docs) <= 1:
        raise HTTPException(409, "This is the only document. Add another one before removing it.")
    path.unlink()
    return reindex()


@app.post("/api/staff/reindex", dependencies=[Depends(staff)])
def rebuild():
    return reindex()


@app.get("/")
def chat_page():
    return FileResponse(WEB / "index.html")


@app.get("/widget-example")
def widget_example():
    return FileResponse(WEB / "widget-example.html")


@app.get("/staff")
def staff_page():
    return FileResponse(WEB / "staff.html")


app.mount("/static", StaticFiles(directory=WEB / "static"), name="static")


if __name__ == "__main__":
    import uvicorn
    bot.index.search("warm up")
    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
