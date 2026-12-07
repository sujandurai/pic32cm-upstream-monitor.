import json, subprocess, os, html, datetime as dt

REPOS = os.environ["REPOS"].split()
KEYWORDS = [k.strip() for k in os.environ["KEYWORDS"].split(",") if k.strip()]
DAYS = int(os.environ.get("DAYS", "1"))
since = (dt.datetime.utcnow() - dt.timedelta(days=DAYS)).strftime("%Y-%m-%d")

FIELDS = "number,title,url,state,labels,updatedAt,createdAt,author,repository,body,isPullRequest,commentsCount"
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
            e = items.setdefault(it["url"], {"d": it, "kws": set(), "title_hit": 0})
            e["kws"].add(kw)
            if kw.lower() in it["title"].lower():
                e["title_hit"] += 1

if not items:
    print("No matches")
    raise SystemExit(0)

def ts(s):
    return s[:16].replace("T", " ") + " UTC"

def score(e):
    return 3 * e["title_hit"] + len(e["kws"])

by_repo = {}
for e in items.values():
    by_repo.setdefault(e["d"]["repository"]["nameWithOwner"], []).append(e)

out = ['<div style="font-family:Arial,sans-serif;max-width:800px">']
out.append(f'<h2>PIC32CM LS00 upstream digest</h2>'
           f'<p>Window: last {DAYS} day(s), since {since}. '
           f'Total: <b>{len(items)}</b> item(s).</p>')
out.append('<table style="border-collapse:collapse"><tr><th align="left" style="padding:4px 12px 4px 0">Repository</th><th>Items</th></tr>')
for repo, lst in sorted(by_repo.items()):
    out.append(f'<tr><td style="padding:4px 12px 4px 0">{html.escape(repo)}</td><td align="center">{len(lst)}</td></tr>')
out.append('</table>')

for repo, lst in sorted(by_repo.items()):
    lst.sort(key=lambda e: (score(e), e["d"]["updatedAt"]), reverse=True)
    out.append(f'<h3 style="border-bottom:2px solid #ccc;padding-bottom:4px;margin-top:28px">{html.escape(repo)}</h3>')
    for e in lst:
        d = e["d"]
        kind = "Pull request" if d.get("isPullRequest") else "Issue"
        labels = ", ".join(l["name"] for l in d.get("labels", [])) or "none"
        author = (d.get("author") or {}).get("login", "unknown")
        body = " ".join((d.get("body") or "").split())[:350]
        if len(body) == 350:
            body += "..."
        out.append(
            '<div style="margin:12px 0;padding:10px;border:1px solid #ddd;border-radius:6px">'
            f'<div><b>{kind} #{d["number"]}</b> | {d["state"]}</div>'
            f'<div style="font-size:15px;margin:4px 0"><a href="{d["url"]}">{html.escape(d["title"])}</a></div>'
            f'<div style="font-size:12px;color:#555">By {html.escape(author)} | '
            f'created {ts(d["createdAt"])} | updated {ts(d["updatedAt"])} | '
            f'{d.get("commentsCount", 0)} comments</div>'
            f'<div style="font-size:12px;color:#555">Labels: {html.escape(labels)}</div>'
            f'<div style="font-size:12px;color:#06c">Matched: {html.escape(", ".join(sorted(e["kws"])))}</div>'
            f'<div style="font-size:13px;margin-top:6px">{html.escape(body)}</div>'
            '</div>')

out.append('</div>')
open("report.html", "w", encoding="utf-8").write("\n".join(out))
print(f"Wrote report.html with {len(items)} items")
