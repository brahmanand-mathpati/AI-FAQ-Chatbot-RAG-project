"""Show reranker scores for the calibration questions: python -m tests.calibrate"""
import json
from pathlib import Path
from faqbot.search import Index

data = json.loads(Path(__file__).with_name("calibration.json").read_text(encoding="utf-8"))
index = Index()
for group in ("answerable", "unanswerable"):
    print(f"\n{group}")
    for question in data[group]:
        top = index.search(question)[0]
        print(f"{top['score']:7.2f}  {question}  ->  {top['heading']}")
