"""Turn a question into a checked answer: rules, then search, then the model, then verification."""

import json
import logging
import random
import re
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone

from . import config, rules
from .search import Index, build_index

log = logging.getLogger("faqbot")
B = config.BUSINESS
NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")
# Numbers written as words are checked too. "One" is left out: it is mostly not a number ("one of our doctors").
SPELLED = {w: str(n) for n, w in enumerate(
    "two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split(), 2)}
SPELLED |= {w: str(n) for n, w in zip(range(30, 100, 10), "thirty forty fifty sixty seventy eighty ninety".split())}
WORD = re.compile(r"[a-z]+")

SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "not_found", "advice", "emergency"]},
        "short": {"type": "string"},
        "parts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "sources": {"type": "array", "items": {"type": "integer"}},
                },
                "required": ["text", "sources"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["status", "short", "parts"],
    "additionalProperties": False,
}

CHAT_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["chat", "other", "emergency", "crisis"]},
        "reply": {"type": "string"},
    },
    "required": ["status", "reply"],
    "additionalProperties": False,
}

FIXED = {
    "unknown": ("I don't know", f"This isn't in {B['name']}'s documents, so I won't guess. Please contact us and the front desk will help you."),
    "advice": ("Please ask a person", B["advice_reply"]),
    "emergency": (f"Call {B['emergency']} now", "This sounds urgent, and I'm only an information bot. Call for an ambulance, or go to the nearest hospital emergency department."),
    "crisis": (f"Please call {B['helpline']['phone']} now", f"I'm really sorry you feel this way. I'm only a bot, but a trained person can listen. {B['helpline']['name']} is free, private and open day and night. If you are in danger, call {B['emergency']}."),
}

# Everyday conversation: what to say, and what to offer underneath ("starters", "contact" or nothing).
# The keys match rules.SMALL_TALK.
TALK = {
    "greeting": (f"Hello! I'm the AI assistant for {B['name']}. What would you like to know?", "starters"),
    "howareyou": ("I'm doing well, thank you for asking. I hope your day is going well too. What can I help you with?", ""),
    "identity": (f"I'm an AI assistant, not a person. I read {B['name']}'s documents, answer questions from them and show you where each answer comes from.", "starters"),
    "help": ("Of course. Ask in your own words, the way you would at the front desk. These are good places to start.", "starters"),
    "joke": ("", ""),  # one of JOKES
    "human": ("Of course. The front desk will be happy to help you.", "contact"),
    "thanks": ("You're welcome! I'm here if anything else comes to mind.", ""),
    "bye": ("Goodbye, and take care! Come back any time you have a question.", ""),
    "yes": ("Great. Go ahead and type your question.", ""),
    "ok": ("Okay! Tell me if you would like to know anything else.", ""),
    "praise": ("Thank you, that's kind of you! I'm glad I could help.", ""),
    "sorry": ("No problem at all. What would you like to know?", ""),
    "upset": ("I'm sorry I let you down. Try asking in other words and I'll look again, or speak to the front desk.", "contact"),
}
JOKES = [
    "Why did the scarecrow win an award? Because he was outstanding in his field.",
    "Why don't scientists trust atoms? Because they make up everything.",
    "What do you call a fish with no eyes? A fsh.",
    "Why did the coffee file a police report? It got mugged.",
    "What did one wall say to the other? I'll meet you at the corner.",
]
# Used when the model is chatty but its reply does not pass verify_chat.
STEER = "I'm enjoying the chat, but I'm best at questions about fees, opening hours, booking and policies."


# Models like to write typographic hyphens and narrow spaces, which break searching and copying.
PLAIN = str.maketrans({"\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
                       "\u00a0": " ", "\u2009": " ", "\u202f": " ", "\u2019": "'"})


# A conversational reply has no source to check it against, so it may not say anything that would need one.
BUSINESS_CLAIM = re.compile(
    rf"\b(we|we're|we'll|we've|our|ours|{re.escape(B['name'])}|{re.escape(B['kind'])}|staff|doctors?|dentists?|free|discounts?)\b", re.I)


def verify_chat(text: str) -> str:
    """Allow a short friendly reply with no figures and nothing said about the business."""
    text = text.translate(PLAIN).strip()
    return "" if len(text) > 320 or numbers(text) or BUSINESS_CLAIM.search(text) else text


def numbers(text: str) -> set[str]:
    return ({n.replace(",", "").rstrip(".") for n in NUMBER.findall(text)}
            | {SPELLED[w] for w in WORD.findall(text.lower()) if w in SPELLED})


# The model reads "cancel free up to 4 hours before" as "within the last 4 hours", which is the opposite.
# Prompting did not fix it, so it is shown the same rule in words it reads correctly.
DEADLINE = re.compile(r"(\b(?:cancel|move|chang|reschedul|return|refund)[^.]*?)\bup to (\d+ \w+ before)\b", re.I)


def clarify(text: str) -> str:
    return DEADLINE.sub(r"\1at least \2", text)


def verify(parts: list[dict], passages: list[dict], question: str) -> list[dict] | None:
    """Reject the whole answer if any sentence lacks a source or has a number its sources do not."""
    checked = []
    for part in parts:
        text = part["text"].translate(PLAIN).strip()
        cited = sorted({s for s in part["sources"] if 1 <= s <= len(passages)})
        if not text:
            continue
        if not cited:
            return None
        support = " ".join(passages[s - 1]["heading"] + " " + passages[s - 1]["text"] for s in cited)
        if numbers(text) - numbers(support) - numbers(question):
            return None
        checked.append({"text": text, "sources": cited})
    return checked or None


def related(passages: list[dict]) -> list[dict]:
    """Nearby topics to offer next, leaving out ones that only surfaced for lack of anything better."""
    topics = []
    for p in passages:
        topic = {k: p[k] for k in ("file", "section", "heading")}
        if p["score"] > config.RELATED_MIN and topic not in topics:
            topics.append(topic)
    return topics[:3]


def verify_short(text: str, parts: list[dict], question: str) -> str:
    """Keep the headline only if it is short and every number in it is in the checked answer."""
    text = text.translate(PLAIN).strip().rstrip(".")
    allowed = numbers(" ".join(p["text"] for p in parts)) | numbers(question)
    return text if len(text) <= 48 and not numbers(text) - allowed else ""


class Usage:
    """Counts API calls per month so a busy month cannot run past the cap."""

    path = config.DATA_DIR / "usage.json"

    def __init__(self):
        self.lock = threading.Lock()

    def read(self) -> dict:
        month = datetime.now(timezone.utc).strftime("%Y-%m")
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        return saved if saved.get("month") == month else {"month": month, "calls": 0, "tokens": 0}

    def add(self, calls: int = 0, tokens: int = 0):
        with self.lock:
            now = self.read()
            now["calls"] += calls
            now["tokens"] += tokens
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(now), encoding="utf-8")


class Bot:
    def __init__(self, use_llm: bool = True):
        if not (config.INDEX_DIR / "index.json").exists():
            build_index()
        self.usage = Usage()
        self.cache: OrderedDict = OrderedDict()
        self.client = None
        self.limited = 0  # questions the main model could not take because its allowance was used up
        if use_llm and config.LLM:
            from openai import OpenAI
            self.client = OpenAI(
                base_url=config.LLM["base_url"], api_key=config.LLM["api_key"],
                timeout=config.LLM_TIMEOUT, max_retries=0,
            )
        self.reload()

    def reload(self):
        self.stamp = (config.INDEX_DIR / "index.json").stat().st_mtime_ns
        self.index = Index()
        self.cache.clear()

    def _refresh_if_rebuilt(self):
        """Pick up an index rebuilt from the command line without a restart."""
        try:
            if (config.INDEX_DIR / "index.json").stat().st_mtime_ns != self.stamp:
                self.reload()
        except OSError:
            pass  # mid-swap; the old index is still in memory

    def ask(self, question: str, history: list[dict] | None = None) -> dict:
        started = time.perf_counter()
        self._refresh_if_rebuilt()
        question = " ".join(question.split())
        history = history or []
        result = self._answer(question, history[-3:])
        if result["kind"] == "unknown" and not rules.OVERRIDE.search(question):
            # Look further back here, so the bot still knows a name it was told a few messages ago.
            result = self._chat(question, history[-8:]) or result
        return {**result, "ms": round((time.perf_counter() - started) * 1000)}

    def _answer(self, question: str, history: list[dict]) -> dict:
        kind = rules.precheck(question)
        if kind == "joke":
            told = " ".join(t["answer"] for t in history)
            return self._talk(random.choice([j for j in JOKES if j not in told] or JOKES))
        if kind in TALK:
            return self._talk(*TALK[kind])
        if kind:
            return self._fixed(kind)

        key = question.lower().rstrip("?.! ")
        if not history and key in self.cache:
            self.cache.move_to_end(key)
            return {**self.cache[key], "cached": True}

        query = question
        topic = next((t["question"] for t in reversed(history) if not rules.precheck(t["question"])), "")
        if topic and (len(question.split()) <= 4 or rules.FOLLOW_UP.search(question)):
            query = f"{topic} {question}"
        passages = self.index.search(query)
        if not passages or passages[0]["score"] < config.RELEVANT_MIN:
            return self._unknown(passages)

        result = None
        if self._model_allowed():
            result = self._ask_model(question, history, passages)
        if result is None:
            # Not cached: the next person should get the model again once it recovers.
            return self._quote(passages)
        if not history:
            self.cache[key] = result
            if len(self.cache) > 300:
                self.cache.popitem(last=False)
        return result

    def _model_allowed(self) -> bool:
        return bool(self.client) and self.usage.read()["calls"] < config.MONTHLY_QUESTION_CAP

    def _complete(self, setting: str, prompt: str, history: list[dict], message: str, schema: dict) -> dict:
        """One question to the provider: the prompt file, the conversation so far, the new message."""
        original = message
        if history:
            # As text, not as separate messages: after plain replies of its own the model stops writing JSON.
            talk = "\n".join(f"Visitor: {t['question']}\nYou: {t['answer']}" for t in history)
            message = f"Conversation so far:\n{talk}\n\nNow reply to this.\n\n{message}"
        request = {
            "model": config.LLM[setting], "reasoning_effort": "low", "max_completion_tokens": 1200,
            "messages": [
                {"role": "system", "content": (config.PROMPTS / prompt).read_text(encoding="utf-8").format(**B)},
                {"role": "user", "content": message}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "reply", "strict": True, "schema": schema}},
        }
        self.usage.add(calls=1)
        try:
            reply = self.client.chat.completions.create(**request)
        except Exception as error:
            kind = type(error).__name__
            default = config.PROVIDERS[config.PROVIDER][setting] if config.PROVIDER else None
            if kind == "NotFoundError" and default and config.LLM[setting] != default:
                log.warning("%s has no model called %s. Using %s. Clear LLM_%s in .env to stop this message.",
                            config.PROVIDER, config.LLM[setting], default, setting.upper())
                config.LLM[setting] = default
                return self._complete(setting, prompt, history, original, schema)
            if kind == "RateLimitError" and setting == "model":
                # The smaller model has its own allowance. Its answers go through the same checks.
                self.limited += 1
                if config.LLM["chat_model"] != config.LLM["model"]:
                    return self._complete("chat_model", prompt, history, original, schema)
            if kind != "BadRequestError":
                raise
            self.usage.add(calls=1)  # now and then the reply is not valid JSON; a second try usually is
            reply = self.client.chat.completions.create(**request)
        if reply.usage:
            self.usage.add(tokens=reply.usage.total_tokens)
        return json.loads(reply.choices[0].message.content or "")

    @staticmethod
    def _reason(error: Exception, setting: str) -> str:
        """The type only. The message can contain the customer's question."""
        if type(error).__name__ == "NotFoundError":
            return f"{config.PROVIDER} has no model called {config.LLM[setting]}, check LLM_{setting.upper()} in .env"
        return type(error).__name__

    def _chat(self, question: str, history: list[dict]) -> dict | None:
        """The documents had no answer. If the visitor is only making conversation, talk back."""
        if not self._model_allowed():
            return None
        try:
            data = self._complete("chat_model", "chat.md", history,
                                  f"Visitor: {question}", CHAT_SCHEMA)
            if data["status"] in ("emergency", "crisis"):
                return self._fixed(data["status"])
            if data["status"] != "chat":
                return None
            return self._talk(verify_chat(data["reply"]) or STEER, mode="ai")
        except Exception as error:
            log.warning("Small talk call failed (%s).", self._reason(error, "chat_model"))
            return None

    def _ask_model(self, question: str, history: list[dict], passages: list[dict]) -> dict | None:
        listing = "\n\n".join(
            f"[{i}] {p['title']} / {p['heading']}\n{clarify(p['text'])}" for i, p in enumerate(passages, 1))
        message = (config.PROMPTS / "question.md").read_text(encoding="utf-8").format(
            passages=listing, question=question)
        try:
            data = self._complete("model", "answer.md", history, message, SCHEMA)
            status = data["status"]
            if status in ("advice", "emergency"):
                return self._fixed(status)
            if status == "not_found":
                return self._unknown(passages)
            parts = verify(data["parts"], passages, question)
            short = verify_short(data["short"], parts or [], question)
        except Exception as error:
            log.warning("Model call failed (%s). Quoting the documents instead.", self._reason(error, "model"))
            return None
        if parts is None:
            log.warning("Model answer failed the source check and was not shown.")
            return None
        return {**self._with_sources(parts, passages, "ai"), "short": short}

    def _quote(self, passages: list[dict]) -> dict:
        """No model available: show the best passage word for word, or say we don't know."""
        best = passages[0]
        if best["score"] < config.QUOTE_MIN:
            return self._unknown(passages)
        return self._with_sources([{"text": best["text"], "sources": [1]}], passages, "quote")

    @staticmethod
    def _with_sources(parts: list[dict], passages: list[dict], mode: str) -> dict:
        """Renumber citations 1..n in the order they appear and attach only the cited passages."""
        order: list[int] = []
        for part in parts:
            order += [s for s in part["sources"] if s not in order]
        return {
            "kind": "answer", "mode": mode, "short": "",
            "parts": [{"text": p["text"], "sources": [order.index(s) + 1 for s in p["sources"]]} for p in parts],
            "sources": [{k: passages[s - 1][k] for k in
                         ("file", "title", "heading", "section", "updated", "page")} for s in order],
            "related": related([p for i, p in enumerate(passages, 1) if i not in order]),
        }

    def _unknown(self, passages: list[dict]) -> dict:
        return {**self._fixed("unknown"), "related": related(passages)}

    @staticmethod
    def _talk(text: str, offer: str = "", mode: str = "rule") -> dict:
        return {"kind": "chat", "mode": mode, "short": "", "offer": offer,
                "parts": [{"text": text, "sources": []}], "sources": [], "related": []}

    @staticmethod
    def _fixed(kind: str) -> dict:
        short, text = FIXED[kind]
        return {"kind": kind, "mode": "rule", "short": short,
                "parts": [{"text": text, "sources": []}], "sources": [], "related": []}
