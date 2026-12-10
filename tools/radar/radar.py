#!/usr/bin/env python3
"""Deploy Radar: scan commit/<env>/<team>/<api>/ and render a self-contained HTML dashboard.

Shows qa-vs-prod drift per API, a live radar sweep of every API, and a 26-week
change heatmap taken from git history. Standard library only.

    python3 tools/radar/radar.py --root . --out dist/index.html
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENVS = ("qa", "prod")


def git(root, *args):
    try:
        out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def scan(root):
    """Return {(team, api): {env: {filename: sha1}}}."""
    found = {}
    base = Path(root) / "commit"
    for env in ENVS:
        for f in sorted((base / env).glob("*/*/*")):
            if not f.is_file():
                continue
            team, api = f.parts[-3], f.parts[-2]
            digest = hashlib.sha1(f.read_bytes()).hexdigest()[:8]
            found.setdefault((team, api), {}).setdefault(env, {})[f.name] = digest
    return found


def classify(envs):
    qa, prod = envs.get("qa"), envs.get("prod")
    if qa and not prod:
        return "qa-only", ["never promoted to prod"]
    if prod and not qa:
        return "prod-only", ["orphan: exists in prod but not in qa"]
    notes = []
    for name in sorted(set(qa) | set(prod)):
        if name not in prod:
            notes.append(f"{name} missing in prod")
        elif name not in qa:
            notes.append(f"{name} missing in qa")
        elif qa[name] != prod[name]:
            notes.append(f"{name} differs (qa {qa[name]} / prod {prod[name]})")
    return ("drifted", notes) if notes else ("synced", [])


def blip(team, api, status):
    """Deterministic radar position. Angle from the name, radius from severity."""
    h = int(hashlib.md5(f"{team}/{api}".encode()).hexdigest(), 16)
    angle = (h % 3600) / 3600 * 2 * math.pi
    base = {"synced": 0.30, "drifted": 0.62, "qa-only": 0.80, "prod-only": 0.92}[status]
    r = base + ((h >> 12) % 100) / 100 * 0.08
    return round(0.5 + 0.5 * r * math.cos(angle), 4), round(0.5 + 0.5 * r * math.sin(angle), 4), round(angle, 4)


def last_touch(root, env, team, api):
    return git(root, "log", "-1", "--format=%cs|%an", "--", f"commit/{env}/{team}/{api}") or "|"


def heatmap(root, weeks=26):
    today = dt.date.today()
    start = today - dt.timedelta(days=weeks * 7 - 1)
    counts = {}
    for d in git(root, "log", f"--since={start.isoformat()}", "--format=%cs", "--", "commit").splitlines():
        counts[d] = counts.get(d, 0) + 1
    # pad so the first column starts on a Monday
    start -= dt.timedelta(days=start.weekday())
    days, d = [], start
    while d <= today:
        days.append([d.isoformat(), counts.get(d.isoformat(), 0)])
        d += dt.timedelta(days=1)
    return days


def build(root):
    apis = []
    for (team, api), envs in sorted(scan(root).items()):
        status, notes = classify(envs)
        x, y, a = blip(team, api, status)
        touched = {}
        for env in envs:
            date, author = (last_touch(root, env, team, api).split("|") + [""])[:2]
            touched[env] = {"date": date, "author": author}
        apis.append({
            "team": team, "api": api, "status": status, "notes": notes,
            "x": x, "y": y, "angle": a,
            "envs": {e: [{"name": n, "sha": s} for n, s in sorted(fs.items())] for e, fs in envs.items()},
            "touched": touched,
        })
    counts = {}
    for a in apis:
        counts[a["status"]] = counts.get(a["status"], 0) + 1
    total = len(apis) or 1
    return {
        "generated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "commit": git(root, "rev-parse", "--short", "HEAD"),
        "apis": apis,
        "counts": counts,
        "health": round(100 * counts.get("synced", 0) / total),
        "heatmap": heatmap(root),
    }


def render(data):
    tpl = (HERE / "template.html").read_text()
    payload = json.dumps(data).replace("</", "<\\/")
    return tpl.replace("/*__DATA__*/null", payload)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--root", default=".")
    p.add_argument("--out", default="dist/index.html")
    args = p.parse_args()
    data = build(args.root)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data))
    print(f"radar: {len(data['apis'])} APIs, health {data['health']}%, {data['counts']} -> {out}")


if __name__ == "__main__":
    main()
