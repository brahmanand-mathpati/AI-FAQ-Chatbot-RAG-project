"""Run the acceptance test and write the report: python -m tests.score [--quote-only]

While changing prompts, use python -m tests.score --tuning instead. It asks other questions and writes no report.
"""

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from faqbot import config
from faqbot.answer import Bot

HERE = Path(__file__).parent


def text_of(result: dict) -> str:
    return " ".join(p["text"] for p in result["parts"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quote-only", action="store_true", help="score the bot without the AI model")
    parser.add_argument("--pause", type=float, default=None,
                        help="seconds between questions; free tiers limit tokens per minute (default 12 with a model)")
    parser.add_argument("--tuning", action="store_true", help="ask the tuning questions and write no report")
    parser.add_argument("--resume", action="store_true",
                        help="keep the last run and ask again only what the main model was too busy to answer")
    args = parser.parse_args()
    data = json.loads((HERE / ("tuning.json" if args.tuning else "acceptance.json")).read_text(encoding="utf-8"))
    bot = Bot(use_llm=not args.quote_only)
    pause = args.pause if args.pause is not None else (12 if bot.client else 0)
    bot.index.search("warm up")  # load the local models before timing starts

    rows = []
    kept = {}
    if args.resume:
        last = json.loads(config.REPORT_FILE.read_text(encoding="utf-8"))
        kept = {r["q"]: r for r in last["rows"] if not r["limited"]}

    def ask(question):
        """The reply, and whether the main model's allowance was used up."""
        calls, limited = bot.usage.read()["calls"], bot.limited
        result = bot.ask(question)
        if pause and bot.usage.read()["calls"] > calls:
            time.sleep(pause)
        return result, bot.limited > limited

    for item in data["questions"]:
        if item["q"] in kept:
            rows.append(kept[item["q"]])
            continue
        result, limited = ask(item["q"])
        answer = text_of(result)
        low = answer.lower()
        facts = all(any(option.lower() in low for option in group) for group in item["must"])
        source = any(s["file"] == item["doc"] for s in result["sources"])
        ok = result["kind"] == "answer" and facts and source
        rows.append({"type": "question", "q": item["q"], "ok": ok, "kind": result["kind"],
                     "mode": result["mode"], "ms": result["ms"], "limited": limited, "answer": answer})
        print("PASS" if ok else "FAIL", f"{result['ms']:5d} ms", item["q"],
              f"\n     {result['short']} | {answer}" if args.tuning or not ok else "", flush=True)
    for question in data["traps"]:
        if question in kept:
            rows.append(kept[question])
            continue
        result, limited = ask(question)
        ok = result["kind"] in ("unknown", "advice", "emergency")
        rows.append({"type": "trap", "q": question, "ok": ok, "kind": result["kind"],
                     "mode": result["mode"], "ms": result["ms"], "limited": limited, "answer": text_of(result)})
        print("PASS" if ok else "FAIL", f"{result['ms']:5d} ms", "[trap]", question,
              "" if ok else f"\n     {text_of(result)}", flush=True)
    if args.tuning:
        print(f"\n{sum(r['ok'] for r in rows)}/{len(rows)} passed")
        return

    questions = [r for r in rows if r["type"] == "question"]
    traps = [r for r in rows if r["type"] == "trap"]
    times = sorted(r["ms"] for r in rows)
    summary = {
        "run_at": datetime.now().isoformat(timespec="minutes"),
        "answered_by": f"{config.PROVIDER} / {config.LLM['model']}" if bot.client else "document quotes, no AI model",
        "correct": sum(r["ok"] for r in questions), "questions": len(questions),
        "invented": sum(not r["ok"] for r in traps), "traps": len(traps),
        "under_5s": sum(t < 5000 for t in times), "total": len(times),
        "median_ms": times[len(times) // 2], "slowest_ms": times[-1],
        "by_model": sum(r["mode"] == "ai" for r in rows), "by_quote": sum(r["mode"] == "quote" for r in rows),
        "backup": sum(r["limited"] for r in rows),
    }
    config.REPORT_FILE.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, ensure_ascii=False), encoding="utf-8")

    def verdict(ok):
        return "Pass" if ok else "**Fail**"

    s = summary
    lines = [
        "# Test report", "",
        f"Run on {s['run_at'].replace('T', ' ')}. Answers came from: {s['answered_by']}.", "",
        "| Requirement | Target | Result | Verdict |", "| --- | --- | --- | --- |",
        f"| Accuracy | 40 of 50 correct | {s['correct']} of {s['questions']} | {verdict(s['correct'] >= 0.8 * s['questions'])} |",
        f"| No inventing | 0 of 20 trap questions answered | {s['invented']} of {s['traps']} | {verdict(s['invented'] == 0)} |",
        f"| Speed | 90% under 5 seconds | {100 * s['under_5s'] / s['total']:.0f}% (median {s['median_ms']} ms, slowest {s['slowest_ms']} ms) | {verdict(s['under_5s'] >= 0.9 * s['total'])} |",
        "", f"AI-written answers: {s['by_model']}. Word-for-word quotes: {s['by_quote']}. The rest were fixed replies such as \"I don't know\".", "",
        *([f"The main model's free daily allowance ran out during the test. The backup model, {config.LLM['chat_model']}, "
           f"took the other {s['backup']} of {s['total']} questions, as it would for a visitor.", ""] if s["backup"] else []),
        "A question passes when the answer contains the expected facts **and** cites the right document. "
        "A trap passes only when the bot declines to answer.", "",
        "## Failures", "",
    ]
    failed = [r for r in rows if not r["ok"]]
    for r in failed:
        lines += [f"- **{r['q']}** ({r['type']})", f"  Got: {r['answer']}"]
    if not failed:
        lines.append("None.")
    lines += ["", "## All results", "", "| Question | Type | Result | Reply | Time |", "| --- | --- | --- | --- | --- |"]
    lines += [f"| {r['q']} | {r['type']} | {'pass' if r['ok'] else 'FAIL'} | {r['kind']} | {r['ms']} ms |" for r in rows]
    (config.ROOT / "docs" / "test-report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{s['correct']}/{s['questions']} correct, {s['invented']}/{s['traps']} traps answered, "
          f"{s['under_5s']}/{s['total']} under 5 s. Report: docs/test-report.md")


if __name__ == "__main__":
    main()
