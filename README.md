# FAQ chatbot that answers from a business's own documents

Customers ask a question in plain words. The bot finds the answer in the business's documents, says it in one line, and shows the exact passage it came from. If the documents don't cover it, the bot says "I don't know" and gives the phone number. It also makes everyday conversation: greetings, "how are you?", a bad day, a joke.

Neem Street Clinic, the business in this demo, is made up. So are its documents.

**New here?** [docs/project-guide.pdf](docs/project-guide.pdf) explains the problem, how to install the bot, put it online and use it, and how it works, step by step.

![The first screen](docs/images/home.jpg)
![An answer next to the passage it came from](docs/images/answer.jpg)

## Run it

You need Python 3.12. No graphics card is needed.

```
py -3.12 -m venv .venv          (Mac or Linux: python3.12 -m venv .venv)
.venv\Scripts\activate          (Mac or Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          (Mac or Linux: cp .env.example .env)
```

Open `.env` and paste a free API key from https://console.groq.com/keys after `GROQ_API_KEY=`. Choose a password for the staff page after `ADMIN_TOKEN=`. Then:

```
python -m faqbot.server
```

- Chat: http://localhost:8000
- Staff page: http://localhost:8000/staff
- Example of the website widget: http://localhost:8000/widget-example

The first start downloads two small search models (about 150 MB). Without an API key the bot still works: it quotes the best matching passage word for word.

## Change the documents

Use the staff page, or put files in `documents/` and run one command:

```
python -m faqbot.search
```

The bot reads PDF, Word, web pages, Markdown and text. It also reads an Excel or CSV sheet with a Question column and an Answer column. To copy in a page from the business's website:

```
python -m faqbot.add_page https://www.example.com/faq
```

The [guide for staff](docs/updating-documents.md) explains this without technical terms.

## Put it on a website

Add the website's address to `ALLOWED_SITES` in `.env`, then paste this before the closing body tag:

```html
<script src="https://your-bot-address/static/widget.js" data-label="Ask us" defer></script>
```

Other websites cannot show the chat, because their address is not on the list.

## How an answer is made

1. **Fixed rules.** Emergencies and requests for medical, legal or financial advice get a fixed reply. So do common greetings and small talk. No AI is involved.
2. **Search.** Word search and meaning search each rank the passages. The two lists are merged, then a second model reorders the best ones.
3. **Writing.** The AI model sees only those passages and must name the passage behind every sentence.
4. **Checking.** If a sentence has no source, or a number is not in the passage it cites, the answer is thrown away. The visitor sees the passage itself.

If the documents have no answer, a smaller AI model decides whether the visitor was only making conversation, and if so replies in a sentence or two. That reply has no source, so it is dropped if it contains a number or mentions the business, its staff or its prices.

Step 4 catches wrong numbers and missing sources. It does not catch every wrong wording, which is why the passage is always shown beside the answer.

## Test results

Final test, 14 December 2026, with `openai/gpt-oss-120b` on Groq's free tier:

| Requirement | Target | Result |
| --- | --- | --- |
| Correct answers | 40 of 50 | 50 of 50 |
| Trap questions answered | 0 of 20 | 0 of 20 |
| Replies under 5 seconds | 90% | 69 of 70 |

The bot was improved after its first run on these questions (38 of 50, 2 traps), so expect new questions to score lower. The smaller backup model got 18 of 19 right and answered 1 of 12 traps.

The full list is in [docs/test-report.md](docs/test-report.md). Search settings were tuned on a separate set of questions, never on this test.

```
python -m pytest            unit tests, no API key needed
python -m tests.score       the 70-question test, about 15 minutes on the free tier
```

## Cost and limits

Groq's free tier costs nothing. On its paid tier, 1,000 questions cost about USD 1 (about 1,150 tokens each).

- The free tier allows about 160 answers a day from the main model. After that the smaller model takes over, and when that is used up too, the bot quotes documents.

- `MONTHLY_QUESTION_CAP` stops all API calls after that many questions in a month. The bot then quotes documents.
- Repeated questions are answered from memory and cost nothing.
- Each visitor can send 20 messages a minute.

## Privacy

- Questions are saved only when the visitor ticks the box. Yes and No votes are kept without the question.
- Questions and the matching passages are sent to the AI provider. Read its terms before using real customer data. Google's free Gemini tier may use what you send to improve its products, so keep that one for demos.
- Keys live in `.env`, which git ignores.

## Put it online

There are two ways. Both use the same bot, documents and checks.

| | Streamlit page | Full website |
| --- | --- | --- |
| File | `streamlit_app.py` | `faqbot/server.py`, started by the `Dockerfile` |
| Free host | Streamlit Community Cloud | Render |
| Chat with sources, small talk, emergency replies | Yes | Yes |
| Document shown beside the answer | Opens under the answer | Yes |
| Staff page, votes, chat for other websites | No | Yes |
| Change the documents | Push to GitHub | Staff page, or push to GitHub |

### Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub and press **Create app**, then **Yup, I have an app**.
2. Choose this repository, branch `main`, and main file path **`streamlit_app.py`**.
3. Open **Advanced settings**. Choose Python 3.12, and in **Secrets** paste your key with the quotes: `GROQ_API_KEY = "your key"`. Press **Save**.
4. Press **Deploy**. The first time takes a few minutes.

The main file must be `streamlit_app.py`. With `faqbot/server.py` the page shows "Error running app", because that file is a web server and not a Streamlit page. To change the main file of an app that failed, delete the app there and create it again.

On Linux with Streamlit's smallest allowance (690 MB) the page used about 420 MB. The app sleeps after 12 hours without visitors. To run it on your own computer: `streamlit run streamlit_app.py`

### Render, or any host that accepts a Dockerfile

Railway, Fly.io or your own server work too. The bot needs about 400 MB of memory. On [Render](https://dashboard.render.com):

1. Press **New**, then **Web Service**, and connect this repository. Render finds the `Dockerfile` by itself.
2. Choose the **Free** plan.
3. Under **Environment Variables**, add `GROQ_API_KEY`, and `ADMIN_TOKEN` if you want the staff page.
4. Deploy, then open the address Render gives you.

The free plan is small (512 MB and a tenth of a processor). In a test with the same limits, answers took 6 to 7 seconds; with half a processor they took about 1.5. A free service also sleeps after 15 minutes without visitors and takes about a minute to wake up. It also forgets every file added since the last deploy ([their docs](https://render.com/docs/free), checked December 2026). So on a free plan, change documents by putting them in `documents/` and pushing to GitHub, not on the staff page. Votes and saved questions are lost too. A paid plan with a disk keeps them.

To try the container on your own computer:

```
docker build -t faqbot .
docker run --env-file .env -p 8000:8000 faqbot
```

| Setting | In the Dockerfile | Why |
| --- | --- | --- |
| `SEARCH_THREADS` | `1` | Small hosts allow a fraction of a processor, where one thread is about ten times faster than many |
| `FORWARDED_ALLOW_IPS` | `*` | Lets the bot see each visitor's address behind the host's proxy. Without it all visitors share one message limit. If nothing sits in front of the container, set it to `127.0.0.1` |

Hugging Face now asks for a paid plan to create this kind of app ([their docs](https://huggingface.co/docs/hub/spaces-overview), checked December 2026).

## Use it for another business

1. Edit `business.json`: name, phone, hours, holidays, starter questions, and the emergency and crisis helpline numbers for your country.
2. Replace the files in `documents/` and run `python -m faqbot.search`.
3. Change the headline in `web/index.html`, and the colours at the top of `web/static/style.css`. For the Streamlit page they are in `streamlit_app.py` and `.streamlit/config.toml`.
4. Read `faqbot/rules.py`. Its emergency and advice rules were written for a clinic. The small-talk replies are in `TALK` in `faqbot/answer.py`.
5. Write new test questions in `tests/acceptance.json` and run `python -m tests.score`.

## Not included

WhatsApp and Telegram, voice, payments, and custom model training.

## Files

| Path | What it is |
| --- | --- |
| `business.json` | Everything specific to the business |
| `documents/` | What the bot knows |
| `prompts/` | Instructions for the AI model |
| `faqbot/` | Reading, search, answering, web server |
| `web/` | Chat page, staff page, widget |
| `streamlit_app.py` | The same bot as a Streamlit page |
| `tests/` | Unit tests and the 70-question test |
| [`docs/what-it-refuses.md`](docs/what-it-refuses.md) | What the bot will not answer |
| [`DESIGN.md`](DESIGN.md) | Why the screens look the way they do |

Fonts: Anek Latin and Martel, both under the SIL Open Font License (`web/static/fonts/`).
