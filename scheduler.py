import csv, json, re
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

LIMITS = {"x": 280, "instagram": 2200, "facebook": 5000}   # example limits: edit them, check each platform's rules

@dataclass
class Post:
    id: int
    platform: str
    when: datetime
    text: str
    status: str = "scheduled"

def load_posts(path):
    posts = []
    with open(path, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f), 1):
            when = datetime.strptime(row["when"].strip(), "%Y-%m-%d %H:%M")
            posts.append(Post(i, row["platform"].strip().lower(), when, row["text"].strip()))
    return posts

def problems(posts, now, check_past=True):
    bad, seen = [], set()
    for p in posts:
        if p.platform not in LIMITS:
            bad.append(f"#{p.id}: unknown platform '{p.platform}'")
        elif len(p.text) > LIMITS[p.platform]:
            bad.append(f"#{p.id}: too long for {p.platform} ({len(p.text)}/{LIMITS[p.platform]})")
        if check_past and p.when < now:
            bad.append(f"#{p.id}: time is in the past")
        if (p.platform, p.text) in seen:
            bad.append(f"#{p.id}: duplicate text on {p.platform}")
        seen.add((p.platform, p.text))
    return bad

def auto_schedule(texts, platform, start, per_day=2, slots=("09:00", "19:00")):
    posts = []
    for n, text in enumerate(texts):
        day = start + timedelta(days=n // per_day)
        hh, mm = slots[n % per_day].split(":")
        posts.append(Post(n + 1, platform, day.replace(hour=int(hh), minute=int(mm)), text))
    return posts

def due(posts, now):
    return sorted((p for p in posts if p.status == "scheduled" and p.when <= now), key=lambda p: p.when)

def publish(post, outbox):
    # SIMULATED: a real tool would call the platform's official API here
    line = {"id": post.id, "platform": post.platform, "when": post.when.isoformat(" "), "text": post.text}
    with open(outbox, "a", encoding="utf-8") as f:
        f.write(json.dumps(line) + "\n")
    post.status = "sent"

def save_state(posts, path):
    Path(path).write_text(json.dumps({p.id: p.status for p in posts}))

def load_state(posts, path):
    if Path(path).exists():
        saved = json.loads(Path(path).read_text())
        for p in posts:
            p.status = saved.get(str(p.id), p.status)

def hashtags(text):
    return re.findall(r"#\w+", text)

def run_once(csv_path, now, outbox, state):
    posts = load_posts(csv_path)
    load_state(posts, state)
    sent = 0
    for p in due(posts, now):
        publish(p, outbox)
        sent += 1
    save_state(posts, state)
    return sent

def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Content scheduler (dry run by default)")
    ap.add_argument("csv"); ap.add_argument("--now", default=None, help="YYYY-MM-DD HH:MM (default: real time)")
    ap.add_argument("--send-due", action="store_true")
    a = ap.parse_args(argv)
    now = datetime.strptime(a.now, "%Y-%m-%d %H:%M") if a.now else datetime.now()
    posts = load_posts(a.csv)
    load_state(posts, "state.json")
    bad = problems(posts, now, check_past=not a.send_due)
    for line in bad: print("PROBLEM", line)
    waiting = due(posts, now)
    print(len(waiting), "post(s) due at", now.strftime("%Y-%m-%d %H:%M"))
    if a.send_due and not bad:
        sent = run_once(a.csv, now, "outbox.jsonl", "state.json")
        print("sent (simulated):", sent)

if __name__ == "__main__":
    main()
