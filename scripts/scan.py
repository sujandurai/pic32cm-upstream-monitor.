import json, subprocess, os, re, html, datetime as dt

REPOS = os.environ["REPOS"].split()
KEYWORDS = [k.strip() for k in os.environ["KEYWORDS"].split(",") if k.strip()]
DAYS = int(os.environ.get("DAYS", "1"))
since = (dt.datetime.utcnow() - dt.timedelta(days=DAYS)).strftime("%Y-%m-%d")

FIELDS = "number,title,url,state,labels,updatedAt,createdAt,author,repository,body,isPullRequest,commentsCount"

# tier 1 = best match. (name, text color, background, highlight color)
TIERS = {
    1: ("EXACT PART: PIC32CM5164LS00048", "#b00020", "#fdeaea", "#ffb3b3"),
    2: ("PIC32CM LS family",              "#c25e00", "#fff3e0", "#ffd699"),
    3: ("PIC32CM",                        "#0b5cad", "#e8f2fc", "#b9d9f7"),
    4: ("Related",                        "#666666", "#f3f3f3", "#dddddd"),
}
P1 = r"pic32cm5164ls00\w*"
P2 = r"pic32cm5164ls\w*|pic32cm[_\- ]?ls\w*"
P3 = r"pic32cm\w*"
ALL = re.compile(f"({P1})|({P2})|({P3})", re.I)

def tier_of(text):
    t = text.lower()
    if re.search(P1, t): return 1
    if re.search(P2, t): return 2
    if re.search(P3, t): return 3
    return 4

def highlight(escaped_text):
    def repl(m):
        tier = 1 if m.group(1) else 2 if m.group(2) else 3
        _, fg, _, hl = TIERS[tier]
        return f'<span style="background:{hl};color:{fg};font-weight:bold;padding:0 2px">{m.group(0)}</span>'
    return ALL.sub(repl, escaped_text)

items = {}
for repo in REPOS:
    for kw in KEYWORDS:
        cmd = ["gh", "search", "issues", f'"{kw}"', "--repo", repo,
               "--updated", f">={since}", "--match", "title,body",
               "--limit", "50", "--json", FIELDS]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"WARN {repo} / {kw}: {r.stderr.strip()}")
            continue
        for it in json.loads(r.stdout or "[]"):
            e = items.setdefault(it["url"], {"d": it, "kws": set()})
            e["kws"].add(kw)

if not items:
    print("No matches")
    raise SystemExit(0)

for e in items.values():
    d = e["d"]
    labels = " ".join(l["name"] for l in d.get("labels", []))
    e["tier"] = tier_of(f'{d["title"]} {d.get("body") or ""} {labels}')

def ts(s):
    return s[:16].replace("T", " ") + " UTC"

counts = {t: sum(1 for e in items.values() if e["tier"] == t) for t in TIERS}
ordered = sorted(items.values(), key=lambda e: (e["tier"], -dt.datetime.fromisoformat(
    e["d"]["updatedAt"].replace("Z", "+00:00")).timestamp()))

out = ['<div style="font-family:Arial,sans-serif;max-width:820px">']
out.append(f'<h2>PIC32CM LS00 upstream digest</h2>'
           f'<p>Window: last {DAYS} day(s), since {since}. Total: <b>{len(items)}</b> item(s). '
           f'Sorted by relevance, newest first within each level.</p>')

out.append('<table style="border-collapse:collapse;margin-bottom:16px">')
for t, (name, fg, bg, _) in TIERS.items():
    out.append(f'<tr><td style="background:{bg};color:{fg};font-weight:bold;padding:6px 14px;'
               f'border-left:6px solid {fg}">{name}</td>'
               f'<td style="padding:6px 14px" align="center"><b>{counts[t]}</b></td></tr>')
out.append('</table>')

current = None
for e in ordered:
    d = e["d"]; t = e["tier"]
    name, fg, bg, _ = TIERS[t]
    if t != current:
        current = t
        out.append(f'<h3 style="color:{fg};border-bottom:2px solid {fg};padding-bottom:4px;margin-top:28px">'
                   f'{name} ({counts[t]})</h3>')
    kind = "Pull request" if d.get("isPullRequest") else "Issue"
    labels = ", ".join(l["name"] for l in d.get("labels", [])) or "none"
    author = (d.get("author") or {}).get("login", "unknown")
    body = " ".join((d.get("body") or "").split())[:400]
    if len(body) == 400: body += "..."
    repo = d["repository"]["nameWithOwner"]
    out.append(
        f'<div style="margin:12px 0;padding:10px 12px;background:{bg};border-left:6px solid {fg};border-radius:4px">'
        f'<div style="font-size:12px;color:{fg}"><b>{html.escape(repo)}</b> | {kind} #{d["number"]} | {d["state"]}</div>'
        f'<div style="font-size:15px;margin:4px 0"><a href="{d["url"]}" style="color:{fg}">'
        f'{highlight(html.escape(d["title"]))}</a></div>'
        f'<div style="font-size:12px;color:#555">By {html.escape(author)} | created {ts(d["createdAt"])} | '
        f'updated {ts(d["updatedAt"])} | {d.get("commentsCount", 0)} comments</div>'
        f'<div style="font-size:12px;color:#555">Labels: {html.escape(labels)}</div>'
        f'<div style="font-size:12px;color:{fg}">Matched search: {html.escape(", ".join(sorted(e["kws"])))}</div>'
        f'<div style="font-size:13px;margin-top:6px;color:#222">{highlight(html.escape(body))}</div>'
        '</div>')

out.append('</div>')
open("report.html", "w", encoding="utf-8").write("\n".join(out))
print(f"Wrote report.html with {len(items)} items: {counts}")
