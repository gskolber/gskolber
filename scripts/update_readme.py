#!/usr/bin/env python3
"""Updates dynamic sections of README.md. Modes: roll | anime | quote."""
import datetime as dt
import html
import json
import os
import re
import secrets
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ROLLS = ROOT / "data" / "rolls.json"
QUOTES = ROOT / "data" / "quotes.json"


def replace_section(name: str, body: str) -> None:
    text = README.read_text(encoding="utf-8")
    pattern = re.compile(rf"(<!-- {name}:START -->)(.*?)(<!-- {name}:END -->)", re.S)
    if not pattern.search(text):
        sys.exit(f"marker {name} not found in README.md")
    README.write_text(pattern.sub(lambda m: f"{m[1]}\n{body}\n{m[3]}", text), encoding="utf-8")


# ---------- d20 ----------
def flavor(n: int) -> str:
    if n == 20:
        return "🌟 **NATURAL 20!** The dragon never saw it coming."
    if n == 1:
        return "💀 **Natural 1.** You trip over your own sword."
    if n >= 15:
        return "⚔️ A solid hit."
    if n >= 8:
        return "🛡️ A glancing blow."
    return "😬 The goblin laughs at you."


def safe_user(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9-]", "", name)[:39] or "ghost"


def roll() -> None:
    user = safe_user(os.environ.get("ROLL_USER", "ghost"))
    n = secrets.randbelow(20) + 1
    data = json.loads(ROLLS.read_text())
    data["total"] += 1
    data["nat20"] += n == 20
    data["nat1"] += n == 1
    data["rolls"].insert(0, {"user": user, "roll": n, "date": dt.date.today().isoformat()})
    data["rolls"] = data["rolls"][:7]
    ROLLS.write_text(json.dumps(data, indent=2) + "\n")

    rows = "\n".join(
        f"| [@{r['user']}](https://github.com/{r['user']}) | 🎲 **{r['roll']}** | {r['date']} |"
        for r in data["rolls"]
    )
    body = (
        f"| Adventurer | Roll | Date |\n|---|---|---|\n{rows}\n\n"
        f"<sub>{data['total']} rolls so far · {data['nat20']}× natural 20 · {data['nat1']}× natural 1</sub>"
    )
    replace_section("ROLL", body)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"roll={n}\nflavor={flavor(n)}\n")
    print(n, flavor(n))


# ---------- quote of the day ----------
def quote() -> None:
    quotes = json.loads(QUOTES.read_text())
    q = quotes[dt.date.today().toordinal() % len(quotes)]
    replace_section(
        "QUOTE",
        f"> *“{q['text']}”*\n>\n> — **{q['who']}**, <sub>{q['from']}</sub>",
    )


# ---------- myanimelist ----------
def anime() -> None:
    user = os.environ.get("MAL_USER", "kolbergabriel")
    url = f"https://myanimelist.net/animelist/{user}/load.json?status=1&offset=0"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 gskolber-profile-readme"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            items = json.load(r)
    except Exception as e:  # keep the previous section on any failure
        print(f"myanimelist unavailable ({e}); leaving section untouched")
        return
    if not isinstance(items, list) or not items:
        print("nothing in 'watching'; leaving section untouched")
        return
    items.sort(key=lambda a: a.get("updated_at", 0), reverse=True)
    cells = []
    for a in items[:4]:
        title = html.escape(a.get("anime_title_eng") or a["anime_title"], quote=True)
        total = a.get("anime_num_episodes") or "?"
        link = "https://myanimelist.net" + a["anime_url"]
        cells.append(
            f'<td align="center" width="140"><a href="{link}">'
            f'<img src="{a["anime_image_path"]}" width="110" alt="{title}"></a><br>'
            f'<sub><b>{title}</b><br>ep {a["num_watched_episodes"]}/{total}</sub></td>'
        )
    replace_section("ANIME", f"<table><tr>{''.join(cells)}</tr></table>")


if __name__ == "__main__":
    modes = {"roll": roll, "anime": anime, "quote": quote}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        sys.exit("usage: update_readme.py roll|anime|quote")
    modes[sys.argv[1]]()
