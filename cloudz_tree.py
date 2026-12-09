#!/usr/bin/env python3
"""cloudz.fun/tree — достаёт правильные ответы из ответа API раунда.

У этой игры проверка ответа делается на клиенте: вместе с вопросами сервер
присылает `options[].correct`. Достаточно одного GET-запроса.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request

API = "https://cloudz.fun/tree/api/quizzes/{quiz}/round"
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)


def quiz_id(value: str) -> str:
    """Принимает ID, полную ссылку visit или просто строку с id=..."""
    m = re.search(r"[?&]id=([A-Za-z0-9_-]+)", value)
    if m:
        return m.group(1)
    m = re.search(r"/quizzes/([A-Za-z0-9_-]+)", value)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]+", value):
        return value
    raise ValueError(f"не смог достать quiz id из {value!r}")


def fetch(quiz: str, locale: str = "ru") -> dict:
    url = API.format(quiz=quiz) + "?" + urllib.parse.urlencode({"locale": locale})
    headers = {
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": f"https://cloudz.fun/tree/ru/visit?id={quiz}",
        "Origin": "https://cloudz.fun",
        "User-Agent": UA,
        "Accept-Language": "ru,en;q=0.9",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
    }
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    if not data.get("success"):
        raise RuntimeError(str(data))
    return data


def answers(data: dict) -> list[dict]:
    out = []
    for q in data.get("questions", []):
        correct = next((o for o in q["options"] if o.get("correct")), None)
        out.append(
            {
                "qid": q.get("id"),
                "question": q.get("question", "").replace("userName", data["quiz"]["name"]),
                "answer": correct["text"] if correct else None,
                "index": correct["index"] if correct else None,
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("target", help="quiz id или ссылка на игру")
    ap.add_argument("--locale", default="ru")
    ap.add_argument("--json", action="store_true", help="вывести сырой JSON ответа")
    args = ap.parse_args()

    try:
        data = fetch(quiz_id(args.target), args.locale)
    except Exception as e:  # noqa: BLE001
        print(f"ошибка: {e}", file=sys.stderr)
        raise SystemExit(1)

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    name = data.get("quiz", {}).get("name", "?")
    print(f"Ёлка: {name} ({len(data.get('questions', []))} вопросов)\n")
    for i, a in enumerate(answers(data), 1):
        print(f"{i:2}. {a['question']}")
        print(f"    ✔ {a['answer']}\n")

    tree = data.get("tree") or {}
    if tree.get("others"):
        print("-- таблица --")
        for row in tree["others"]:
            print(f"  {row['name']}: {row['score']}")


if __name__ == "__main__":
    main()
