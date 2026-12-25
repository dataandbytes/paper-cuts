#!/usr/bin/env python3
"""Private ledger for recurring work problems. Standard library only, no network."""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

WINDOW = 28       # days of history used for ranking and for the "before" rate
MIN_AFTER = 14    # days to wait before judging a fix
KINDS = ["remove", "default", "upstream", "template", "checklist", "batch", "automate", "handoff"]


def ledger_path():
    custom = os.environ.get("PAPERCUTS_LEDGER")
    return Path(custom).expanduser() if custom else Path.home() / ".papercuts" / "ledger.jsonl"


def load():
    path = ledger_path()
    if not path.exists():
        return []
    events = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                event = json.loads(line)
                event["date"] = date.fromisoformat(event["date"])
                event["id"], event["type"]
            except (ValueError, KeyError, TypeError) as error:
                sys.exit(f"{path} line {number} is damaged ({error}). Fix or remove that line; nothing was changed.")
            events.append(event)
    return events


def append(event):
    path = ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in event.items() if v is not None}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def cuts(events):
    """Group events by cut: title, hits, clears, and the current fix if one is open."""
    result = {}
    for e in events:
        cut = result.setdefault(e["id"], {"title": e["id"], "hits": [], "clears": [], "fixes": []})
        if e["type"] == "hit":
            cut["title"] = e.get("title", cut["title"])
            cut["hits"].append(e)
        elif e["type"] == "clear":
            cut["clears"].append(e)
        elif e["type"] == "fix":
            cut["fixes"].append(dict(e, outcome=None))
        elif e["type"] == "close":
            if cut["fixes"] and cut["fixes"][-1]["outcome"] is None:
                cut["fixes"][-1]["outcome"] = e["outcome"]
            cut["closed"] = e
    return result


def open_fix(cut):
    return cut["fixes"][-1] if cut["fixes"] and cut["fixes"][-1]["outcome"] is None else None


def is_accepted(cut):
    return cut.get("closed", {}).get("outcome") == "accepted"


def need(all_cuts, cut_id):
    if cut_id not in all_cuts:
        known = ", ".join(sorted(all_cuts)) or "none yet"
        sys.exit(f"No cut called '{cut_id}'. Known ids: {known}")
    return all_cuts[cut_id]


def slug(title, taken):
    base = "-".join(re.findall(r"\w+", title.lower())[:5]) or "cut"
    name, n = base, 2
    while name in taken:
        name, n = f"{base}-{n}", n + 1
    return name


def minutes_text(hits):
    known = [h["minutes"] for h in hits if h.get("minutes") is not None]
    if not known:
        return "minutes unknown"
    missing = len(hits) - len(known)
    return f"{sum(known):g} min" + (f" (+{missing} without minutes)" if missing else "")


def cmd_log(args):
    all_cuts = cuts(load())
    if args.id:
        title = need(all_cuts, args.id)["title"]
        cut_id = args.id
    elif args.title:
        same = [i for i, c in all_cuts.items() if c["title"].casefold() == args.title.strip().casefold()]
        title, cut_id = args.title.strip(), same[0] if same else slug(args.title, all_cuts)
    else:
        sys.exit("Give a title for a new cut, or --id for one you have seen before.")
    append({"type": "hit", "id": cut_id, "title": title, "date": args.date, "minutes": args.minutes, "note": args.note})
    hits = cuts(load())[cut_id]["hits"]
    print(f"Logged {cut_id}: seen {len(hits)}x since {min(h['date'] for h in hits)}, {minutes_text(hits)}")
    print(f"Ledger: {ledger_path()}")


def cmd_rank(args):
    start = args.date - timedelta(days=args.days - 1)
    rows = []
    for cut_id, cut in cuts(load()).items():
        hits = [h for h in cut["hits"] if start <= h["date"] <= args.date]
        if hits and not is_accepted(cut):
            total = sum(h.get("minutes") or 0 for h in hits)
            rows.append((total, len(hits), cut_id, cut, hits))
    if not rows:
        print(f"No cuts logged from {start} to {args.date}.")
        return
    print(f"{start} to {args.date}, by known minutes, then by count")
    for total, count, cut_id, cut, hits in sorted(rows, key=lambda r: (-r[0], -r[1], r[2])):
        flag = " [fix in place]" if open_fix(cut) else ""
        print(f"- {cut_id}: {count}x, {minutes_text(hits)}{flag} | {cut['title']}")


def cmd_fix(args):
    all_cuts = cuts(load())
    cut = need(all_cuts, args.id)
    if open_fix(cut):
        sys.exit(f"'{args.id}' already has an open fix. Close it first.")
    others = [i for i, c in all_cuts.items() if open_fix(c)]
    if others and not args.also:
        sys.exit(f"Still testing a fix for: {', '.join(others)}. Close it, or pass --also to run both.")
    append({"type": "fix", "id": args.id, "date": args.date, "what": args.what, "kind": args.kind, "cost": args.cost})
    print(f"Fix recorded for {args.id}. Check it from {args.date + timedelta(days=MIN_AFTER)}.")


def cmd_clear(args):
    need(cuts(load()), args.id)
    append({"type": "clear", "id": args.id, "date": args.date, "note": args.note})
    print(f"Noted: {args.id} came up on {args.date} and went fine.")


def cmd_close(args):
    cut = need(cuts(load()), args.id)
    if args.outcome != "accepted" and not open_fix(cut):
        sys.exit(f"'{args.id}' has no open fix. Only 'accepted' can close a cut without one.")
    append({"type": "close", "id": args.id, "date": args.date, "outcome": args.outcome, "note": args.note})
    print(f"Closed {args.id}: {args.outcome}")


def judge(cut, today):
    """Compare sightings per week before and after the open fix. The fix day itself counts for neither."""
    fix = open_fix(cut)
    began = fix["date"]
    earlier = [h for h in cut["hits"] if h["date"] < began]
    before = [h for h in earlier if (began - h["date"]).days <= WINDOW]
    after = [h for h in cut["hits"] if began < h["date"] <= today]
    clears = [c for c in cut["clears"] if began < c["date"] <= today]
    days_after = (today - began).days
    # A short history would inflate the rate, so never divide by less than a week.
    tracked = (began - min(h["date"] for h in earlier)).days if earlier else 0
    days_before = min(WINDOW, max(7, tracked))
    rate_before = len(before) * 7 / days_before
    rate_after = len(after) * 7 / days_after if days_after > 0 else 0

    if days_after < MIN_AFTER:
        verdict = "too early"
    elif len(before) < 2:
        verdict = "no baseline"
    elif not after:
        verdict = "holding" if len(clears) >= 2 else "unproven"
    else:
        verdict = "better" if rate_after <= rate_before * 0.75 else "not working"

    saved = None
    known = [h["minutes"] for h in before if h.get("minutes") is not None]
    after_known = all(h.get("minutes") is not None for h in after)
    if verdict in ("holding", "better") and known and after_known:
        lost_before = sum(known) / len(known) * rate_before * days_after / 7
        saved = lost_before - sum(h["minutes"] for h in after)
    return {"verdict": verdict, "before": len(before), "days_before": days_before, "rate_before": rate_before,
            "after": len(after), "days_after": days_after, "rate_after": rate_after,
            "clears": len(clears), "saved": saved, "cost": fix.get("cost")}


def cmd_check(args):
    found = False
    for cut_id, cut in cuts(load()).items():
        fix = open_fix(cut)
        if not fix or fix["date"] > args.date:
            continue
        found = True
        r = judge(cut, args.date)
        print(f"{cut_id}: {r['verdict']}")
        print(f"  fix: {fix['what']} ({fix['kind']}, {fix['date']})")
        print(f"  before: {r['before']}x in {r['days_before']} days ({r['rate_before']:.1f}/week)")
        print(f"  after: {r['after']}x in {r['days_after']} days ({r['rate_after']:.1f}/week), went fine {r['clears']}x")
        if r["saved"] is not None:
            line = f"  estimated time saved so far: {r['saved']:.0f} min"
            if r["cost"] is not None:
                line += f", minus {r['cost']:g} min to build = {r['saved'] - r['cost']:.0f} min net"
            print(line)
    if not found:
        print("No open fixes to check.")


def git(repo, *args):
    try:
        done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    except FileNotFoundError:
        sys.exit("git is not installed or not on PATH.")
    return done.returncode, done.stdout, done.stderr


def cmd_scan(args):
    code, email, _ = git(args.repo, "config", "user.email")
    author = args.author or email.strip()
    if not author:
        sys.exit("No git user.email is set. Pass --author with your own email.")
    since = args.date - timedelta(days=args.days)
    code, out, error = git(args.repo, "log", "--no-merges", "--fixed-strings", f"--author={author}",
                           f"--since={since}T00:00:00", "--date=short", "--name-only",
                           "--format=%x1e%ad%x1f%s%x1f")
    if code:
        sys.exit(f"Could not read git history: {error.strip()}")
    subjects, fixes, reverts, total = defaultdict(list), Counter(), [], 0
    for record in out.split("\x1e")[1:]:
        day, subject, files = record.split("\x1f", 2)
        total += 1
        if subject.lower().startswith("revert"):
            reverts.append(f"{day} {subject}")
            continue
        key = re.sub(r"[\W\d_]+", " ", subject.lower()).strip()
        if key:
            subjects[key].append((day, subject))
        if re.match(r"(hot)?fix(es|ed)?\b", subject.lower()):
            fixes.update(set(f for f in files.splitlines() if f.strip()))
    print(f"{total} of your commits since {since}. These are leads to ask about, not logged cuts.")
    repeated = sorted((v for v in subjects.values() if len({d for d, _ in v}) >= 3), key=len, reverse=True)[:8]
    print("\nSame message on 3+ days:")
    for group in repeated:
        print(f"- {len(group)}x, {group[-1][0]} to {group[0][0]}: {group[0][1]}")
    if not repeated:
        print("- none")
    print("\nFiles in 3+ fix commits:")
    often = [(f, n) for f, n in fixes.most_common(8) if n >= 3]
    for name, count in often:
        print(f"- {count}x {name}")
    if not often:
        print("- none")
    print(f"\nReverts: {len(reverts)}")
    for line in reverts[:5]:
        print(f"- {line}")


def cmd_export(args):
    inside = lambda e: args.since <= e["date"] <= args.date
    print(f"# Paper cuts, {args.since} to {args.date}\n")
    print("| Problem | Seen | Time lost | Fixes tried |\n|---|---|---|---|")
    for cut in cuts(load()).values():
        hits = [h for h in cut["hits"] if inside(h)]
        fixes = [f for f in cut["fixes"] if inside(f)]
        if hits or fixes:
            tried = "; ".join(f"{f['what']} ({f['outcome'] or 'open'})" for f in fixes)
            tried = tried or ("accepted as is" if is_accepted(cut) else "none")
            cells = [cut["title"], f"{len(hits)}x", minutes_text(hits) if hits else "-", tried]
            print("| " + " | ".join(c.replace("|", "\\|").replace("\n", " ") for c in cells) + " |")
    print("\nMinutes are self-reported. Problems nobody logged are missing.")


def cmd_undo(args):
    path = ledger_path()
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    if not lines:
        sys.exit("The ledger is empty.")
    removed = lines.pop()
    temp = path.with_suffix(".tmp")
    temp.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    temp.replace(path)
    print(f"Removed: {removed}")


def minutes(value):
    number = float(value)
    if not 0 <= number < 100000:
        raise argparse.ArgumentTypeError("must be zero or more")
    return number


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, function, help_text):
        p = commands.add_parser(name, help=help_text)
        p.add_argument("--date", type=date.fromisoformat, default=date.today(), help="YYYY-MM-DD, default today")
        p.set_defaults(run=function)
        return p

    p = add("log", cmd_log, "record a sighting")
    p.add_argument("title", nargs="?")
    p.add_argument("--id")
    p.add_argument("--minutes", type=minutes)
    p.add_argument("--note")
    p = add("rank", cmd_rank, "list recent cuts, costliest first")
    p.add_argument("--days", type=int, default=WINDOW)
    p = add("fix", cmd_fix, "record a fix now in use")
    p.add_argument("id")
    p.add_argument("--what", required=True)
    p.add_argument("--kind", required=True, choices=KINDS)
    p.add_argument("--cost", type=minutes, help="minutes spent building it")
    p.add_argument("--also", action="store_true", help="allow a second open fix")
    p = add("clear", cmd_clear, "it came up and went fine")
    p.add_argument("id")
    p.add_argument("--note")
    add("check", cmd_check, "did open fixes work?")
    p = add("close", cmd_close, "finish with a cut")
    p.add_argument("id")
    p.add_argument("--outcome", required=True, choices=["kept", "reverted", "accepted"])
    p.add_argument("--note")
    p = add("scan", cmd_scan, "find leads in your own git commits")
    p.add_argument("repo", type=Path)
    p.add_argument("--days", type=int, default=90)
    p.add_argument("--author")
    p = add("export", cmd_export, "Markdown summary")
    p.add_argument("--since", type=date.fromisoformat, required=True)
    add("undo", cmd_undo, "remove the last entry")

    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
