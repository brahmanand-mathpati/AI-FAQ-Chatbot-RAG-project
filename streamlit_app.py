"""The same bot as a Streamlit page, for Streamlit Community Cloud: streamlit run streamlit_app.py

The full website, with the staff page and the chat for other sites, is faqbot/server.py.
"""

import importlib
import os
import re
import time
import uuid

import streamlit as st

# Keys typed into Streamlit's Secrets box become environment variables, which faqbot.config reads on import.
st.secrets.load_if_toml_exists()
os.environ.setdefault("SEARCH_THREADS", "1")  # a shared host allows a fraction of a processor

from faqbot import answer, config  # noqa: E402

B = config.BUSINESS
LEAF = str(config.ROOT / "web" / "static" / "leaf.svg")
QUESTIONS_PER_MINUTE = 20

st.set_page_config(page_title=f"Ask {B['name']}", page_icon=LEAF)


@st.cache_resource(max_entries=1, show_spinner="Getting ready. The first start takes a minute or two.")
def load_bot(keys: tuple) -> answer.Bot:
    """One bot for all visitors, made again when a key is added or changed."""
    importlib.reload(config)
    bot = answer.Bot()
    bot.index.search("warm up")  # downloads the second search model now, not during the first question
    return bot


def plain(text: str) -> str:
    """Show text as it is, even when it contains characters that Markdown would act on."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|~$<>:&])", r"\\\1", text)


def note(text: str) -> str:
    """Small print in the full text colour. Streamlit's captions are too pale to read easily."""
    return f":small[{plain(text)}]"


NOTICE = note(f"You are asking an AI bot, not a person. Please don't share health details. {B.get('demo_notice', '')}")


def ask(question: str = ""):
    """Runs before the page is drawn again, so the page knows whether a chat has started."""
    st.session_state.next_question = question or st.session_state.question


def new_chat():
    st.session_state.turns = []


def question_box():
    st.chat_input("Type your question", max_chars=400, submit_mode="disable", on_submit=ask, key="question")


def question_buttons(questions: list[str], key: str):
    with st.container(horizontal=True):
        for n, text in enumerate(questions):
            st.button(text, key=f"{key}_{n}", on_click=ask, args=(text,))


def passage(item: dict, number: int | None, key: str):
    """A closed box named after a document section. Open, it shows that section word for word."""
    doc = next((d for d in bot.index.docs if d["file"] == item["file"]), None)
    if not doc:
        return
    label = f"{doc['title']}: {item['heading']}"
    with st.expander(plain(f"{number}. {label}" if number else label), icon=":material/description:", key=key):
        for text in doc["sections"][item["section"]]["paragraphs"]:
            st.markdown(plain(text))
        page = f", page {item['page']}" if item.get("page") else ""
        st.markdown(note(f"From {doc['file']}{page}, updated {doc['updated']}"))


def contact(kind: str):
    urgent = {"emergency": B["emergency"], "crisis": B["helpline"]["phone"]}.get(kind)
    number = urgent or B["phone"]
    st.link_button(f"Call {number}", f"tel:{number.replace(' ', '')}", icon=":material/call:", type="primary")
    if not urgent:
        st.markdown(note(f"{B['phone_hours']}, or write to {B['email']}"))


def show_question(text: str):
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(plain(text))


def show_answer(result: dict, key: str, latest: bool):
    if result["short"]:
        short = plain(result["short"])
        # Yellow means evidence: only an answer taken from a document gets it.
        st.subheader(f":yellow-background[{short}]" if result["kind"] == "answer" else short, anchor=False)
    if result["mode"] == "quote":
        st.markdown(note("Closest match in our documents, word for word:"))
    st.markdown(" ".join(
        plain(part["text"]) + "".join(f" :small[\\[{n}\\]]" for n in part["sources"]) for part in result["parts"]))
    for n, source in enumerate(result["sources"], 1):
        passage(source, n, f"source_{key}_{n}")
    if result["kind"] in ("unknown", "advice", "emergency", "crisis") or result.get("offer") == "contact":
        contact(result["kind"])
    if result["kind"] == "unknown" and result["related"]:
        st.markdown(note("Closest topics we do have:"))
        for n, topic in enumerate(result["related"], 1):
            passage(topic, None, f"related_{key}_{n}")
    if latest and result.get("offer") == "starters":
        question_buttons(B["starters"][:3], f"offer_{key}")


def within_limit() -> bool:
    now = time.time()
    recent = [t for t in st.session_state.get("asked", []) if now - t < 60]
    st.session_state.asked = recent
    if len(recent) >= QUESTIONS_PER_MINUTE:
        return False
    recent.append(now)
    return True


bot = load_bot((os.getenv("GROQ_API_KEY"), os.getenv("GEMINI_API_KEY"), os.getenv("LLM_PROVIDER")))
turns = st.session_state.setdefault("turns", [])
question = st.session_state.pop("next_question", "").strip()
home = not turns and not question

with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center", key="top"):
    with st.container(horizontal=True, vertical_alignment="center", width="content"):
        st.image(LEAF, width=30, alt="")
        st.markdown(f"**{plain(B['name'])}**", width="content")
    if home:
        st.link_button(f"Call {B['phone']}", f"tel:{B['phone'].replace(' ', '')}", icon=":material/call:")
    else:
        st.button("New chat", icon=":material/edit_square:", on_click=new_chat, key="new_chat")

if not bot.client:
    st.warning("No AI key is set, so answers are passages quoted from the documents. "
               "The owner can add GROQ_API_KEY under Manage app, Settings, Secrets.", icon=":material/key:")

if home:
    with st.container(key="home"):  # inside a container the question box stays here instead of at the bottom
        st.title("Ask before you visit", anchor=False)
        st.markdown("Fees, timings, tests and policies, answered from the clinic's own documents.")
        question_box()
        st.markdown(NOTICE)
        st.markdown("**People often ask**")
        question_buttons(B["starters"], "starter")
    st.stop()

question_box()
st.bottom.markdown(NOTICE)

for turn in turns:
    show_question(turn["question"])
    with st.chat_message("assistant", avatar=LEAF):
        show_answer(turn["result"], turn["id"], latest=turn is turns[-1] and not question)

if question:
    show_question(question)
    with st.chat_message("assistant", avatar=LEAF):
        if within_limit():
            with st.spinner(f"Reading the {B['kind']}'s {len(bot.index.docs)} documents"):
                history = [{"question": t["question"], "answer": " ".join(p["text"] for p in t["result"]["parts"])}
                           for t in turns[-8:]]
                result = bot.ask(question, history)
            turns.append({"id": uuid.uuid4().hex, "question": question, "result": result})
            show_answer(result, turns[-1]["id"], latest=True)
        else:
            st.warning("That's a lot of questions at once. Please wait a minute and try again.")
