#!/usr/bin/env python3
"""Claude Code usage: status line and overview of all sessions.

  usage.py --statusline      called by Claude Code (JSON on stdin); shows and stores the plan limits
  usage.py [--days N]        table per session: tokens (subagents included), context size, cost, limits

Reads only local files in ~/.claude; sends nothing anywhere. Works on Linux and Windows.
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

for stream in (sys.stdin, sys.stdout):     # Windows: the console is not UTF-8 by itself
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

BASE = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
STORE = BASE / "usage"
LIMITS = STORE / "limits.json"
COSTS = STORE / "costs"


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    try:
        tmp.replace(path)      # several sessions write at once: never half a file
    except PermissionError:    # Windows: another session reads it right now; the next call writes again
        tmp.unlink(missing_ok=True)


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def bar(percent, color=False, width=10):
    """[███░░░░░░░] 28%; with color: green, yellow from 60%, red from 85%."""
    full = min(width, max(0, round(percent / 100 * width)))
    if percent > 0:
        full = max(1, full)
    blocks, rest = "█" * full, "░" * (width - full)
    if color:
        code = 31 if percent >= 85 else 33 if percent >= 60 else 32
        blocks = f"\033[{code}m{blocks}\033[0m"
    return f"[{blocks}{rest}] {percent:.0f}%"


def limits_text(limits, now=None, color=False):
    now, parts = now or time.time(), []
    for key, label in (("five_hour", "5u"), ("seven_day", "7d")):
        window = limits.get(key) or {}
        used, resets = window.get("used_percentage"), window.get("resets_at")
        if used is None:
            continue
        if resets and resets < now:
            parts.append(f"{label} opnieuw gestart")
            continue
        when = datetime.fromtimestamp(resets).strftime("%H:%M" if key == "five_hour" else "%d/%m %H:%M") if resets else "?"
        parts.append(f"{label} {bar(used, color)} (tot {when})")
    return " · ".join(parts)


def statusline():
    try:
        data = json.load(sys.stdin)
        limits = data.get("rate_limits") or {}
        if limits:
            write(LIMITS, {"limits": limits, "saved": time.time()})
        cost = (data.get("cost") or {}).get("total_cost_usd")
        sid = data.get("session_id")
        if sid and cost is not None:
            write(COSTS / f"{Path(sid).name}.json", {"usd": cost})
        parts = [(data.get("model") or {}).get("display_name") or "Claude"]
        context = (data.get("context_window") or {}).get("used_percentage")
        if context is not None:
            parts.append(f"context {bar(context, True)}")
        parts.append(limits_text(limits, color=True) or "limiet nog onbekend")
        print(" | ".join(parts))
    except Exception as e:      # a broken status line must never bother the session
        print(f"verbruik onbekend ({type(e).__name__})")


def read_session(main, since):
    """Tokens since `since` for one session, its subagents included."""
    total = {"calls": 0, "new": 0, "written": 0, "reread": 0}
    title = custom = None
    context = last = 0
    for path in [main, *main.with_suffix("").glob("subagents/**/*.jsonl")]:
        messages = {}
        with open(path, encoding="utf-8", errors="ignore") as lines:
            for line in lines:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if path == main:
                    title = d.get("aiTitle") or title
                    custom = d.get("customTitle") or custom
                m = d.get("message")
                if d.get("type") != "assistant" or not isinstance(m, dict) or not m.get("usage"):
                    continue
                try:
                    when = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
                except (KeyError, ValueError):
                    continue
                # one answer is stored on several lines with the same id: keep the last
                messages[m.get("id")] = (when, m["usage"])
        for when, u in messages.values():
            fresh = (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
            reread = u.get("cache_read_input_tokens") or 0
            if path == main and when >= last and fresh + reread:
                last, context = when, fresh + reread
            if when < since:
                continue
            total["calls"] += 1
            total["new"] += fresh
            total["written"] += u.get("output_tokens") or 0
            total["reread"] += reread
    return {**total, "name": custom or title or main.stem[:8], "context": context, "last": last, "id": main.stem}


def short(n):
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}k" if n >= 1e3 else str(n)


def report(days):
    midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    since = (midnight - timedelta(days=days - 1)).timestamp()
    rows = [read_session(p, since) for p in (BASE / "projects").glob("*/*.jsonl") if p.stat().st_mtime >= since]
    rows = sorted((r for r in rows if r["calls"]), key=lambda r: -r["reread"])
    print(f"Verbruik {'vandaag' if days == 1 else f'laatste {days} dagen'} (subagents meegeteld)\n")
    line = "{:<40} {:>8} {:>9} {:>8} {:>8} {:>8} {:>8} {:>7}"
    print(line.format("Sessie", "stappen", "geschr.", "nieuw", "herlezen", "context", "kost*", "laatst"))
    for r in rows:
        usd = read(COSTS / f"{r['id']}.json").get("usd")
        print(line.format(r["name"][:40], r["calls"], short(r["written"]), short(r["new"]), short(r["reread"]),
                          short(r["context"]), "-" if usd is None else f"${usd:.2f}",
                          datetime.fromtimestamp(r["last"]).strftime("%H:%M")))
    total = {k: sum(r[k] for r in rows) for k in ("calls", "written", "new", "reread")}
    print(line.format("TOTAAL", total["calls"], short(total["written"]), short(total["new"]), short(total["reread"]), "", "", ""))
    saved = read(LIMITS)
    text = limits_text(saved.get("limits") or {})
    print("\nLimiet abonnement: " + (f"{text}, gemeten om {datetime.fromtimestamp(saved['saved']):%d/%m %H:%M}" if text
                                     else "nog niet gemeten (komt van de statusregel)"))
    print("* schatting tegen API-prijzen voor de hele sessie, geen factuur")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["--statusline"]:
        statusline()
    elif not args:
        report(1)
    elif len(args) == 2 and args[0] == "--days" and args[1].isdecimal() and int(args[1]) > 0:
        report(int(args[1]))
    else:
        sys.exit(__doc__)
