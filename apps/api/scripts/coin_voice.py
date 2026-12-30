"""How Coin talks, saved so two versions can be read one above the other. William judges; nothing here scores.

    cd apps/api && uv run python scripts/coin_voice.py --save before
    cd apps/api && uv run python scripts/coin_voice.py --save after
    cd apps/api && uv run python scripts/coin_voice.py --compare before after

Needs the local API on :8787 (`npm run dev:prod-copy`); every question is a real model call. The answers hold his real
figures, so they are saved beside the repo (MoneyThread-spikes/coin-voice/), never in it.
"""

import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path

import httpx

API = os.environ.get("API_URL", "http://localhost:8787")
SAVED = Path(__file__).resolve().parents[4] / "MoneyThread-spikes" / "coin-voice"
# Each line is one conversation; a later question is asked with the earlier answers.
TALKS = [
    ["Where am I bleeding money the most?", "That was for my sister", "What should I look at next?"],
    ["How much did I spend on Eating out in November?"],
    ["Break down my spending this month"],
    ["Should I buy a car?"],
    ["What's in my Other category this month?"],
    ["Am I doing better than last month?"],
    ["Move my biggest payment to Family and gifts"],
    ["What's the weather tomorrow?"],
]


def ask(client: httpx.Client, question: str, earlier: list[dict]) -> dict:
    """The finished answer with the seconds it took, or an answer that says what went wrong."""
    started = time.monotonic()
    answer = {"text": "(ended early)", "outcome": "failed"}
    body = {"question": question, "today": dt.date.today().isoformat(), "earlier": earlier}
    with client.stream("POST", "/api/coin", json=body) as response:
        if response.status_code != 200:
            return {"text": f"(HTTP {response.status_code})", "outcome": "failed", "seconds": 0}
        for line in response.iter_lines():
            event = json.loads(line.removeprefix("data: ")) if line.startswith("data: ") else {}
            if event.get("type") == "done":
                answer = event["answer"]
            if event.get("type") == "error":
                answer = {"text": "(cut off)", "outcome": "failed"}
    return answer | {"seconds": round(time.monotonic() - started, 1)}


def save(label: str) -> None:
    SAVED.mkdir(parents=True, exist_ok=True)
    said = []
    with httpx.Client(base_url=API, timeout=120) as client:
        for talk in TALKS:
            earlier: list[dict] = []
            for question in talk:
                answer = ask(client, question, earlier)
                said.append({"question": question, "answer": answer})
                earlier.append({"question": question, "answer": answer["text"][:2000], "unmatched": answer.get("unmatched", [])})
                print(f"{answer['seconds']:5.1f}s  {answer['outcome']:<11}  {question}")
    (SAVED / f"{label}.json").write_text(json.dumps(said, indent=2))
    print(f"Saved {len(said)} answers as {SAVED / label}.json")


def compare(labels: list[str]) -> None:
    versions = [json.loads((SAVED / f"{label}.json").read_text()) for label in labels]
    for said in zip(*versions, strict=True):
        print(f"\n{'=' * 100}\n{said[0]['question']}")
        for label, one in zip(labels, said, strict=True):
            answer = one["answer"]
            pages = "; ".join(f"{use['page']} {use['month'] or ''}".strip() for use in answer.get("used", []))
            print(f"\n--- {label} ({answer['outcome']}, {answer['seconds']}s{', ' + pages if pages else ''})\n{answer['text']}")
            if answer.get("unmatched"):
                print(f"[warning: {', '.join(answer['unmatched'])}]")


def main() -> None:
    options = argparse.ArgumentParser(description="Coin's voice, version against version")
    what = options.add_mutually_exclusive_group(required=True)
    what.add_argument("--save", metavar="LABEL", help="ask every question and keep the answers under this label")
    what.add_argument("--compare", metavar="LABEL", nargs="+", help="print saved answers one above the other")
    chosen = options.parse_args()
    if chosen.save:
        save(chosen.save)
    else:
        compare(chosen.compare)


if __name__ == "__main__":
    main()
