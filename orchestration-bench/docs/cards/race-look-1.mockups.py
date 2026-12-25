"""Three looks for the race, as animated SVG mockups of one moment of one 9-step task."""
W, H = 360, 336
COL = [30 + 60 * c for c in range(6)]
NODES = {1: (0, 1), 2: (1, 0), 3: (1, 2), 4: (2, 0), 5: (2, 2), 6: (3, 1), 7: (4, 0), 8: (4, 2), 9: (5, 1)}
EDGES = [(1, 2), (1, 3), (2, 4), (3, 5), (4, 6), (5, 6), (6, 7), (6, 8), (7, 9), (8, 9)]
LANES = [38, 136, 234]                                    # top of each lane; a lane is 94 high

def xy(n, top): c, r = NODES[n]; return COL[c], top + 34 + 17 * r
def move(a, b, dur, begin=0):                             # go along the edge, rest, start again
    return (f'<animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" calcMode="linear" '
            f'keyPoints="0;1;1" keyTimes="0;.62;1" path="M{a[0]} {a[1]}L{b[0]} {b[1]}"/>')
def grow(a, b, dur, begin=0, **k):                        # the edge fills in as the agent works along it
    L = ((a[0]-b[0])**2 + (a[1]-b[1])**2) ** .5
    at = " ".join(f'{x.replace("_","-")}="{v}"' for x, v in k.items())
    return (f'<path d="M{a[0]} {a[1]}L{b[0]} {b[1]}" fill="none" stroke-dasharray="{L:.1f}" {at}>'
            f'<animate attributeName="stroke-dashoffset" dur="{dur}s" begin="{begin}s" repeatCount="indefinite" '
            f'values="{L:.1f};0;0" keyTimes="0;.62;1"/></path>')

SCENE = [  # name, done nodes, edges being worked, status, dollars left, share left
    ("Single agent", {1, 2, 3, 4}, [(3, 5)], "4 of 9 steps", "0.23", .46),
    ("Manager + workers", {1, 2, 3, 4, 5, 6}, [(6, 7), (6, 8)], "6 of 9 steps", "0.14", .28),
    ("Three separate tries", None, [], "best try 5 of 9", "0.00", 0),
]
TRIES = [(3, True), (5, False), (2, False)]               # steps done, ended on a wrong answer

def night():
    team = ["#5ad1ff", "#ffb347", "#ff6fae"]; bg, ink, dim, line = "#070b16", "#e8eefc", "#7d8aa8", "#243049"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Look A, night circuit: three teams on a dark screen with glowing lines" style="display:block;width:100%;border-radius:10px;font-family:\'Chakra Petch\',ui-monospace,monospace">',
         '<defs><filter id="ng" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="2.6"/></filter>'
         '<filter id="ng2" x="-150%" y="-150%" width="400%" height="400%"><feGaussianBlur stdDeviation="5"/></filter>'
         f'<pattern id="nd" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".6" fill="#16203a"/></pattern></defs>',
         f'<rect width="{W}" height="{H}" fill="{bg}"/><rect width="{W}" height="{H}" fill="url(#nd)"/>',
         f'<text x="14" y="22" fill="{ink}" font-size="11" font-weight="600" letter-spacing="1.5">9-STEP TASK · $0.50 EACH</text>',
         f'<text x="{W-14}" y="22" fill="{dim}" font-size="10" text-anchor="end" letter-spacing="1">SIMULATED · 0:41</text>']
    for i, (name, done, busy, status, left, share) in enumerate(SCENE):
        t, c = LANES[i], team[i]; dead = share == 0
        o.append(f'<g opacity="{.55 if dead else 1}"><line x1="14" x2="{W-14}" y1="{t}" y2="{t}" stroke="{line}"/>')
        o.append(f'<text x="14" y="{t+17}" fill="{c}" font-size="11" font-weight="600" letter-spacing="1.2">{name.upper()}</text>'
                 f'<text x="{W-14}" y="{t+17}" fill="{ink}" font-size="10.5" text-anchor="end">{status}</text>')
        if done is not None:
            for a, b in EDGES:
                on = a in done and b in done
                A, B = xy(a, t), xy(b, t)
                if on: o.append(f'<path d="M{A[0]} {A[1]}L{B[0]} {B[1]}" stroke="{c}" stroke-width="3" opacity=".45" filter="url(#ng)"/>')
                o.append(f'<path d="M{A[0]} {A[1]}L{B[0]} {B[1]}" stroke="{c if on else line}" stroke-width="{1.6 if on else 1.2}"/>')
            for k, (a, b) in enumerate(busy):
                o.append(grow(xy(a, t), xy(b, t), 2.4, k * .5, stroke=c, stroke_width=1.8))
            for n in NODES:
                x, y = xy(n, t)
                if n in done: o.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{c}" opacity=".5" filter="url(#ng)"/><circle cx="{x}" cy="{y}" r="4" fill="{c}"/>')
                else: o.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{bg}" stroke="{dim}" stroke-width="1.2"/>')
            for k, (a, b) in enumerate(busy):
                m = move(xy(a, t), xy(b, t), 2.4, k * .5)
                o.append(f'<circle r="9" fill="{c}" opacity=".8" filter="url(#ng2)">{m}</circle><circle r="3.2" fill="#fff">{m}</circle>')
            if i == 1:
                x, y = xy(6, t)
                o.append(f'<circle cx="{x}" cy="{y}" r="8" fill="none" stroke="#fff" stroke-width="1"><animate attributeName="r" values="6;12;6" dur="2.4s" repeatCount="indefinite"/><animate attributeName="opacity" values=".9;0;.9" dur="2.4s" repeatCount="indefinite"/></circle>')
        else:
            for r, (n, wrong) in enumerate(TRIES):
                y = t + 34 + 17 * r
                o.append(f'<line x1="30" x2="330" y1="{y}" y2="{y}" stroke="{line}" stroke-width="1.2"/><line x1="30" x2="{30+37.5*(n-1)}" y1="{y}" y2="{y}" stroke="{c}" stroke-width="1.6"/>')
                for s in range(9):
                    x = 30 + 37.5 * s
                    o.append(f'<circle cx="{x}" cy="{y}" r="3.4" fill="{c if s < n else bg}" stroke="{c if s < n else dim}" stroke-width="1.1"/>')
                if wrong: o.append(f'<text x="{30+37.5*n}" y="{y+3.6}" fill="#ff5c5c" font-size="13" text-anchor="middle" font-weight="700">×</text>')
        y = t + 82; w = (W - 28 - 96) * share
        o.append(f'<rect x="14" y="{y}" width="{W-28-96}" height="3" rx="1.5" fill="{line}"/>')
        if not dead:
            o.append(f'<rect x="14" y="{y}" width="{w:.0f}" height="3" rx="1.5" fill="{c}"><animate attributeName="width" values="{w:.0f};{w-7:.0f}" dur="6s" repeatCount="indefinite"/></rect>'
                     f'<circle cy="{y+1.5}" r="5" fill="#fff" opacity=".9" filter="url(#ng)"><animate attributeName="cx" values="{14+w:.0f};{7+w:.0f}" dur="6s" repeatCount="indefinite"/><animate attributeName="opacity" values="1;.4;1" dur=".5s" repeatCount="indefinite"/></circle>')
        o.append(f'<text x="{W-14}" y="{y+5}" fill="{"#ff5c5c" if dead else ink}" font-size="10.5" text-anchor="end">{"OUT OF MONEY" if dead else "$"+left+" left"}</text></g>')
    return "".join(o) + "</svg>"

def paper():
    team = ["#1f6fd1", "#c2550a", "#8a3fb8"]; bg, ink, dim, grid, red = "#f6f8f4", "#18202b", "#5c6878", "#d5e2ee", "#d42b2b"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Look B, graph paper: three teams drawn in ink on squared paper" style="display:block;width:100%;border-radius:10px;font-family:Newsreader,Georgia,serif">',
         f'<defs><pattern id="pg" width="12" height="12" patternUnits="userSpaceOnUse"><path d="M12 0H0V12" fill="none" stroke="{grid}" stroke-width=".7"/></pattern></defs>',
         f'<rect width="{W}" height="{H}" fill="{bg}"/><rect width="{W}" height="{H}" fill="url(#pg)"/>',
         f'<text x="14" y="23" fill="{ink}" font-size="14" font-style="italic">A task of nine steps, $0.50 each</text>',
         f'<text x="{W-14}" y="23" fill="{dim}" font-size="11" text-anchor="end">simulated · 0:41</text>']
    for i, (name, done, busy, status, left, share) in enumerate(SCENE):
        t, c = LANES[i], team[i]; dead = share == 0
        o.append(f'<line x1="14" x2="{W-14}" y1="{t}" y2="{t}" stroke="{ink}" stroke-width=".8"/>')
        o.append(f'<text x="14" y="{t+18}" fill="{ink}" font-size="13.5" font-weight="600">{name}</text>'
                 f'<text x="{W-14}" y="{t+18}" fill="{dim}" font-size="12" font-style="italic" text-anchor="end">{status}</text>')
        tick = lambda x, y: f'<path d="M{x-3.4} {y}l2.6 3 4.6-6.4" fill="none" stroke="{red}" stroke-width="1.5" stroke-linecap="round"/>'
        if done is not None:
            for a, b in EDGES:
                on = a in done and b in done; A, B = xy(a, t), xy(b, t)
                o.append(f'<path d="M{A[0]} {A[1]}L{B[0]} {B[1]}" stroke="{ink if on else dim}" stroke-width="{1.3 if on else .9}" {"" if on else "stroke-dasharray=\"2 3\""}/>')
            for k, (a, b) in enumerate(busy):
                o.append(grow(xy(a, t), xy(b, t), 2.4, k * .5, stroke=c, stroke_width=2.2, stroke_linecap="round"))
            for n in NODES:
                x, y = xy(n, t)
                o.append(f'<rect x="{x-5}" y="{y-5}" width="10" height="10" fill="{bg}" stroke="{ink if n in done else dim}" stroke-width="{1.2 if n in done else .9}"/>')
                if n in done: o.append(tick(x, y))
            for k, (a, b) in enumerate(busy):
                o.append(f'<circle r="4" fill="{c}">{move(xy(a, t), xy(b, t), 2.4, k * .5)}</circle>')
            if i == 1:
                x, y = xy(6, t)
                o.append(f'<text x="{x}" y="{y-9}" fill="{c}" font-size="10.5" font-style="italic" text-anchor="middle">manager</text>')
        else:
            for r, (n, wrong) in enumerate(TRIES):
                y = t + 34 + 17 * r
                o.append(f'<line x1="30" x2="330" y1="{y}" y2="{y}" stroke="{dim}" stroke-width=".9" stroke-dasharray="2 3"/><line x1="30" x2="{30+37.5*(n-1)}" y1="{y}" y2="{y}" stroke="{ink}" stroke-width="1.3"/>')
                for s in range(9):
                    x = 30 + 37.5 * s
                    o.append(f'<rect x="{x-4}" y="{y-4}" width="8" height="8" fill="{bg}" stroke="{ink if s < n else dim}" stroke-width="{1.1 if s < n else .9}"/>')
                    if s < n: o.append(f'<path d="M{x-2.6} {y}l2 2.3 3.4-4.8" fill="none" stroke="{red}" stroke-width="1.2" stroke-linecap="round"/>')
                if wrong: o.append(f'<path d="M{30+37.5*n-3} {y-3}l6 6m0-6l-6 6" stroke="{red}" stroke-width="1.4"/><text x="{30+37.5*n+7}" y="{y-7}" fill="{red}" font-size="10.5" font-style="italic">wrong answer</text>')
        y = t + 84
        o.append(f'<text x="14" y="{y+3}" fill="{dim}" font-size="11.5" font-family="\'IBM Plex Mono\',ui-monospace,monospace">$0.50 − {0.5-float(left):.2f} =</text>'
                 f'<text x="112" y="{y+3}" fill="{red if dead else ink}" font-size="12" font-weight="600" font-family="\'IBM Plex Mono\',ui-monospace,monospace">{left}{"  out of money" if dead else " left"}</text>')
        if not dead: o.append(f'<rect x="{W-14-110}" y="{y-4}" width="110" height="6" fill="none" stroke="{ink}" stroke-width=".8"/><rect x="{W-14-110}" y="{y-4}" width="{110*share:.0f}" height="6" fill="{c}" opacity=".85"><animate attributeName="width" values="{110*share:.0f};{110*share-5:.0f}" dur="6s" repeatCount="indefinite"/></rect>')
    return "".join(o) + "</svg>"

def board():
    band = ["#1746d1", "#f25c2a", "#f2b705"]; fg = ["#fff", "#fff", "#1b1400"]; dark = "#14110f"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Look C, game board: three teams as bold colour bands with chunky tiles" style="display:block;width:100%;border-radius:10px;font-family:\'Bricolage Grotesque\',system-ui,sans-serif">',
         f'<rect width="{W}" height="{H}" fill="{dark}"/>',
         f'<text x="14" y="25" fill="#fff" font-size="15" font-weight="800">9 steps · $0.50 each</text>',
         f'<rect x="{W-114}" y="9" width="100" height="21" rx="10.5" fill="#fff"/><text x="{W-64}" y="24" fill="{dark}" font-size="11" font-weight="700" text-anchor="middle">simulated 0:41</text>']
    for i, (name, done, busy, status, left, share) in enumerate(SCENE):
        t, c, f = LANES[i], band[i], fg[i]; dead = share == 0
        o.append(f'<rect x="6" y="{t}" width="{W-12}" height="92" rx="12" fill="{c}"/>')
        o.append(f'<text x="18" y="{t+20}" fill="{f}" font-size="14" font-weight="800">{name}</text>'
                 f'<text x="{W-18}" y="{t+20}" fill="{f}" font-size="12.5" font-weight="700" text-anchor="end">{status}</text>')
        if done is not None:
            for a, b in EDGES:
                on = a in done and b in done; A, B = xy(a, t), xy(b, t)
                o.append(f'<path d="M{A[0]} {A[1]}L{B[0]} {B[1]}" stroke="{f}" stroke-width="{4 if on else 2}" stroke-linecap="round" opacity="{1 if on else .4}"/>')
            for k, (a, b) in enumerate(busy):
                o.append(grow(xy(a, t), xy(b, t), 2.4, k * .5, stroke=f, stroke_width=4, stroke_linecap="round"))
            for n in NODES:
                x, y = xy(n, t)
                if n in done: o.append(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="4" fill="{f}"/><path d="M{x-3.4} {y}l2.6 2.8 4.4-5.8" fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>')
                else: o.append(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="4" fill="{c}" stroke="{f}" stroke-width="2" opacity=".75"/>')
            for k, (a, b) in enumerate(busy):
                o.append(f'<g>{move(xy(a, t), xy(b, t), 2.4, k * .5)}<circle r="7.5" fill="{dark}" stroke="{f}" stroke-width="2.5"><animate attributeName="r" values="7.5;9;7.5" dur=".6s" repeatCount="indefinite"/></circle></g>')
        else:
            for r, (n, wrong) in enumerate(TRIES):
                y = t + 32 + 15 * r
                for s in range(9):
                    x = 30 + 37.5 * s
                    o.append(f'<rect x="{x-5.5}" y="{y-5.5}" width="11" height="11" rx="3.5" fill="{f if s < n else c}" stroke="{f}" stroke-width="{0 if s < n else 1.8}" opacity="{1 if s < n else .55}"/>')
                if wrong: o.append(f'<path d="M{30+37.5*n-3.5} {y-3.5}l7 7m0-7l-7 7" stroke="#b3001e" stroke-width="2.6" stroke-linecap="round"/>')
        y = t + 80
        if dead: o.append(f'<rect x="{W-18-112}" y="{y-3}" width="112" height="15" rx="7.5" fill="{dark}"/><text x="{W-18-56}" y="{y+8}" fill="#fff" font-size="11" font-weight="800" text-anchor="middle">OUT OF MONEY</text>')
        else:
            n = round(10 * share)
            for k in range(10):
                pulse = '<animate attributeName="opacity" values="1;.25;1" dur="1.2s" repeatCount="indefinite"/>' if k == n - 1 else ''
                o.append(f'<circle cx="{24+13*k}" cy="{y+1}" r="5" fill="{f if k < n else "none"}" stroke="{f}" stroke-width="1.6" opacity="{1 if k < n else .5}">{pulse}</circle>')
            o.append(f'<text x="{W-18}" y="{y+6}" fill="{f}" font-size="15" font-weight="800" text-anchor="end">${left}</text>')
    return "".join(o) + "</svg>"

LOOKS = [("A", "Night circuit", night), ("B", "Graph paper", paper), ("C", "Game board", board)]
if __name__ == "__main__":
    import sys
    fonts = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,700;12..96,800&family=Chakra+Petch:wght@500;600&family=IBM+Plex+Mono:wght@400;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;1,6..72,400&display=swap">'
    body = fonts + "".join(f'<p style="margin:18px 0 6px;font-weight:600">{k}. {n}</p>{f()}' for k, n, f in LOOKS)
    open("visual.html", "w").write(body)
    open("preview.html", "w").write(f'<!DOCTYPE html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><body style="margin:0;padding:16px;max-width:390px;font:15px system-ui;background:#fff">{body}')
    print(len(body))
