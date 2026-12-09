#!/usr/bin/env python3
"""Community Connect Four played from the GitHub profile README.

Visitors play by opening an issue titled ``connect4|drop|<column>`` (the column
links in the README pre-fill it; links on the Vietnamese page add ``|vi`` so
the bot answers in Vietnamese). The workflow in .github/workflows/connect4.yml
runs ``play``: it applies the move to game/state.json, redraws the board between
the CONNECT4 markers of README.md and README.vi.md, and writes the issue reply.

Run ``python3 game/connect4.py render`` to redraw both READMEs from the state.
Only the standard library is used, so the runner needs no setup step.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "game" / "state.json"
READMES = {"en": ROOT / "README.md", "vi": ROOT / "README.vi.md"}
START_MARKER = "<!-- CONNECT4:START -->"
END_MARKER = "<!-- CONNECT4:END -->"
DEFAULT_REPO = "longlv296/longlv296"

ROWS, COLS = 6, 7
EMPTY, RED, YELLOW = 0, 1, 2
DISC = {EMPTY: "⚪", RED: "🔴", YELLOW: "🟡"}
WIN_DISC = {RED: "❤️", YELLOW: "💛"}
RECENT_MOVES_SHOWN = 5
TOP_PLAYERS_SHOWN = 5

TITLE_RE = re.compile(
    r"^\s*connect4\s*\|\s*(?:drop\s*\|\s*([1-7])|(new))\s*(?:\|\s*(en|vi)\s*)?$", re.IGNORECASE
)
LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:\[bot\])?$")

TEXT = {
    "en": {
        "team": {RED: "🔴 Red", YELLOW: "🟡 Yellow"},
        "issue_body": (
            "Just press **Submit new issue**, there is nothing to edit.\n\n"
            "A GitHub Action will play your move, update the board on the profile "
            "and close this issue in about a minute."
        ),
        "status_playing": "**Game #{n}** · Move {m} · It's **{team}**'s turn, click a column number to drop a disc",
        "status_won": "🎉 **{team} won game #{n}**, winning move by {finisher} · {new_link}",
        "status_draw": "🤝 **Game #{n} ended in a draw** · {new_link}",
        "new_game": "**▶ Start a new game**",
        "summary": "📜 Last moves · 🏆 Hall of fame",
        "last_moves": "Last moves",
        "moves_header": "| Disc | Player | Move |",
        "column": "Column {c}",
        "no_moves": "_No moves yet: be the first to play!_",
        "top_players": "Top players",
        "players_header": "| Rank | Player | Wins | Moves |",
        "no_players": "_The hall of fame is waiting for its first name._",
        "scores": "Finished games: 🔴 {r} wins · 🟡 {y} wins · 🤝 {d} draws",
        "reply_game_over": (
            "Sorry @{login}, game #{n} is already over. "
            "Start a new one with the **Start a new game** link on the [profile]({url})."
        ),
        "reply_full": "Sorry @{login}, column {c} is full. Pick another column on the [profile]({url}).",
        "reply_win": (
            "🎉 @{login} connected four! **{team} wins game #{n}** after {m} moves. "
            "Start the next game from the [profile]({url})."
        ),
        "reply_draw": "@{login} filled the last hole: game #{n} is a draw 🤝",
        "reply_move": "Thanks @{login}! You dropped {disc} into column {c}. Next up: **{team}**. [Back to the board]({url})",
        "reply_bad_title": (
            "I couldn't read that move. Use the column links on the [profile]({url}), "
            "they open an issue titled like `connect4|drop|4`."
        ),
        "reply_in_progress": "Game #{n} is still in progress, @{login}. Jump in and help finish it on the [profile]({url})!",
        "reply_started": "@{login} started game #{n}. 🔴 Red goes first, good luck!",
    },
    "vi": {
        "team": {RED: "🔴 Đỏ", YELLOW: "🟡 Vàng"},
        "issue_body": (
            "Bạn chỉ cần bấm **Submit new issue**, không cần sửa gì cả.\n\n"
            "GitHub Action sẽ đi nước của bạn, cập nhật bàn cờ trên profile "
            "và đóng issue này sau khoảng một phút."
        ),
        "status_playing": "**Ván #{n}** · Nước thứ {m} · Đến lượt **{team}**, bấm vào số cột để thả quân",
        "status_won": "🎉 **{team} thắng ván #{n}**, nước quyết định của {finisher} · {new_link}",
        "status_draw": "🤝 **Ván #{n} hoà** · {new_link}",
        "new_game": "**▶ Bắt đầu ván mới**",
        "summary": "📜 Nước đi gần đây · 🏆 Bảng vàng",
        "last_moves": "Nước đi gần đây",
        "moves_header": "| Quân | Người chơi | Nước đi |",
        "column": "Cột {c}",
        "no_moves": "_Chưa có nước đi nào, hãy là người mở màn!_",
        "top_players": "Người chơi hàng đầu",
        "players_header": "| Hạng | Người chơi | Thắng | Nước đi |",
        "no_players": "_Bảng vàng đang chờ cái tên đầu tiên._",
        "scores": "Các ván đã xong: 🔴 thắng {r} · 🟡 thắng {y} · 🤝 hoà {d}",
        "reply_game_over": (
            "Xin lỗi @{login}, ván #{n} đã kết thúc. "
            "Hãy bấm **Bắt đầu ván mới** trên [profile]({url})."
        ),
        "reply_full": "Xin lỗi @{login}, cột {c} đã đầy. Hãy chọn cột khác trên [profile]({url}).",
        "reply_win": (
            "🎉 @{login} đã nối được bốn quân! **{team} thắng ván #{n}** sau {m} nước. "
            "Bắt đầu ván tiếp theo trên [profile]({url}) nhé."
        ),
        "reply_draw": "@{login} đã lấp ô cuối cùng: ván #{n} hoà 🤝",
        "reply_move": "Cảm ơn @{login}! Bạn đã thả {disc} vào cột {c}. Lượt tiếp theo: **{team}**. [Quay lại bàn cờ]({url})",
        "reply_bad_title": (
            "Mình không đọc được nước đi này. Hãy dùng các số cột trên [profile]({url}), "
            "chúng sẽ mở issue có tiêu đề dạng `connect4|drop|4|vi`."
        ),
        "reply_in_progress": "Ván #{n} vẫn đang diễn ra, @{login}. Vào [profile]({url}) chơi tiếp cho xong ván nhé!",
        "reply_started": "@{login} đã bắt đầu ván #{n}. 🔴 Đỏ đi trước, chúc may mắn!",
    },
}


def profile_url(lang: str, repo: str, branch: str) -> str:
    if lang == "vi":
        return f"https://github.com/{repo}/blob/{branch}/README.vi.md"
    return f"https://github.com/{repo.split('/')[0]}"


# ── State ──────────────────────────────────────────────────────────────────


def new_game(previous: dict | None = None) -> dict:
    """A fresh board that keeps the all-time scores of ``previous``."""
    keep = previous or {}
    return {
        "board": [[EMPTY] * COLS for _ in range(ROWS)],
        "turn": RED,
        "status": "playing",  # playing | won | draw
        "winner": None,
        "winning_cells": [],
        "moves": [],
        "game_number": keep.get("game_number", 0) + 1,
        "scores": keep.get("scores", {"red": 0, "yellow": 0, "draw": 0}),
        "players": keep.get("players", {}),
    }


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return new_game()


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ── Rules ──────────────────────────────────────────────────────────────────


def drop_row(board: list[list[int]], col: int) -> int | None:
    """Row a disc dropped into ``col`` lands on, or None if the column is full."""
    for row in range(ROWS - 1, -1, -1):
        if board[row][col] == EMPTY:
            return row
    return None


def winning_line(board: list[list[int]], row: int, col: int) -> list[list[int]]:
    """Cells of the line of four or more through (row, col), or [] if none."""
    player = board[row][col]
    for d_row, d_col in ((0, 1), (1, 0), (1, 1), (1, -1)):
        line = [[row, col]]
        for sign in (1, -1):
            r, c = row + sign * d_row, col + sign * d_col
            while 0 <= r < ROWS and 0 <= c < COLS and board[r][c] == player:
                line.append([r, c])
                r, c = r + sign * d_row, c + sign * d_col
        if len(line) >= 4:
            return sorted(line)
    return []


def play_move(state: dict, login: str, col: int, issue: int | None, lang: str, url: str) -> str:
    """Apply a move by ``login`` in 0-based ``col``. Returns the issue reply."""
    t = TEXT[lang]
    if state["status"] != "playing":
        return t["reply_game_over"].format(login=login, n=state["game_number"], url=url)
    row = drop_row(state["board"], col)
    if row is None:
        return t["reply_full"].format(login=login, c=col + 1, url=url)

    player = state["turn"]
    state["board"][row][col] = player
    state["moves"].append({"login": login, "player": player, "col": col + 1, "issue": issue})
    stats = state["players"].setdefault(login, {"moves": 0, "wins": 0})
    stats["moves"] += 1

    line = winning_line(state["board"], row, col)
    if line:
        state["status"] = "won"
        state["winner"] = player
        state["winning_cells"] = line
        state["scores"]["red" if player == RED else "yellow"] += 1
        stats["wins"] += 1
        return t["reply_win"].format(
            login=login, team=t["team"][player], n=state["game_number"], m=len(state["moves"]), url=url
        )
    if all(state["board"][0][c] != EMPTY for c in range(COLS)):
        state["status"] = "draw"
        state["scores"]["draw"] += 1
        return t["reply_draw"].format(login=login, n=state["game_number"])

    state["turn"] = YELLOW if player == RED else RED
    return t["reply_move"].format(login=login, disc=DISC[player], c=col + 1, team=t["team"][state["turn"]], url=url)


def handle_title(
    state: dict, title: str, login: str, owner: str, issue: int | None, repo: str, branch: str
) -> tuple[dict, str]:
    """Interpret an issue title. Returns the (possibly new) state and the reply."""
    match = TITLE_RE.match(title or "")
    lang = (match.group(3) if match and match.group(3) else "").lower()
    if not lang:
        lang = "vi" if (title or "").strip().lower().endswith("|vi") else "en"
    t, url = TEXT[lang], profile_url(lang, repo, branch)
    if not match:
        return state, t["reply_bad_title"].format(url=url)
    if match.group(2):  # new game
        if state["status"] == "playing" and state["moves"] and login.lower() != owner.lower():
            return state, t["reply_in_progress"].format(login=login, n=state["game_number"], url=url)
        fresh = new_game(state)
        return fresh, t["reply_started"].format(login=login, n=fresh["game_number"])
    return state, play_move(state, login, int(match.group(1)) - 1, issue, lang, url)


# ── README rendering ───────────────────────────────────────────────────────


def issue_link(repo: str, command: str, lang: str) -> str:
    title = command if lang == "en" else f"{command}|{lang}"
    return (
        f"https://github.com/{repo}/issues/new"
        f"?title={quote(title, safe='')}&body={quote(TEXT[lang]['issue_body'], safe='')}"
    )


def player_link(login: str) -> str:
    return f"[@{login}](https://github.com/{login})"


def render_board(state: dict, repo: str, lang: str) -> str:
    playing = state["status"] == "playing"
    winners = {tuple(cell) for cell in state["winning_cells"]}
    header_cells = []
    for col in range(COLS):
        label = f"**{col + 1}**"
        if playing and state["board"][0][col] == EMPTY:
            label = f"[{label}]({issue_link(repo, f'connect4|drop|{col + 1}', lang)})"
        header_cells.append(label)
    lines = ["| " + " | ".join(header_cells) + " |", "|" + ":-:|" * COLS]
    for row in range(ROWS):
        cells = []
        for col in range(COLS):
            disc = state["board"][row][col]
            cells.append(WIN_DISC[disc] if (row, col) in winners else DISC[disc])
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def render_status(state: dict, repo: str, lang: str) -> str:
    t, number = TEXT[lang], state["game_number"]
    if state["status"] == "playing":
        return t["status_playing"].format(n=number, m=len(state["moves"]) + 1, team=t["team"][state["turn"]])
    new_link = f"[{t['new_game']}]({issue_link(repo, 'connect4|new', lang)})"
    if state["status"] == "won":
        finisher = player_link(state["moves"][-1]["login"])
        return t["status_won"].format(team=t["team"][state["winner"]], n=number, finisher=finisher, new_link=new_link)
    return t["status_draw"].format(n=number, new_link=new_link)


def render_tables(state: dict, lang: str) -> str:
    t = TEXT[lang]
    recent = state["moves"][-RECENT_MOVES_SHOWN:][::-1]
    if recent:
        rows = [
            f"| {DISC[m['player']]} | {player_link(m['login'])} | {t['column'].format(c=m['col'])} |"
            for m in recent
        ]
        moves_table = t["moves_header"] + "\n|:-:|:--|:--|\n" + "\n".join(rows)
    else:
        moves_table = t["no_moves"]

    ranked = sorted(state["players"].items(), key=lambda kv: (-kv[1]["wins"], -kv[1]["moves"], kv[0].lower()))
    if ranked:
        medals = ["🥇", "🥈", "🥉"]
        rows = [
            f"| {medals[i] if i < len(medals) else i + 1} | {player_link(login)} | {s['wins']} | {s['moves']} |"
            for i, (login, s) in enumerate(ranked[:TOP_PLAYERS_SHOWN])
        ]
        players_table = t["players_header"] + "\n|:-:|:--|:-:|:-:|\n" + "\n".join(rows)
    else:
        players_table = t["no_players"]

    s = state["scores"]
    scores = t["scores"].format(r=s["red"], y=s["yellow"], d=s["draw"])
    return (
        f"<details>\n<summary><b>{t['summary']}</b></summary>\n\n"
        f"**{t['last_moves']}**\n\n{moves_table}\n\n"
        f"**{t['top_players']}**\n\n{players_table}\n\n"
        f"<sub>{scores}</sub>\n\n"
        "</details>"
    )


def render_section(state: dict, repo: str, lang: str) -> str:
    return "\n\n".join(
        [
            START_MARKER,
            '<div align="center">',
            render_status(state, repo, lang),
            render_board(state, repo, lang),
            render_tables(state, lang),
            "</div>",
            END_MARKER,
        ]
    )


def update_readmes(state: dict, repo: str) -> None:
    for lang, path in READMES.items():
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        start, end = text.find(START_MARKER), text.find(END_MARKER)
        if start == -1 or end == -1 or end < start:
            sys.exit(f"{path.name} must contain {START_MARKER} and {END_MARKER}")
        text = text[:start] + render_section(state, repo, lang) + text[end + len(END_MARKER):]
        path.write_text(text, encoding="utf-8")


# ── CLI ────────────────────────────────────────────────────────────────────


def clean_login(raw: str) -> str:
    raw = (raw or "").strip()
    if not LOGIN_RE.match(raw):
        sys.exit(f"Refusing unexpected login: {raw!r}")
    return raw


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    render = sub.add_parser("render", help="redraw the README boards from game/state.json")
    render.add_argument("--repo", default=os.environ.get("REPO", DEFAULT_REPO))
    play = sub.add_parser("play", help="apply the move from an issue (reads ISSUE_* env vars)")
    play.add_argument("--reply-file", required=True, help="where to write the issue reply")
    play.add_argument("--commit-file", required=True, help="where to write the commit message")
    args = parser.parse_args()

    if args.command == "render":
        state = load_state()
        save_state(state)
        update_readmes(state, args.repo)
        return

    repo = os.environ.get("REPO", DEFAULT_REPO)
    branch = os.environ.get("BRANCH", "master")
    login = clean_login(os.environ.get("ISSUE_USER", ""))
    owner = os.environ.get("REPO_OWNER", repo.split("/")[0])
    issue_env = os.environ.get("ISSUE_NUMBER", "")
    issue = int(issue_env) if issue_env.isdigit() else None

    before = json.dumps(load_state(), sort_keys=True)
    state, reply = handle_title(
        json.loads(before), os.environ.get("ISSUE_TITLE", ""), login, owner, issue, repo, branch
    )
    changed = json.dumps(state, sort_keys=True) != before
    if changed:
        save_state(state)
        update_readmes(state, repo)
    Path(args.reply_file).write_text(reply + "\n", encoding="utf-8")
    Path(args.commit_file).write_text(
        f"connect4: move by @{login} (#{issue})\n" if changed else "", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
