#!/usr/bin/env python3
"""Generate a GitHub Wrapped SVG card from GitHub's GraphQL and REST APIs."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "azzam528")
TOKEN = os.environ["GITHUB_TOKEN"]
YEAR = int(os.environ.get("WRAPPED_YEAR", datetime.now(timezone.utc).year))
OUT = Path("wrapped/stats.svg")
BG, WHITE, MUTED = "#101010", "#F4F0EA", "#A5A5A5"
LIME, PINK, PURPLE, ORANGE, LAVENDER = "#CDF66A", "#FF6FA5", "#4B10F5", "#FF673D", "#C6B2FF"

def request(url: str, payload: dict | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "github-wrapped-generator",
    })
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read())

def graphql(query: str):
    result = request("https://api.github.com/graphql", {"query": query})
    if "errors" in result:
        raise RuntimeError("GitHub GraphQL error: " + str(result["errors"]))
    return result["data"]

def get_data():
    start, end = f"{YEAR}-01-01T00:00:00Z", f"{YEAR}-12-31T23:59:59Z"
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        name
        login
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount color } }
          }
        }
      }
    }
    """
    data = graphql(query)["user"]
    calendar = data["contributionsCollection"]["contributionCalendar"]
    days = [d for week in calendar["weeks"] for d in week["contributionDays"]]
    # GraphQL may include the adjacent days needed to complete calendar weeks.
    days = [d for d in days if d["date"].startswith(str(YEAR))]
    repos = request(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner&sort=updated")
    stars = sum(repo.get("stargazers_count", 0) for repo in repos)
    language_bytes = Counter()
    for repo in repos:
        if repo.get("fork") or not repo.get("languages_url"):
            continue
        try:
            language_bytes.update(request(repo["languages_url"]))
        except (urllib.error.URLError, RuntimeError):
            continue
    total = calendar["totalContributions"]
    active = [d for d in days if d["contributionCount"] > 0]
    best_month_counts = Counter()
    for d in days:
        best_month_counts[date.fromisoformat(d["date"]).strftime("%B")] += d["contributionCount"]
    best_month = max(best_month_counts, key=best_month_counts.get) if best_month_counts else "—"
    best_day = max(days, key=lambda d: d["contributionCount"]) if days else None
    longest = current = streak = 0
    previous = None
    for d in days:
        day = date.fromisoformat(d["date"])
        if d["contributionCount"]:
            streak = streak + 1 if previous == day - timedelta(days=1) else 1
            longest = max(longest, streak)
        else:
            streak = 0
        previous = day
    # Current streak is measured backward from today, or yesterday if today has no activity.
    by_date = {date.fromisoformat(d["date"]): d["contributionCount"] for d in days}
    cursor = min(date.today(), date(YEAR, 12, 31))
    if by_date.get(cursor, 0) == 0:
        cursor -= timedelta(days=1)
    while by_date.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)
    langs = language_bytes.most_common(4)
    return {
        "name": data.get("name") or USERNAME, "total": total, "longest": longest,
        "current": current, "best_month": best_month,
        "best_day": (date.fromisoformat(best_day["date"]).strftime("%a") if best_day else "—"),
        "stars": stars, "active_days": len(active), "days": days, "langs": langs,
        "lang_total": sum(language_bytes.values()),
    }

def svg_card(data):
    w, h = 1000, 1050
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<rect width="{w}" height="{h}" rx="28" fill="{BG}"/>']
    def rect(x,y,width,height,fill,rx=20):
        out.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{rx}" fill="{fill}"/>')
    def text(x,y,value,size=20,color=WHITE,weight=600,family="Arial, sans-serif"):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="{family}" font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>')
    text(48,62,f"GITHUB WRAPPED  ·  @{USERNAME.upper()}",16,LIME,700,"monospace")
    text(48,155,f"{data['name']}'s",76,WHITE,800)
    text(48,245,str(YEAR),88,LIME,800)
    text(48,330,"Wrapped",76,WHITE,800)
    text(50,375,"Backend · Networking · Cloud & DevOps",22,MUTED,600)
    out.append(f'<circle cx="825" cy="170" r="112" fill="{LIME}"/>')
    out.append(f'<rect x="700" y="270" width="125" height="125" rx="22" fill="{PURPLE}" transform="rotate(-12 762 332)"/>')
    out.append(f'<path d="M820 440 Q850 340 930 380 L960 440 Z" fill="{PINK}"/>')
    # Main metric cards
    rect(48,430,590,185,LIME); rect(660,430,292,185,PINK)
    text(76,470,"CONTRIBUTIONS",15,"#26310C",700,"monospace")
    text(76,555,f"{data['total']:,}",76,"#101010",800)
    text(76,588,f"{data['active_days']} active days",16,"#26310C",600)
    text(688,470,"LONGEST STREAK",15,"#542139",700,"monospace")
    text(688,550,str(data["longest"]),68,"#101010",800)
    text(688,585,"days in a row",16,"#542139",600)
    # Secondary cards
    rect(48,635,285,150,LAVENDER); rect(350,635,285,150,ORANGE); rect(652,635,300,150,PURPLE)
    text(72,674,"BEST MONTH",14,"#30234D",700,"monospace"); text(72,735,data["best_month"],40,"#101010",800)
    text(374,674,"BEST DAY",14,"#542414",700,"monospace"); text(374,735,data["best_day"],40,"#101010",800)
    text(676,674,"STARS",14,"#FFFFFF",700,"monospace"); text(676,735,str(data["stars"]),46,"#FFFFFF",800)
    # Language bars
    text(48,840,"TOP LANGUAGES",16,WHITE,700,"monospace")
    langs = data["langs"] or [("No language data", 1)]
    colors = [LIME, PINK, PURPLE, LAVENDER]
    x, bar_y, bar_w = 48, 860, 904
    total_bytes = max(data["lang_total"], 1)
    for i,(name,count) in enumerate(langs):
        width = max(8, bar_w*count/total_bytes)
        rect(x,bar_y,width,16,colors[i%len(colors)],8)
        x += width
    labels = "  ·  ".join(f"{name} {count/total_bytes*100:.0f}%" for name,count in langs)
    text(48,910,labels[:100],14,MUTED,600)
    text(48,970,f"CURRENT STREAK  {data['current']} DAYS  ·  {YEAR} YEAR IN REVIEW",14,LIME,700,"monospace")
    # Contribution heatmap
    text(48,1015,"github.com/"+USERNAME,13,MUTED,500,"monospace")
    out.append("</svg>")
    return "\n".join(out)

def main():
    data = get_data()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(svg_card(data), encoding="utf-8")
    print(f"Generated {OUT} for {USERNAME} ({YEAR}): {data['total']} contributions")

if __name__ == "__main__":
    main()
