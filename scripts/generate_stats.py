import datetime
import json
import os
import urllib.request

USER = os.environ.get("GITHUB_ACTOR", "Airbench")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = os.environ.get("STATS_OUT", "dist/stats.svg")
FLAGSHIP_REPO = os.environ.get("FLAGSHIP_REPO", "AirNotch")

QUERY = """
query($login: String!, $flagship: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
      }
      totalCommitContributions
    }
    repositories(first: 50, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
    flagship: repository(name: $flagship) {
      latestRelease {
        tagName
      }
      releases {
        totalCount
      }
      stargazerCount
    }
  }
}
"""


def fetch_github_data():
    payload = json.dumps(
        {"query": QUERY, "variables": {"login": USER, "flagship": FLAGSHIP_REPO}}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "Airbench-Stats-Generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_metrics(data):
    user = data["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = int(cal["totalContributions"])

    flagship = user.get("flagship") or {}
    latest_rel = (flagship.get("latestRelease") or {}).get("tagName") or "v2.2.3"
    total_releases = int((flagship.get("releases") or {}).get("totalCount") or 0)

    lang_sizes = {}
    lang_colors = {}
    total_stars = 0
    for repo in user["repositories"]["nodes"]:
        total_stars += int(repo.get("stargazerCount") or 0)
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            size = int(edge["size"])
            color = edge["node"].get("color") or "#00AEEF"
            lang_sizes[name] = lang_sizes.get(name, 0) + size
            lang_colors[name] = color

    total_bytes = sum(lang_sizes.values()) or 1
    top_langs = sorted(lang_sizes.items(), key=lambda kv: kv[1], reverse=True)[:5]
    langs = [
        (name, (sz / total_bytes) * 100.0, lang_colors[name])
        for name, sz in top_langs
    ]
    primary_lang = langs[0][0] if langs else "Rust"

    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    return {
        "total_contribs": total_contribs,
        "latest_rel": latest_rel,
        "total_releases": total_releases,
        "primary_lang": primary_lang,
        "total_stars": total_stars,
        "langs": langs,
        "updated": today_str,
    }


def render_svg(m):
    W, H = 860, 178
    cards = [
        ("CONTRIBUTIONS", f"{m['total_contribs']}", "Past 12 months", "#F8FAFC"),
        ("AIRNOTCH", f"{m['latest_rel']}", "Latest shipped release", "#EAB308"),
        ("RELEASES", f"{m['total_releases']}", "Published versions", "#00AEEF"),
        ("PRIMARY LANG", f"{m['primary_lang']}", "Public codebase focus", "#38BDF8"),
    ]

    card_svg = []
    cw, gap = 191, 16
    start_x = (W - (cw * 4 + gap * 3)) // 2
    for i, (label, val, sub, color) in enumerate(cards):
        x = start_x + i * (cw + gap)
        card_svg.append(
            f'<rect x="{x}" y="22" width="{cw}" height="82" rx="11" fill="#081C36" stroke="#00AEEF" stroke-opacity="0.24" stroke-width="1"/>'
            f'<text x="{x + 14}" y="42" fill="#7DD3FC" font-size="10.5" font-weight="bold" letter-spacing="1.2">{label}</text>'
            f'<text x="{x + 14}" y="74" fill="{color}" font-size="25" font-weight="bold">{val}</text>'
            f'<text x="{x + 14}" y="93" fill="#94A3B8" font-size="10.5">{sub}</text>'
        )

    bar_x, bar_y, bar_w, bar_h = start_x, 122, cw * 4 + gap * 3, 10
    bar_parts = [
        f'<clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/></clipPath>',
        f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="#0D2545"/>',
        '<g clip-path="url(#barClip)">',
    ]
    cx = float(bar_x)
    legend_parts = []
    lx = bar_x
    if m["langs"]:
        for name, pct, col in m["langs"]:
            seg_w = max(5.0, bar_w * (pct / 100.0))
            bar_parts.append(
                f'<rect x="{cx:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>'
            )
            cx += seg_w
            legend_parts.append(
                f'<circle cx="{lx + 5}" cy="151" r="4.2" fill="{col}"/>'
                f'<text x="{lx + 14}" y="155" fill="#E2E8F0" font-size="11.5">{name} {pct:.1f}%</text>'
            )
            lx += max(112, len(name) * 8 + 64)
    else:
        bar_parts.append(
            f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#00AEEF"/>'
        )
    bar_parts.append("</g>")

    updated_txt = f"Auto-updated · {m['updated']}"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Airbench Live GitHub Stats">
  <defs>
    <linearGradient id="sbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#051122"/>
      <stop offset="55%" stop-color="#091D38"/>
      <stop offset="100%" stop-color="#06152B"/>
    </linearGradient>
    <linearGradient id="srim" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00AEEF"/>
      <stop offset="55%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#EAB308"/>
    </linearGradient>
  </defs>
  <style>
    text {{ font-family: 'Cascadia Code', Consolas, 'Segoe UI', monospace; }}
  </style>
  <rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="14" fill="url(#sbg)" stroke="url(#srim)" stroke-width="1.5"/>
  {''.join(card_svg)}
  {''.join(bar_parts)}
  {''.join(legend_parts)}
  <text x="{bar_x + bar_w}" y="155" text-anchor="end" fill="#64748B" font-size="10.5">{updated_txt}</text>
</svg>
"""
    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(
        f"Wrote {OUT_PATH}: contribs={m['total_contribs']}, latest={m['latest_rel']}, releases={m['total_releases']}"
    )


if __name__ == "__main__":
    data = fetch_github_data()
    metrics = compute_metrics(data)
    render_svg(metrics)
