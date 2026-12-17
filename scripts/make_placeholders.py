"""Generates the illustrated SVG placeholders used when a property has no photo.

Run:  python scripts/make_placeholders.py
Creates static/img/<type>-<0|1|2>.svg  (5 property types x 3 colour palettes)
"""
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "static", "img")

# sky-top, sky-bottom, main colour, accent, ground
PALETTES = [
    ("#cfe8ff", "#f6e7c8", "#1f4e79", "#e0a030", "#6aa56a"),
    ("#ffe3d1", "#fdf3e3", "#8a3b2e", "#f0c36a", "#8fb573"),
    ("#d9f0e6", "#eef7f1", "#1f6f5c", "#f2b84b", "#79b27f"),
]


def wrap(pal, body):
    s1, s2, main, acc, gr = pal
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 520" preserveAspectRatio="xMidYMid slice">
<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{s1}"/><stop offset="1" stop-color="{s2}"/></linearGradient></defs>
<rect width="800" height="520" fill="url(#sky)"/>
<circle cx="680" cy="90" r="42" fill="{acc}" opacity=".85"/>
<ellipse cx="150" cy="95" rx="70" ry="20" fill="#fff" opacity=".7"/><ellipse cx="210" cy="82" rx="50" ry="16" fill="#fff" opacity=".7"/>
<rect y="440" width="800" height="80" fill="{gr}"/>
{body}
</svg>"""


def windows(x, y, cols, rows, w, h, gap, pal):
    out = []
    for r in range(rows):
        for c in range(cols):
            lit = (r * 7 + c * 3) % 4 == 0
            fill = pal[3] if lit else "#ffffff"
            op = "1" if lit else ".55"
            out.append(f'<rect x="{x + c * (w + gap)}" y="{y + r * (h + gap)}" width="{w}" height="{h}" rx="3" fill="{fill}" opacity="{op}"/>')
    return "".join(out)


def apartment(p):
    return (f'<rect x="120" y="210" width="130" height="230" fill="{p[2]}" opacity=".6"/>'
            f'<rect x="550" y="170" width="140" height="270" fill="{p[2]}" opacity=".6"/>'
            f'<rect x="260" y="100" width="280" height="340" fill="{p[2]}"/>'
            + windows(282, 124, 4, 6, 40, 34, 14, p)
            + f'<rect x="372" y="396" width="56" height="44" fill="{p[3]}"/>')


def house(p):
    return (f'<rect x="250" y="250" width="300" height="190" fill="#fff8ee"/>'
            f'<polygon points="225,262 400,130 575,262" fill="{p[2]}"/>'
            f'<rect x="470" y="150" width="30" height="60" fill="{p[2]}"/>'
            f'<rect x="375" y="340" width="50" height="100" rx="3" fill="{p[3]}"/>'
            f'<rect x="285" y="295" width="60" height="60" fill="{p[0]}" stroke="{p[2]}" stroke-width="4"/>'
            f'<rect x="455" y="295" width="60" height="60" fill="{p[0]}" stroke="{p[2]}" stroke-width="4"/>')


def villa(p):
    return (f'<rect x="170" y="310" width="460" height="130" fill="#fff8ee"/>'
            f'<rect x="250" y="200" width="300" height="110" fill="#fffdf8"/>'
            f'<rect x="150" y="296" width="500" height="18" fill="{p[2]}"/>'
            f'<rect x="230" y="186" width="340" height="18" fill="{p[2]}"/>'
            f'<rect x="290" y="226" width="80" height="60" fill="{p[0]}" stroke="{p[2]}" stroke-width="4"/>'
            f'<rect x="430" y="226" width="80" height="60" fill="{p[0]}" stroke="{p[2]}" stroke-width="4"/>'
            f'<rect x="200" y="345" width="90" height="70" fill="{p[0]}" stroke="{p[2]}" stroke-width="4"/>'
            f'<rect x="510" y="345" width="90" height="70" fill="{p[0]}" stroke="{p[2]}" stroke-width="4"/>'
            f'<rect x="365" y="350" width="70" height="90" rx="3" fill="{p[3]}"/>'
            f'<rect x="700" y="380" width="14" height="60" fill="#6b4b2a"/><circle cx="707" cy="350" r="52" fill="{p[4]}" stroke="#fff" stroke-opacity=".3" stroke-width="3"/>')


def plot(p):
    posts = "".join(f'<rect x="{120 + i * 80}" y="360" width="10" height="80" fill="#8a6a45"/>' for i in range(9))
    return (f'<polygon points="0,440 800,440 800,520 0,520" fill="{p[4]}"/>'
            f'<polygon points="60,520 740,520 640,440 160,440" fill="#fff" opacity=".18"/>'
            + posts +
            '<rect x="110" y="385" width="610" height="8" fill="#8a6a45"/>'
            f'<rect x="395" y="250" width="10" height="190" fill="#6b4b2a"/>'
            f'<rect x="320" y="200" width="160" height="70" rx="6" fill="{p[3]}"/>'
            f'<text x="400" y="244" font-family="Arial,sans-serif" font-size="26" font-weight="700" fill="{p[2]}" text-anchor="middle">FOR SALE</text>')


def commercial(p):
    bands = "".join(f'<rect x="300" y="{110 + i * 42}" width="200" height="26" fill="#fff" opacity="{.35 if i % 2 else .6}"/>' for i in range(8))
    return (f'<rect x="170" y="250" width="120" height="190" fill="{p[2]}" opacity=".65"/>'
            f'<rect x="510" y="200" width="140" height="240" fill="{p[2]}" opacity=".65"/>'
            f'<rect x="290" y="80" width="220" height="360" fill="{p[2]}"/>' + bands +
            f'<rect x="375" y="396" width="50" height="44" fill="{p[3]}"/>')


BUILDERS = {"apartment": apartment, "house": house, "villa": villa, "plot": plot, "commercial": commercial}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, fn in BUILDERS.items():
        for i, pal in enumerate(PALETTES):
            with open(os.path.join(OUT, f"{name}-{i}.svg"), "w", encoding="utf-8") as f:
                f.write(wrap(pal, fn(pal)))
    print("Generated", len(BUILDERS) * len(PALETTES), "placeholder images")
