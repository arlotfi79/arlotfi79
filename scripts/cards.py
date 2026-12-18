#!/usr/bin/env python3
"""Generate the profile README cards (language bar + link buttons).

Each card is written twice: <name>.svg for GitHub's dark theme and
<name>-light.svg for the light theme; the README picks one with <picture>.
Standard library only. Reads GH_TOKEN and GH_USER from the environment and
writes SVGs into profile/. Run by .github/workflows/grs.yml.
"""
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

OUT = "profile"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": {"suffix": "", "bg": "#0d1117", "border": "#30363d", "text": "#e6edf3",
             "muted": "#9198a1", "other": "#3d444d", "scholar": "#6ea8fe", "icon": "#9198a1"},
    "light": {"suffix": "-light", "bg": "#ffffff", "border": "#d0d7de", "text": "#1f2328",
              "muted": "#59636e", "other": "#d0d7de", "scholar": "#0969da", "icon": "#59636e"},
}
TOP_N = 8
ALIASES = {"Jupyter Notebook": "Jupyter", "Vim Script": "Vim", "Batchfile": "Batch"}

BUTTONS = [
    # file name, label, approx. label width in px at 13px, icon
    ("btn-scholar", "Google Scholar", 96, "scholar"),
    ("btn-email", "Email", 35, "email"),
    ("btn-linkedin", "LinkedIn", 56, "linkedin"),
]

QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, after: $cursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def graphql(token, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return body["data"]


def fetch_languages(token, login):
    totals, colors, cursor = {}, {}, None
    while True:
        repos = graphql(token, {"login": login, "cursor": cursor})["user"]["repositories"]
        for repo in repos["nodes"]:
            for edge in repo["languages"]["edges"]:
                name = edge["node"]["name"]
                totals[name] = totals.get(name, 0) + edge["size"]
                colors[name] = edge["node"]["color"] or "#8b949e"
        if not repos["pageInfo"]["hasNextPage"]:
            return totals, colors
        cursor = repos["pageInfo"]["endCursor"]


def readable(hex_color, theme):
    """Adjust language colors that would vanish on the background:
    lighten very dark ones on dark (C's #555555), darken very pale ones on light."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if theme == "dark" and lum < 90:
        mix = lambda c: round(c + (255 - c) * 0.45)
    elif theme == "light" and lum > 200:
        mix = lambda c: round(c * 0.7)
    else:
        return hex_color
    return "#{:02x}{:02x}{:02x}".format(mix(r), mix(g), mix(b))


def language_card(totals, colors, theme):
    t = THEMES[theme]
    total = sum(totals.values()) or 1
    top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:TOP_N]
    langs = [(n, s / total * 100, readable(colors[n], theme)) for n, s in top]
    other = 100 - sum(p for _, p, _ in langs)

    width, pad = 495, 24
    bar_w = width - 2 * pad
    rows = (len(langs) + 3) // 4
    height = 88 + rows * 22

    segs, x = [], float(pad)
    parts = [(c, p) for _, p, c in langs] + ([(t["other"], other)] if other >= 0.1 else [])
    gap = 2
    usable = bar_w - gap * (len(parts) - 1)
    for color, pct in parts:
        w = max(usable * pct / 100, 1.5)
        segs.append(f'<rect x="{x:.2f}" y="52" width="{w:.2f}" height="8" fill="{color}"/>')
        x += w + gap

    legend, col_w = [], bar_w / 4
    for i, (name, pct, color) in enumerate(langs):
        name = ALIASES.get(name, name)
        if len(name) > 11:
            name = name[:10] + "\u2026"
        lx = pad + (i % 4) * col_w
        ly = 88 + (i // 4) * 22
        legend.append(
            f'<circle cx="{lx + 4:.2f}" cy="{ly - 4}" r="4" fill="{color}"/>'
            f'<text x="{lx + 13:.2f}" y="{ly}" fill="{t["text"]}">{escape(name)}'
            f'<tspan fill="{t["muted"]}" dx="5">{pct:.1f}%</tspan></text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Most used languages">
<title>Most used languages</title>
<defs><clipPath id="bar"><rect x="{pad}" y="52" width="{bar_w}" height="8" rx="4"/></clipPath></defs>
<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}"/>
<g font-family="{FONT}">
<text x="{pad}" y="36" font-size="13" fill="{t["muted"]}">Languages</text>
<g clip-path="url(#bar)">{"".join(segs)}</g>
<g font-size="12">{"".join(legend)}</g>
</g>
</svg>
'''


def icon_svg(icon, t):
    return {
    "scholar": f'<g fill="none" stroke="{t["scholar"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
               '<path d="M29.5 16.5 22 12.75l-7.5 3.75 7.5 3.75 7.5-3.75Z"/><path d="M17.5 18v3.75c2.25 1.5 6.75 1.5 9 0V18"/></g>',
    "email": f'<g fill="none" stroke="{t["icon"]}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
             '<rect x="15.25" y="12.75" width="13.5" height="10.5" rx="1.5"/><path d="m15.25 14.25 6.75 4.5 6.75-4.5"/></g>',
    "linkedin": '<rect x="14.5" y="10.5" width="15" height="15" rx="3" fill="#0a66c2"/>'
                '<path fill="#ffffff" d="M17.4 15.6h1.9v6h-1.9zM18.35 12.9a1.1 1.1 0 1 1 0 2.2 1.1 1.1 0 0 1 0-2.2zM20.6 15.6h1.8v.82c.27-.5.9-.97 1.86-.97 2 0 2.34 1.3 2.34 3v3.15h-1.9v-2.8c0-.68 0-1.55-.94-1.55-.95 0-1.1.74-1.1 1.5v2.85h-1.9z"/>',
    }[icon]


def button(label, text_w, icon, theme):
    t = THEMES[theme]
    width = 37 + text_w + 15
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="36" viewBox="0 0 {width} 36" role="img" aria-label="{escape(label)}">
<title>{escape(label)}</title>
<rect x="0.5" y="0.5" width="{width - 1}" height="35" rx="17.5" fill="{t["bg"]}" stroke="{t["border"]}"/>
{icon_svg(icon, t)}
<text x="37" y="22.5" font-family="{FONT}" font-size="13" font-weight="500" fill="{t["text"]}" textLength="{text_w}" lengthAdjust="spacing">{escape(label)}</text>
</svg>
'''


def write(name, svg):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    os.makedirs(OUT, exist_ok=True)
    for theme, t in THEMES.items():
        for name, label, text_w, icon in BUTTONS:
            write(f"{name}{t['suffix']}.svg", button(label, text_w, icon, theme))

    token, login = os.environ.get("GH_TOKEN"), os.environ.get("GH_USER")
    if not token or not login:
        sys.exit("GH_TOKEN and GH_USER must be set")
    totals, colors = fetch_languages(token, login)
    if not totals:
        sys.exit("No language data returned; keeping the previous card.")
    for theme, t in THEMES.items():
        write(f"languages{t['suffix']}.svg", language_card(totals, colors, theme))


if __name__ == "__main__":
    main()
