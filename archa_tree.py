#!/usr/bin/env python3
"""archa.site — достаёт ответы владельца через легальный `/reveal`.

В Archa проверка серверная: `/start` не содержит флагов `correct`, а `/answer`
возвращаетipel вердикт только на TG-аккаунт. Но после любого завершённого раунда
`POST /tree/{code}/reveal` отдаёт все ответы владельца, если он не выключил
`reveal_answers`. Скрипт делает анонимного веб-гостя, проходит раунд (с любыми
ответами), завершает его и читает reveal.

Побочный эффект: в таблице появляется гостевая попытка.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import re
import sys
import urllib.parse
import urllib.request

BASE = "https://archa.site/v2/api/"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"


def tree_code(value: str) -> str:
    """ID из /t/XXXXXX, startapp=XXXXXX или tgWebAppStartParam=XXXXXX_...

    Длина кода у Archa плавающая (6–10 символов), поэтому не фиксируем её.
    """
    patterns = [
        r"/t/([A-Za-z0-9]{6,10})(?![A-Za-z0-9])",
        r"[?&]start(?:app)?=([A-Za-z0-9]{6,10})(?![A-Za-z0-9])",
        r"tgWebAppStartParam=([A-Za-z0-9]{6,10})(?:_[A-Za-z0-9]*)?",
    ]
    for p in patterns:
        m = re.search(p, value)
        if m:
            return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9]{6,10}", value):
        return value
    raise ValueError(f"не смог достать код ёлки из {value!r}")


class Client:
    def __init__(self, name: str) -> None:
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar)
        )
        self.name = name

    def post(self, path: str, body: dict) -> dict:
        req = urllib.request.Request(
            BASE + path.lstrip("/"),
            data=json.dumps(body).encode(),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": UA,
            },
        )
        with self.op.open(req, timeout=20) as r:
            data = json.load(r)
        if not data.get("ok"):
            raise RuntimeError(
                f"{path}: {data.get('error')} — {data.get('message', '')}".strip()
            )
        return data


def extract(client: Client, code: str) -> dict:
    client.post("guest", {"name": client.name, "lang": "ru", "src": "web"})
    start = client.post(f"tree/{code}/start", {})
    questions = start.get("questions", [])
    for q in questions:
        # вердикт гостю не показывают — отвечаем первым вариантом, лишь бы дойти до конца
        client.post(
            f"tree/{code}/answer", {"q": q["q"], "option": 0}
        )
    result = client.post(f"tree/{code}/finish", {}).get("result", {})
    reveal = client.post(f"tree/{code}/reveal", {})
    return {"result": result, "answers": reveal.get("answers", [])}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("target", help="код ёлки или ссылка на игру")
    ap.add_argument("--name", default="answer-kit", help="имя веб-гостя")
    ap.add_argument("--json", action="store_true", help="вывести сырой JSON")
    args = ap.parse_args()

    try:
        code = tree_code(args.target)
        data = extract(Client(args.name), code)
    except Exception as e:  # noqa: BLE001
        print(f"ошибка: {e}", file=sys.stderr)
        raise SystemExit(1)

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    print(f"Ёлка: {code} — {len(data['answers'])} вопросов")
    r = data["result"]
    print(f"проверочный раунд: {r.get('score')}/{r.get('n')} ({r.get('placement')})\n")
    for i, a in enumerate(data["answers"], 1):
        print(f"{i:2}. {a['text']}")
        print(f"    ✔ {a['options'][a['correct']]}\n")


if __name__ == "__main__":
    main()
