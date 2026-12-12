#!/usr/bin/env python3
"""Builds the animated SVG assets for the GitHub profile README.

    python3 scripts/build.py static   # header, highlights, cards, stack, footer
    python3 scripts/build.py stats    # live GitHub stats (needs GITHUB_TOKEN)

Fonts are subset per SVG and embedded as WOFF so the artwork renders the
same everywhere (GitHub serves README images without external fonts).
"""
import base64, io, json, os, re, sys, urllib.request
from datetime import datetime, timezone
from html import escape
from fontTools.ttLib import TTFont
from fontTools import subset as ftsubset

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, 'scripts', 'fonts')
ICONS = os.path.join(ROOT, 'scripts', 'icons')
OUT = os.path.join(ROOT, 'assets')
USER = 'jafarov007'

# Palette (same tokens as jafarov007.github.io)
BG, BG2, SURF, SURF2 = '#0A0D12', '#0E1218', '#11161E', '#161C26'
TEXT, TEXT2, TEXT3 = '#E8EDF4', '#A8B3C2', '#7E8999'
CYAN, CYAN2, ROSE, EMER, AMBER, SKY = '#22D3EE', '#67E8F9', '#FB7185', '#34D399', '#FBBF24', '#38BDF8'
BORDER = 'rgba(148,163,184,0.16)'

FAMILY = {  # (css family, weight) -> file
    ('Inter', 400): 'Inter-Regular.woff', ('Inter', 500): 'Inter-Medium.woff',
    ('Inter', 600): 'Inter-SemiBold.woff', ('Inter', 700): 'Inter-Bold.woff',
    ('JBM', 400): 'JetBrainsMono-Regular.woff', ('JBM', 500): 'JetBrainsMono-Medium.woff',
    ('JBM', 600): 'JetBrainsMono-SemiBold.woff', ('JBM', 700): 'JetBrainsMono-Bold.woff',
}


def fname(fam, wt):
    return {'Inter': 'I', 'JBM': 'M'}.get(fam, fam) + str(wt)
_font_cache = {}


def font(fam, wt):
    key = (fam, wt)
    if key not in _font_cache:
        _font_cache[key] = TTFont(os.path.join(FONTS, FAMILY[key]))
    return _font_cache[key]


def measure(text, fam='Inter', wt=400, size=16, ls=0.0):
    f = font(fam, wt)
    cmap, hmtx, upm = f.getBestCmap(), f['hmtx'], f['head'].unitsPerEm
    w = 0
    for ch in text:
        g = cmap.get(ord(ch))
        w += hmtx[g][0] if g else upm * 0.55
    return w * size / upm + ls * max(len(text) - 1, 0)


def wrap(text, width, **kw):
    lines, cur = [], ''
    for word in text.split():
        trial = (cur + ' ' + word).strip()
        if cur and measure(trial, **kw) > width:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


class Svg:
    """Collects markup and the glyphs used per font, then embeds subset fonts."""

    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.defs, self.body, self.css = [], [], []
        self.used = {}

    def t(self, x, y, text, fam='Inter', wt=400, size=16, fill=TEXT, anchor=None,
          ls=None, cls=None, extra='', raw=False):
        self.used.setdefault((fam, wt), set()).update(text)
        a = f' text-anchor="{anchor}"' if anchor else ''
        l = f' letter-spacing="{ls}"' if ls is not None else ''
        c = f' class="{cls}"' if cls else ''
        body = text if raw else escape(text)
        return (f'<text x="{x:g}" y="{y:g}" font-family="{fname(fam, wt)}" '
                f'font-size="{size}" fill="{fill}"{a}{l}{c} {extra}>{body}</text>')

    def use_chars(self, fam, wt, chars):
        self.used.setdefault((fam, wt), set()).update(chars)

    def font_css(self):
        out = []
        for (fam, wt), chars in sorted(self.used.items()):
            opts = ftsubset.Options()
            opts.flavor = 'woff'
            opts.layout_features = ['kern', 'tnum']
            opts.name_IDs = []
            opts.notdef_outline = True
            f = TTFont(os.path.join(FONTS, FAMILY[(fam, wt)]))
            sub = ftsubset.Subsetter(opts)
            sub.populate(text=''.join(chars) + ' ')
            sub.subset(f)
            buf = io.BytesIO()
            f.flavor = 'woff'
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            name = fname(fam, wt)
            out.append(f"@font-face{{font-family:'{name}';src:url(data:font/woff;base64,{b64}) format('woff');}}")
        return '\n'.join(out)

    def render(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" '
                f'aria-label="{escape(self.title)}">\n<title>{escape(self.title)}</title>\n'
                f'<style>\n{self.font_css()}\n' + '\n'.join(self.css) +
                '\n@media (prefers-reduced-motion: reduce){*{animation:none!important}}\n</style>\n'
                f'<defs>\n' + '\n'.join(self.defs) + '\n</defs>\n' + '\n'.join(self.body) + '\n</svg>\n')

    def save(self, name):
        path = os.path.join(OUT, name)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(self.render())
        print(f'  {name:26s} {os.path.getsize(path) / 1024:6.1f} KB')


# --------------------------------------------------------------------------- icons
ICON_PATHS = {  # 24x24 stroke icons
    'swap': 'M7 7h13l-4-4M17 17H4l4 4',
    'doc': 'M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M9 13h6M9 17h6',
    'nodes': 'M12 5a2 2 0 1 0 0-.01M5 18a2 2 0 1 0 0-.01M19 18a2 2 0 1 0 0-.01M11 7l-5 9M13 7l5 9M7 18h10',
    'shield': 'M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6zM9 12l2 2 4-4',
    'term': 'M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM7 10l3 2-3 2M12 15h5',
    'graph': 'M4 19V5M4 19h16M8 15l4-5 3 3 5-6',
}


def icon(kind, x, y, color, size=24, sw=1.8):
    s = size / 24
    return (f'<path d="{ICON_PATHS[kind]}" transform="translate({x} {y}) scale({s:g})" fill="none" '
            f'stroke="{color}" stroke-width="{sw / s:g}" stroke-linecap="round" stroke-linejoin="round"/>')


def hex_rgba(h, a):
    h = h.lstrip('#')
    return f'rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})'


# --------------------------------------------------------------------------- header
CODE_A = """fn verify(path: &Path) -> Verdict {
    let ast = parse(path)?;
    let slice = taint::slice(&ast, sinks());
    let proof = solver.check(&slice);
    model.explain(&slice, proof)
}
impl Detector for Agent {
    async fn on_event(&self, ev: Event) {
        if self.rules.matches(&ev) {
            self.tx.send(Alert::from(ev)).await;
        }
    }
}
let tls = Acceptor::mitm(&ca, host)?;
while let Some(req) = stream.next().await {
    intruder.fuzz(req, Mode::ClusterBomb);
}""".split('\n')
CODE_B = """class VulnGNN(nn.Module):
    def forward(self, g, tokens):
        h = self.graphormer(g)
        t = self.codebert(tokens)
        z = torch.cat([h, t], dim=-1)
        return self.head(z), self.attn
def explain(model, sample):
    heat = model.attention_map(sample)
    return EvidenceGraph(heat).top(k=8)
for epoch in range(EPOCHS):
    loss = criterion(model(batch), y)
    loss.backward(); opt.step()
msf> use exploit/multi/http/flowise
msf> set RHOSTS target.lab
msf> run
[*] Session 1 opened""".split('\n')


def header():
    W, H = 1200, 420
    s = Svg(W, H, 'Abdul Jafarov — AI & Cyber Security Researcher')
    s.defs += [
        f'<clipPath id="card"><rect width="{W}" height="{H}" rx="20"/></clipPath>',
        f'<radialGradient id="b1"><stop offset="0" stop-color="{CYAN}" stop-opacity=".30"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></radialGradient>',
        f'<radialGradient id="b2"><stop offset="0" stop-color="{SKY}" stop-opacity=".22"/><stop offset="1" stop-color="{SKY}" stop-opacity="0"/></radialGradient>',
        f'<radialGradient id="b3"><stop offset="0" stop-color="{ROSE}" stop-opacity=".16"/><stop offset="1" stop-color="{ROSE}" stop-opacity="0"/></radialGradient>',
        f'<linearGradient id="name" x1="0" x2="1"><stop offset="0" stop-color="{CYAN2}"/><stop offset="1" stop-color="{SKY}"/></linearGradient>',
        f'<linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0"/><stop offset=".5" stop-color="{CYAN}"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient>',
        '<linearGradient id="fadeV" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        '<stop offset=".25" stop-color="#fff"/><stop offset=".75" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>',
        f'<linearGradient id="leftShade" x1="0" x2="1"><stop offset="0" stop-color="{BG}" stop-opacity=".7"/><stop offset=".55" stop-color="{BG}" stop-opacity="0"/></linearGradient>',
        f'<mask id="codeMask"><rect width="{W}" height="{H}" fill="url(#fadeV)"/></mask>',
        f'<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{TEXT3}" opacity=".22"/></pattern>',
        '<radialGradient id="dotFade" cx=".7" cy=".4" r=".7"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>',
        f'<mask id="dotMask"><rect width="{W}" height="{H}" fill="url(#dotFade)"/></mask>',
        GLOW,
    ]
    s.css += [
        '@keyframes drift1{0%,100%{transform:translate(0,0)}50%{transform:translate(90px,40px)}}',
        '@keyframes drift2{0%,100%{transform:translate(0,0)}50%{transform:translate(-110px,30px)}}',
        '@keyframes drift3{0%,100%{transform:translate(0,0)}50%{transform:translate(60px,-50px)}}',
        '.a1{animation:drift1 16s ease-in-out infinite}.a2{animation:drift2 19s ease-in-out infinite}.a3{animation:drift3 23s ease-in-out infinite}',
        '@keyframes up{from{transform:translateY(0)}to{transform:translateY(-50%)}}',
        '.codeA{animation:up 60s linear infinite}.codeB{animation:up 75s linear infinite}',
        '@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}',
        '.r{opacity:0;animation:rise .9s cubic-bezier(.22,1,.36,1) forwards}',
        '@keyframes ln{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}',
        '.l{opacity:0;animation:ln .5s ease-out forwards}',
        '@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1.05s step-end infinite}',
        '@keyframes sweep{from{transform:translateX(-700px)}to{transform:translateX(1300px)}}.sweep{animation:sweep 7s ease-in-out infinite}',
        '@keyframes fl{0%,100%{transform:translate(0,0)}50%{transform:translate(-6px,5px)}}.float{animation:rise .9s cubic-bezier(.22,1,.36,1) .3s forwards,fl 9s ease-in-out 1.2s infinite}',
    ]
    b = s.body
    b.append('<g clip-path="url(#card)">')
    b.append(f'<rect width="{W}" height="{H}" fill="{BG}"/>')
    b.append(f'<rect width="{W}" height="{H}" fill="url(#dots)" mask="url(#dotMask)"/>')
    b.append(f'<ellipse class="a1" cx="260" cy="60" rx="460" ry="260" fill="url(#b1)"/>')
    b.append(f'<ellipse class="a2" cx="980" cy="380" rx="480" ry="280" fill="url(#b2)"/>')
    b.append(f'<ellipse class="a3" cx="700" cy="40" rx="360" ry="220" fill="url(#b3)"/>')

    # scrolling code background (two copies stacked for a seamless loop)
    def code_col(lines, x, cls, op):
        g = [f'<g mask="url(#codeMask)" opacity="{op}"><g class="{cls}">']
        lh = 21
        for rep in range(2):
            for i, ln in enumerate(lines * 2):
                y = 24 + (rep * len(lines) * 2 + i) * lh
                if ln.strip():
                    g.append(s.t(x, y, ln, 'JBM', 400, 12.5, TEXT2, extra='xml:space="preserve"'))
        g.append('</g></g>')
        return '\n'.join(g)
    b.append(code_col(CODE_A, 470, 'codeA', .16))
    b.append(code_col(CODE_B, 40, 'codeB', .10))
    b.append(f'<rect width="{W}" height="{H}" fill="{BG}" opacity=".30"/>')
    b.append(f'<rect width="{W}" height="{H}" fill="url(#leftShade)"/>')

    # ---- left column
    X = 64
    b.append(f'<g class="r" style="animation-delay:.1s">'
             + s.t(X - 3, 150, 'Abdul Jafarov', 'Inter', 700, 66, TEXT, ls=-1.8) + '</g>')

    # typing line (SMIL, exact monospace widths)
    phrases = ['AI & Cyber Security Researcher', 'PhD Student · Computer Engineering',
               'Explainable AI for Vulnerability Detection', 'Rust · Python · Offensive Security']
    size, cw = 21, 21 * 0.6
    tx = X + 2 * cw
    ty = 200
    t_type, t_hold, t_del, t_gap = 0.055, 2.1, 0.022, 0.35
    timeline, cur = [], 0.0
    for p in phrases:
        n = len(p)
        timeline.append((cur, n))
        cur += n * t_type + t_hold + n * t_del + t_gap
    total = cur
    b.append(f'<g class="r" style="animation-delay:.25s">' + s.t(X, ty, '❯', 'JBM', 600, size, CYAN))
    caret_vals = []
    for idx, (start, n) in enumerate(timeline):
        p = phrases[idx]
        vals, times = ['0'], ['0']
        for k in range(1, n + 1):
            times.append(f'{(start + k * t_type) / total:.5f}')
            vals.append(f'{k * cw:.2f}')
        hold_end = start + n * t_type + t_hold
        for k in range(n - 1, -1, -1):
            times.append(f'{(hold_end + (n - k) * t_del) / total:.5f}')
            vals.append(f'{k * cw:.2f}')
        if start > 0:
            times.insert(1, f'{start / total:.5f}')
            vals.insert(1, '0')
        caret_vals += [(float(t), float(v)) for t, v in zip(times, vals)]
        s.defs.append(f'<clipPath id="ty{idx}"><rect x="{tx - 1}" y="{ty - 22}" height="30" width="0">'
                      f'<animate attributeName="width" dur="{total:.3f}s" repeatCount="indefinite" calcMode="discrete" '
                      f'values="{";".join(vals)}" keyTimes="{";".join(times)}"/></rect></clipPath>')
        b.append(f'<g clip-path="url(#ty{idx})">' + s.t(tx, ty, p, 'JBM', 500, size, TEXT) + '</g>')
    ct, cv, seen = [], [], set()
    for t, v in sorted(set(caret_vals)):
        if t in seen:
            continue
        seen.add(t)
        ct.append(f'{t:.5f}')
        cv.append(f'{tx + v + 2:.2f}')
    b.append(f'<rect x="{tx}" y="{ty - 18}" width="10" height="22" rx="1.5" fill="{CYAN}" class="blink">'
             f'<animate attributeName="x" dur="{total:.3f}s" repeatCount="indefinite" calcMode="discrete" '
             f'values="{";".join(cv)}" keyTimes="{";".join(ct)}"/></rect></g>')

    desc = ['Explainable deep learning for software vulnerability detection,',
            'exploit engineering and high-performance security tooling in Rust.']
    b.append('<g class="r" style="animation-delay:.4s">' +
             ''.join(s.t(X, 250 + i * 26, d, 'Inter', 400, 16.5, TEXT2) for i, d in enumerate(desc)) + '</g>')
    facts = [('PhD', 'Düzce University'), ('HTB', 'top 0.04%'), ('MSF', 'PR #21616')]
    fx = X
    g = ['<g class="r" style="animation-delay:.55s">', f'<line x1="{X}" y1="314" x2="{X + 520}" y2="314" stroke="{BORDER}"/>']
    for i, (k, v) in enumerate(facts):
        g.append(s.t(fx, 346, k, 'JBM', 600, 12.5, CYAN, ls=1))
        kw = measure(k, 'JBM', 600, 12.5, 1) + 10
        g.append(s.t(fx + kw, 346, v, 'Inter', 500, 14.5, TEXT))
        fx += kw + measure(v, 'Inter', 500, 14.5) + 34
    g.append('</g>')
    b.append(''.join(g))

    # ---- right column: a live code property graph with a taint path
    N = {'src': (770, 96, 'recv(fd, buf)'), 'a': (905, 58, None), 'hdr': (1015, 112, 'parse(buf)'),
         'b': (1135, 70, None), 'len': (850, 190, 'len = hdr.size'), 'c': (1110, 196, None),
         'chk': (1000, 262, 'if (len > 0)'), 'd': (735, 262, None), 'off': (1140, 300, None),
         'p': (830, 330, 'p = buf + off'), 'sink': (1010, 362, 'memcpy(dst, p, len)'), 'e': (700, 370, None)}
    E = [('src', 'a'), ('a', 'hdr'), ('hdr', 'b'), ('src', 'len'), ('hdr', 'len'), ('hdr', 'c'), ('c', 'off'),
         ('len', 'chk'), ('chk', 'sink'), ('len', 'd'), ('d', 'p'), ('p', 'sink'), ('off', 'sink'),
         ('b', 'c'), ('e', 'p'), ('chk', 'c'), ('src', 'hdr')]
    path = ['src', 'hdr', 'len', 'chk', 'sink']
    P, TRAVEL = 9.0, 0.42
    g = ['<g class="r float" style="animation-delay:.3s">']
    for u, v in E:
        g.append(f'<line x1="{N[u][0]}" y1="{N[u][1]}" x2="{N[v][0]}" y2="{N[v][1]}" stroke="{TEXT3}" stroke-opacity=".32"/>')
    pts = [N[k][:2] for k in path]
    seg = [((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** .5 for i in range(len(pts) - 1)]
    cum = [0]
    for l in seg:
        cum.append(cum[-1] + l)
    d = 'M' + ' L'.join(f'{x} {y}' for x, y in pts)
    s.defs.append(f'<linearGradient id="taint" gradientUnits="userSpaceOnUse" x1="{pts[0][0]}" y1="{pts[0][1]}" x2="{pts[-1][0]}" y2="{pts[-1][1]}">'
                  f'<stop offset="0" stop-color="{CYAN}"/><stop offset="1" stop-color="{ROSE}"/></linearGradient>')
    g.append(f'<path d="{d}" fill="none" stroke="url(#taint)" stroke-width="2.2" pathLength="1" stroke-dasharray="1" filter="url(#glow)">'
             f'<animate attributeName="stroke-dashoffset" values="1;0;0;0" keyTimes="0;{TRAVEL};.9;1" dur="{P}s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.86;.94;1" dur="{P}s" repeatCount="indefinite"/></path>')
    for k, (x, y, label) in N.items():
        if label:
            w = measure(label, 'JBM', 500, 11.5) + 20
            on = k in path
            stroke = BORDER
            anim = ''
            if on:
                t = max(TRAVEL * cum[path.index(k)] / cum[-1], 0.004)
                col = ROSE if k == 'sink' else CYAN
                anim = (f'<animate attributeName="stroke" values="{TEXT3};{TEXT3};{col};{col};{TEXT3}" '
                        f'keyTimes="0;{t:.3f};{t + .01:.3f};.9;1" dur="{P}s" repeatCount="indefinite"/>')
            g.append(f'<rect x="{x - w / 2:.1f}" y="{y - 14}" width="{w:.1f}" height="28" rx="8" fill="{SURF}" stroke="{TEXT3}" stroke-opacity=".6">{anim}</rect>')
            g.append(s.t(x, y + 4, label, 'JBM', 500, 11.5, TEXT2, anchor='middle'))
        else:
            g.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{SURF2}" stroke="{TEXT3}" stroke-opacity=".7"/>')
    sx, sy = N['sink'][:2]
    g.append(f'<circle cx="{pts[0][0]}" cy="{pts[0][1]}" r="4" fill="{CYAN2}" filter="url(#glow)">'
             f'<animateMotion dur="{P}s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;{TRAVEL};1" calcMode="linear" '
             f'path="M0 0 ' + ' '.join(f'L{x - pts[0][0]} {y - pts[0][1]}' for x, y in pts[1:]) + '"/>'
             f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.86;.9;1" dur="{P}s" repeatCount="indefinite"/></circle>')
    g.append(f'<circle cx="{sx}" cy="{sy}" r="10" fill="none" stroke="{ROSE}" stroke-width="1.5" opacity="0">'
             f'<animate attributeName="r" values="10;10;46;46" keyTimes="0;{TRAVEL};{TRAVEL + .2};1" dur="{P}s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values="0;0;.9;0;0" keyTimes="0;{TRAVEL};{TRAVEL + .01};{TRAVEL + .2};1" dur="{P}s" repeatCount="indefinite"/></circle>')
    g.append(f'<g opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="0;{TRAVEL + .03};{TRAVEL + .06};.86;.9;1" dur="{P}s" repeatCount="indefinite"/>'
             + s.t(sx + 92, sy + 4, 'CWE-787', 'JBM', 700, 11.5, ROSE) + '</g>')
    g.append('</g>')
    b.append(''.join(g))
    b.append('</g>')
    b.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="19.5" fill="none" stroke="{BORDER}"/>')
    s.save('header.svg')


GLOW = ('<filter id="glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="2.6" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')


def dot(x1, y1, x2, y2, col, dur, begin=0.0, r=3.2):
    """A glowing dot travelling along a straight line, forever."""
    return (f'<circle r="{r}" fill="{col}" filter="url(#glow)" opacity="0">'
            f'<animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" path="M{x1} {y1} L{x2} {y2}"/>'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.12;.85;1" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/></circle>')


def ring(x, y, col, dur, begin=0.0, r0=6, r1=34, sw=1.4):
    return (f'<circle cx="{x}" cy="{y}" r="{r0}" fill="none" stroke="{col}" stroke-width="{sw}" opacity="0">'
            f'<animate attributeName="r" values="{r0};{r1}" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values=".9;0" dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/></circle>')


# --------------------------------------------------------------------------- highlights
def highlights():
    W, H = 1200, 170
    s = Svg(W, H, 'Highlights — HTB top 0.04%, Metasploit module #21616, two papers, ICPC NERC 2020')
    s.defs.append(GLOW)
    s.css += ['@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}',
              '.r{opacity:0;animation:rise .8s cubic-bezier(.22,1,.36,1) forwards}',
              '@keyframes drawl{to{stroke-dashoffset:0}}.dw{stroke-dasharray:1;stroke-dashoffset:1;animation:drawl 1.6s ease-out .4s forwards}',
              '@keyframes bob{0%,100%{transform:translateY(0) rotate(-3deg)}50%{transform:translateY(-9px) rotate(3deg)}}',
              '.bob{transform-box:fill-box;transform-origin:50% 100%;animation:bob 4.2s ease-in-out infinite}',
              '@keyframes floatA{0%,100%{transform:translateY(0) rotate(-9deg)}50%{transform:translateY(-5px) rotate(-7deg)}}',
              '@keyframes floatB{0%,100%{transform:translateY(-4px) rotate(6deg)}50%{transform:translateY(2px) rotate(8deg)}}',
              '.fa{transform-box:fill-box;transform-origin:center;animation:floatA 5s ease-in-out infinite}',
              '.fb{transform-box:fill-box;transform-origin:center;animation:floatB 5s ease-in-out infinite}']
    b = s.body
    b.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="{SURF}" stroke="{BORDER}"/>')
    seg = W / 4
    items = [('Top 0.04%', 'Hack The Box', 'global ranking', EMER),
             ('#21616', 'Metasploit Framework', 'Flowise RCE exploit module', AMBER),
             ('2 papers', 'Publications', 'GNN & explainable AI', CYAN),
             ('Honorable', 'ICPC NERC 2020', 'Mention · regional finals', ROSE)]
    for i, (big, l1, l2, col) in enumerate(items):
        x = i * seg
        if i:
            b.append(f'<line x1="{x}" y1="26" x2="{x}" y2="{H - 26}" stroke="{BORDER}"/>')
        b.append(f'<g class="r" style="animation-delay:{.1 + i * .12:.2f}s">'
                 + s.t(x + 28, 72, big, 'Inter', 700, 29, TEXT, ls=-0.6)
                 + s.t(x + 28, 102, l1, 'Inter', 600, 13.5, col)
                 + s.t(x + 28, 124, l2, 'Inter', 400, 12.5, TEXT3) + '</g>')
    # HTB: a long-tailed distribution with the marker at the far tail
    x0, base = 192, 128
    pts = []
    import math
    for k in range(0, 41):
        t = k / 40
        pts.append((x0 + t * 92, base - 58 * math.exp(-((t - .28) ** 2) / .03)))
    d = 'M' + ' L'.join(f'{px:.1f} {py:.1f}' for px, py in pts)
    b.append(f'<path d="{d} L{x0 + 92} {base} L{x0} {base}Z" fill="{hex_rgba(EMER, .10)}"/>')
    b.append(f'<path class="dw" pathLength="1" d="{d}" fill="none" stroke="{EMER}" stroke-width="1.6"/>')
    b.append(f'<line x1="{x0}" y1="{base}" x2="{x0 + 96}" y2="{base}" stroke="{TEXT3}" stroke-opacity=".5"/>')
    b.append(f'<line x1="{x0 + 90}" y1="{base}" x2="{x0 + 90}" y2="{base - 40}" stroke="{EMER}" stroke-dasharray="2 3"/>')
    b.append(f'<circle cx="{x0 + 90}" cy="{base - 44}" r="4" fill="{EMER}" filter="url(#glow)"/>' + ring(x0 + 90, base - 44, EMER, 2.4))
    # Metasploit: a feature branch merging back into master
    x0 = seg + 190
    b.append(f'<line x1="{x0}" y1="62" x2="{x0 + 88}" y2="62" stroke="{TEXT3}" stroke-opacity=".6" stroke-width="2"/>')
    br = f'M{x0 + 8} 62 C{x0 + 22} 62 {x0 + 18} 100 {x0 + 34} 100 L{x0 + 54} 100 C{x0 + 70} 100 {x0 + 66} 62 {x0 + 80} 62'
    b.append(f'<path class="dw" pathLength="1" d="{br}" fill="none" stroke="{AMBER}" stroke-width="2"/>')
    for cx_, cy_ in ((x0, 62), (x0 + 30, 62), (x0 + 58, 62), (x0 + 88, 62)):
        b.append(f'<circle cx="{cx_}" cy="{cy_}" r="4.5" fill="{SURF}" stroke="{TEXT3}" stroke-width="1.6"/>')
    for cx_ in (x0 + 34, x0 + 54):
        b.append(f'<circle cx="{cx_}" cy="100" r="4.5" fill="{SURF}" stroke="{AMBER}" stroke-width="1.6"/>')
    b.append(f'<circle r="4.5" fill="{AMBER}" filter="url(#glow)"><animateMotion dur="3.6s" repeatCount="indefinite" path="{br}"/></circle>')
    b.append(f'<circle cx="{x0 + 80}" cy="62" r="6" fill="{AMBER}" filter="url(#glow)"/>' + ring(x0 + 80, 62, AMBER, 3.6, 0, 6, 22))
    # Papers: two floating sheets with a tiny graph figure
    x0 = 2 * seg + 196
    for cls, dx, dy in (('fa', 0, 52), ('fb', 34, 46)):
        sh = [f'<g class="{cls}"><rect x="{x0 + dx}" y="{dy}" width="48" height="64" rx="5" fill="{SURF2}" stroke="{hex_rgba(CYAN, .55)}"/>']
        for j in range(5):
            sh.append(f'<line x1="{x0 + dx + 8}" y1="{dy + 12 + j * 9}" x2="{x0 + dx + (40 if j % 2 else 32)}" y2="{dy + 12 + j * 9}" stroke="{TEXT3}" stroke-opacity=".7"/>')
        if cls == 'fb':
            gx, gy = x0 + dx + 24, dy + 50
            sh.append(f'<path d="M{gx - 12} {gy} L{gx} {gy - 8} L{gx + 12} {gy}" fill="none" stroke="{CYAN}"/>'
                      f'<circle cx="{gx - 12}" cy="{gy}" r="2.6" fill="{CYAN}"/><circle cx="{gx}" cy="{gy - 8}" r="2.6" fill="{CYAN}"/><circle cx="{gx + 12}" cy="{gy}" r="2.6" fill="{CYAN}"/>')
        sh.append('</g>')
        b.append(''.join(sh))
    # ICPC: balloons
    x0 = 3 * seg + 200
    for k, (dx, col, rr, delay) in enumerate(((0, ROSE, 19, 0), (42, AMBER, 15, -1.6))):
        cx_, cy_ = x0 + dx + 20, 66 + k * 8
        b.append(f'<g class="bob" style="animation-delay:{delay}s">'
                 f'<path d="M{cx_} {cy_ + rr * 1.15} q-6 16 2 30 q6 12 -2 26" fill="none" stroke="{TEXT3}" stroke-opacity=".7"/>'
                 f'<ellipse cx="{cx_}" cy="{cy_}" rx="{rr}" ry="{rr * 1.15:.1f}" fill="{col}" opacity=".9"/>'
                 f'<ellipse cx="{cx_ - rr * .35:.1f}" cy="{cy_ - rr * .4:.1f}" rx="{rr * .22:.1f}" ry="{rr * .34:.1f}" fill="#fff" opacity=".35"/>'
                 f'<path d="M{cx_ - 3} {cy_ + rr * 1.15 + 3} l3 -4 l3 4z" fill="{col}"/></g>')
    s.save('highlights.svg')


# --------------------------------------------------------------------------- project cards
# Each card leads with its own animated scene; text stays short underneath.
AW, AH = 600, 190


def art_proxy(s, col):
    o = []
    log = ['GET   /api/v1/users        200', 'POST  /login                302', 'GET   /static/app.js       200',
           'PUT   /api/cart/12         201', 'GET   /admin               403', 'WS    /socket              101',
           'POST  /api/upload          413', 'GET   /api/v1/orders?id=7  200']
    o.append(f'<g opacity=".13"><g class="up">')
    for rep in range(2):
        for i, ln in enumerate(log * 2):
            o.append(s.t(372, 20 + (rep * 16 + i) * 18, ln, 'JBM', 400, 11, TEXT2, extra='xml:space="preserve"'))
    o.append('</g></g>')
    cx, cy = 300, 96
    for x in (92, 508):
        o.append(f'<line x1="{x}" y1="{cy}" x2="{cx}" y2="{cy}" stroke="{TEXT3}" stroke-opacity=".45" stroke-dasharray="4 6" class="dash"/>')
    hexp = ' '.join(f'{cx + 36 * __import__("math").cos(a * 3.14159 / 3 + .5236):.1f},{cy + 36 * __import__("math").sin(a * 3.14159 / 3 + .5236):.1f}' for a in range(6))
    o.append(ring(cx, cy, col, 2.8, 0, 30, 70))
    o.append(f'<polygon points="{hexp}" fill="{hex_rgba(col, .12)}" stroke="{col}" stroke-width="1.8" filter="url(#glow)"/>')
    o.append(s.t(cx, cy + 6, 'AJ', 'Inter', 700, 18, col, anchor='middle'))
    for x, label in ((92, 'client'), (508, 'server')):
        o.append(f'<circle cx="{x}" cy="{cy}" r="20" fill="{SURF2}" stroke="{TEXT3}"/>')
        o.append(s.t(x, cy + 42, label, 'JBM', 500, 11, TEXT3, anchor='middle'))
    o.append(f'<rect x="84" y="88" width="16" height="11" rx="2" fill="none" stroke="{TEXT2}"/><line x1="81" y1="102" x2="103" y2="102" stroke="{TEXT2}"/>')
    for j in range(3):
        o.append(f'<rect x="{500}" y="{86 + j * 7}" width="16" height="5" rx="1.5" fill="none" stroke="{TEXT2}"/>')
    for k in range(3):
        o.append(dot(114, cy, 262, cy, CYAN2, 2.4, -k * 0.8))
        o.append(dot(338, cy, 486, cy, ROSE if k == 1 else CYAN2, 2.4, -k * 0.8 - .4))
    for k, w in enumerate(('intercept', 'edit', 'forward')):
        o.append(f'<g opacity="0"><animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.05;.28;.33;1" dur="6s" begin="{k * 2}s" repeatCount="indefinite"/>'
                 + s.t(cx, 40, w, 'JBM', 600, 12, col, anchor='middle', ls=.5) + '</g>')
    return o


def art_heat(s, col):
    o = []
    code = ['int handle(int fd) {', '    char buf[64];', '    int n = read_len(fd);', '    recv(fd, buf, n, 0);',
            '    if (n > 0)', '        log_msg(buf);', '    return n;', '}']
    heat = [.03, .16, .30, .62, .12, .08, .03, 0]
    for i, (ln, h) in enumerate(zip(code, heat)):
        y = 30 + i * 19
        if h:
            hc = ROSE if h > .4 else AMBER
            o.append(f'<rect x="34" y="{y - 13}" width="300" height="17" rx="3" fill="{hc}" opacity="{h * .5:.2f}">'
                     f'<animate attributeName="opacity" values="{h * .45:.2f};{h * .85:.2f};{h * .45:.2f}" dur="2.6s" begin="{-i * .3:.1f}s" repeatCount="indefinite"/></rect>')
        o.append(s.t(28, y, str(i + 1), 'JBM', 400, 11, TEXT3, anchor='end'))
        o.append(s.t(42, y, ln, 'JBM', 500 if i == 3 else 400, 12.5, TEXT if i == 3 else TEXT2, extra='xml:space="preserve"'))
    G = [(455, 46), (525, 78), (430, 128), (515, 150), (570, 42), (575, 118)]
    for u, v in ((0, 1), (1, 3), (0, 2), (2, 3), (1, 4), (1, 5), (3, 5)):
        o.append(f'<line x1="{G[u][0]}" y1="{G[u][1]}" x2="{G[v][0]}" y2="{G[v][1]}" stroke="{TEXT3}" stroke-opacity=".4"/>')
    o.append(f'<path d="M336 {30 + 3 * 19 - 4} C380 {30 + 3 * 19 - 4} 395 128 {G[2][0]} {G[2][1]}" fill="none" stroke="{ROSE}" stroke-width="1.4" stroke-dasharray="3 5" class="dash"/>')
    for k, (x, y) in enumerate(G):
        c = ROSE if k in (2, 3) else col
        o.append(f'<circle cx="{x}" cy="{y}" r="{6 if k in (2, 3) else 4.5}" fill="{SURF2}" stroke="{c}" stroke-width="1.6"/>')
    o.append(ring(G[2][0], G[2][1], ROSE, 2.6, 0, 6, 26))
    o.append(dot(G[2][0], G[2][1], G[3][0], G[3][1], ROSE, 1.8))
    o.append(dot(G[0][0], G[0][1], G[1][0], G[1][1], col, 2.2, -.7))
    o.append(s.t(575, 20, 'evidence graph', 'JBM', 500, 10.5, TEXT3, anchor='end'))
    return o


def art_neuro(s, col):
    import random
    rnd = random.Random(7)
    o = []
    layers = [(70, 4), (135, 5), (200, 3)]
    nodes = [[(x, 96 + (j - (n - 1) / 2) * 30) for j in range(n)] for x, n in layers]
    for a, bb in zip(nodes, nodes[1:]):
        for p in a:
            for q in bb:
                d = rnd.uniform(0, 2.4)
                o.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{q[0]}" y2="{q[1]}" stroke="{col}" stroke-opacity=".1">'
                         f'<animate attributeName="stroke-opacity" values=".08;.55;.08" dur="2.4s" begin="{-d:.2f}s" repeatCount="indefinite"/></line>')
    for layer in nodes:
        for x, y in layer:
            o.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{SURF2}" stroke="{col}" stroke-width="1.4"/>')
    o.append(f'<line x1="232" y1="96" x2="318" y2="96" stroke="{TEXT3}" stroke-dasharray="4 6" class="dash"/>')
    o.append(f'<path d="M312 90 l8 6 l-8 6" fill="none" stroke="{TEXT3}"/>')
    T = {'r': (440, 36), 'a': (380, 92), 'b': (500, 92), 'c': (345, 150), 'd': (410, 150), 'e': (470, 150), 'f': (535, 150)}
    for u, v in (('r', 'a'), ('r', 'b'), ('a', 'c'), ('a', 'd'), ('b', 'e'), ('b', 'f')):
        o.append(f'<line x1="{T[u][0]}" y1="{T[u][1]}" x2="{T[v][0]}" y2="{T[v][1]}" stroke="{TEXT3}" stroke-opacity=".45"/>')
    pth = f'M{T["r"][0]} {T["r"][1]} L{T["b"][0]} {T["b"][1]} L{T["e"][0]} {T["e"][1]}'
    o.append(f'<path d="{pth}" fill="none" stroke="{col}" stroke-width="2.2" pathLength="1" stroke-dasharray="1" filter="url(#glow)">'
             f'<animate attributeName="stroke-dashoffset" values="1;0;0;1" keyTimes="0;.4;.9;1" dur="5s" repeatCount="indefinite"/></path>')
    for k, (x, y) in T.items():
        o.append(f'<rect x="{x - 9}" y="{y - 9}" width="18" height="18" rx="4" fill="{SURF2}" stroke="{TEXT3}"/>')
    o.append(f'<path d="M545 82 l8 9 l16 -19" fill="none" stroke="{EMER}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1">'
             f'<animate attributeName="stroke-dashoffset" values="1;1;0;0;1" keyTimes="0;.42;.5;.9;1" dur="5s" repeatCount="indefinite"/></path>')
    o.append(s.t(250, 84, 'neural', 'JBM', 500, 10.5, TEXT3))
    o.append(s.t(560, 36, 'symbolic', 'JBM', 500, 10.5, TEXT3))
    return o


def art_radar(s, col):
    o = []
    cx, cy = 300, 96
    s.defs.append(f'<linearGradient id="sweepG" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{col}" stop-opacity="0"/><stop offset="1" stop-color="{col}" stop-opacity=".35"/></linearGradient>')
    for r in (32, 62, 92):
        o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{TEXT3}" stroke-opacity=".25"/>')
    o.append(f'<line x1="{cx - 96}" y1="{cy}" x2="{cx + 96}" y2="{cy}" stroke="{TEXT3}" stroke-opacity=".15"/>'
             f'<line x1="{cx}" y1="{cy - 96}" x2="{cx}" y2="{cy + 96}" stroke="{TEXT3}" stroke-opacity=".15"/>')
    o.append(f'<path d="M{cx} {cy} L{cx + 92} {cy} A92 92 0 0 0 {cx + 70.5:.1f} {cy - 59.1:.1f} Z" fill="url(#sweepG)">'
             f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="4s" repeatCount="indefinite"/></path>')
    eps = [(92, 48, 'linux'), (86, 146, 'windows'), (508, 44, 'macos'), (512, 146, 'linux'), (176, 168, 'macos')]
    for k, (x, y, lab) in enumerate(eps):
        o.append(f'<rect x="{x - 11}" y="{y - 8}" width="22" height="15" rx="2.5" fill="{SURF2}" stroke="{TEXT2}"/>'
                 f'<line x1="{x - 6}" y1="{y + 11}" x2="{x + 6}" y2="{y + 11}" stroke="{TEXT2}"/>')
        o.append(s.t(x, y + 26, lab, 'JBM', 500, 10, TEXT3, anchor='middle'))
        alert = k == 3
        o.append(dot(x, y, cx, cy, ROSE if alert else SKY, 2.6 + k * .3, -k * .7))
        if alert:
            o.append(ring(x, y, ROSE, 1.8, 0, 8, 26))
    o.append(ring(cx, cy, col, 2.2, 0, 14, 44))
    o.append(f'<circle cx="{cx}" cy="{cy}" r="14" fill="{hex_rgba(col, .2)}" stroke="{col}" stroke-width="1.8" filter="url(#glow)"/>')
    o.append(f'<path d="M{cx} {cy - 7} l6 2.4 v4 c0 3.4 -2.6 6 -6 6.8 c-3.4 -.8 -6 -3.4 -6 -6.8 v-4z" fill="none" stroke="{col}" stroke-width="1.5"/>')
    return o


def art_term(s, col):
    o = []
    hexd = [f'{i * 16:08x}  ' + ' '.join(f'{(i * 37 + j * 11) % 256:02x}' for j in range(16)) for i in range(12)]
    o.append('<g opacity=".07"><g class="up">')
    for rep in range(2):
        for i, ln in enumerate(hexd):
            o.append(s.t(250, 16 + (rep * 12 + i) * 17, ln, 'JBM', 400, 11, TEXT2))
    o.append('</g></g>')
    lines = [
        [('msf6', TEXT2), (' > ', TEXT3), ('use exploit/multi/http/flowise_mcp_rce', TEXT)],
        [('msf6', TEXT2), (' exploit(', TEXT3), ('flowise_mcp_rce', ROSE), (') > ', TEXT3), ('set RHOSTS 10.10.11.42', TEXT)],
        [('msf6', TEXT2), (' exploit(', TEXT3), ('flowise_mcp_rce', ROSE), (') > ', TEXT3), ('run', TEXT)],
        [('[*] ', SKY), ('Started reverse TCP handler on 10.10.14.2:4444', TEXT2)],
        [('[*] ', SKY), ('Authenticating to Flowise ...', TEXT2)],
        [('[+] ', EMER), ('The target is vulnerable.', TEXT2)],
        [('[*] ', SKY), ('Meterpreter session 1 opened', col)],
    ]
    fs, cw, P = 12, 7.2, 14.0
    t, starts = 0.4, []
    for i, parts in enumerate(lines):
        n = sum(len(x) for x, _ in parts)
        typed = i < 3
        starts.append((t, n, typed))
        t += (n * 0.045 if typed else 0.05) + (0.5 if typed else 0.55)
    for i, parts in enumerate(lines):
        y = 30 + i * 22
        st, n, typed = starts[i]
        if typed:
            pre = len(parts[0][0]) + len(parts[1][0]) + (len(parts[2][0]) + len(parts[3][0]) if len(parts) > 3 else 0)
            vals, times = ['0', f'{pre * cw:.1f}'], ['0', f'{st / P:.4f}']
            for k in range(pre + 1, n + 1):
                times.append(f'{(st + (k - pre) * 0.045) / P:.4f}')
                vals.append(f'{k * cw:.1f}')
        else:
            vals, times = ['0', f'{n * cw:.1f}'], ['0', f'{st / P:.4f}']
        vals += [vals[-1], '0']
        times += ['0.93', '0.96']
        s.defs.append(f'<clipPath id="tl{i}"><rect x="22" y="{y - 14}" height="20" width="0">'
                      f'<animate attributeName="width" dur="{P}s" repeatCount="indefinite" calcMode="discrete" values="{";".join(vals)}" keyTimes="{";".join(times)}"/></rect></clipPath>')
        x, seg = 24, []
        for txt, c in parts:
            seg.append(s.t(x, y, txt, 'JBM', 500, fs, c, extra='xml:space="preserve"'))
            x += len(txt) * cw
        o.append(f'<g clip-path="url(#tl{i})">' + ''.join(seg) + '</g>')
    return o


def art_fusion(s, col):
    o = []
    G = [(70, 40), (130, 28), (160, 70), (96, 86), (40, 76)]
    for u, v in ((0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (4, 3), (1, 3)):
        o.append(f'<line x1="{G[u][0]}" y1="{G[u][1]}" x2="{G[v][0]}" y2="{G[v][1]}" stroke="{col}" stroke-opacity=".5"/>')
    for x, y in G:
        o.append(f'<circle cx="{x}" cy="{y}" r="5.5" fill="{SURF2}" stroke="{col}" stroke-width="1.5"/>')
    toks = ['char', 'buf', '[', '64', ']', ';']
    x = 30
    tb = []
    for tk in toks:
        w = len(tk) * 6.6 + 12
        o.append(f'<rect x="{x}" y="134" width="{w:.1f}" height="22" rx="5" fill="{SURF2}" stroke="{AMBER}" stroke-opacity=".7"/>')
        o.append(s.t(x + w / 2, 149, tk, 'JBM', 500, 11, TEXT2, anchor='middle'))
        tb.append(x + w / 2)
        x += w + 5
    fx, fy = 318, 96
    o.append(f'<path d="M170 60 C240 60 250 {fy} {fx - 24} {fy}" fill="none" stroke="{TEXT3}" stroke-opacity=".5"/>')
    o.append(f'<path d="M{x} 145 C250 145 250 {fy} {fx - 24} {fy}" fill="none" stroke="{TEXT3}" stroke-opacity=".5"/>')
    for k in range(3):
        o.append(f'<circle r="3" fill="{col}" filter="url(#glow)"><animateMotion dur="2.4s" begin="{-k * .8}s" repeatCount="indefinite" path="M170 60 C240 60 250 {fy} {fx - 24} {fy}"/></circle>')
        o.append(f'<circle r="3" fill="{AMBER}" filter="url(#glow)"><animateMotion dur="2.4s" begin="{-k * .8 - .4}s" repeatCount="indefinite" path="M{x} 145 C250 145 250 {fy} {fx - 24} {fy}"/></circle>')
    o.append(ring(fx, fy, col, 2.4, 0, 22, 50))
    o.append(f'<circle cx="{fx}" cy="{fy}" r="22" fill="{hex_rgba(col, .14)}" stroke="{col}" stroke-width="1.8" filter="url(#glow)"/>'
             f'<path d="M{fx - 9} {fy} h18 M{fx} {fy - 9} v18" stroke="{col}" stroke-width="2"/>')
    o.append(f'<line x1="{fx + 24}" y1="{fy}" x2="396" y2="{fy}" stroke="{TEXT3}" stroke-dasharray="4 6" class="dash"/>')
    for k, (lab, v, c) in enumerate((('vulnerable', .93, ROSE), ('safe', .07, EMER))):
        y = 78 + k * 34
        o.append(s.t(404, y - 6, lab, 'JBM', 500, 11, TEXT2))
        o.append(f'<rect x="404" y="{y}" width="140" height="8" rx="4" fill="{SURF2}"/>')
        o.append(f'<rect x="404" y="{y}" width="{140 * v:.1f}" height="8" rx="4" fill="{c}" class="grow"/>')
        o.append(s.t(580, y + 8, f'{v:.2f}', 'JBM', 500, 11, TEXT3, anchor='end'))
    return o


CARDS = [
    dict(file='card-ajproxy.svg', col=CYAN, art=art_proxy, cat='open source', title='AJProxy',
         desc='HTTP/HTTPS interception proxy and pentest workbench, written from scratch.',
         tech='rust · tokio · egui · tls mitm · websocket'),
    dict(file='card-vuldgemma.svg', col=EMER, art=art_heat, cat='research paper', title='VuldGemma',
         desc='Explainable multi-modal LLM/GNN framework for vulnerability detection.',
         tech='python · pytorch · gnn · gemma · xai'),
    dict(file='card-phd.svg', col=SKY, art=art_neuro, cat='doctoral research · in progress',
         title='Neuro-Symbolic Vulnerability Verification',
         desc='CPU-first, multi-language verification that reasons about code without compiling it.',
         tech='neuro-symbolic ai · program analysis · rust'),
    dict(file='card-xdr.svg', col=ROSE, art=art_radar, cat='security platform · in development', title='Unified XDR Platform',
         desc='Cross-platform EDR agent, SIEM/SOAR server and AI-assisted detection pipeline.',
         tech='rust · linux · windows · macos'),
    dict(file='card-metasploit.svg', col=AMBER, art=art_term, cat='metasploit framework · pr #21616', title='Flowise RCE Module',
         desc='Official Metasploit exploit module, featured in the Rapid7 release wrap-up.',
         tech='ruby · metasploit · exploit development'),
    dict(file='card-graphormer.svg', col=CYAN2, art=art_fusion, cat='international conference', title='Graphormer × CodeBERT',
         desc='Hybrid model fusing graph structure with CodeBERT token semantics.',
         tech='gnn · transformers · nlp'),
]


def card(c, delay=0.0):
    W, H = 600, 318
    s = Svg(W, H, f"{c['title']} — {c['cat']}")
    col = c['col']
    s.defs += [GLOW, f'<clipPath id="art"><path d="M0 16a16 16 0 0 1 16-16h{W - 32}a16 16 0 0 1 16 16v{AH - 16}H0z"/></clipPath>',
               f'<radialGradient id="glowBg" cx=".5" cy=".5" r=".6"><stop offset="0" stop-color="{col}" stop-opacity=".16"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>',
               f'<linearGradient id="fadeB" x1="0" y1="0" x2="0" y2="1"><stop offset=".6" stop-color="{SURF}" stop-opacity="0"/><stop offset="1" stop-color="{SURF}"/></linearGradient>',
               f'<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{TEXT3}" opacity=".18"/></pattern>']
    s.css += ['@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}',
              f'.r{{opacity:0;animation:rise .8s cubic-bezier(.22,1,.36,1) {delay:.2f}s forwards}}',
              '@keyframes dash{to{stroke-dashoffset:-20}}.dash{animation:dash 1s linear infinite}',
              '@keyframes up{from{transform:translateY(0)}to{transform:translateY(-50%)}}.up{animation:up 26s linear infinite}',
              '@keyframes grow{0%{transform:scaleX(0)}35%,85%{transform:scaleX(1)}100%{transform:scaleX(0)}}',
              '.grow{transform-box:fill-box;transform-origin:left;animation:grow 5s cubic-bezier(.22,1,.36,1) infinite}']
    b = s.body
    b.append('<g class="r">')
    b.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="{SURF}"/>')
    b.append('<g clip-path="url(#art)">')
    b.append(f'<rect width="{W}" height="{AH}" fill="{BG2}"/><rect width="{W}" height="{AH}" fill="url(#dots)"/>'
             f'<rect width="{W}" height="{AH}" fill="url(#glowBg)"/>')
    b += c['art'](s, col)
    b.append(f'<rect width="{W}" height="{AH}" fill="url(#fadeB)"/>')
    b.append('</g>')
    b.append(f'<line x1="0" y1="{AH}" x2="{W}" y2="{AH}" stroke="{BORDER}"/>')
    b.append(s.t(26, AH + 30, c['cat'], 'JBM', 500, 11.5, col, ls=.3))
    b.append(s.t(26, AH + 60, c['title'], 'Inter', 700, 21 if len(c['title']) > 30 else 23, TEXT, ls=-0.3))
    b.append(s.t(26, AH + 86, c['desc'], 'Inter', 400, 14, TEXT2))
    b.append(s.t(26, AH + 110, c['tech'], 'JBM', 400, 11.5, TEXT3))
    b.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="none" stroke="{BORDER}"/>')
    b.append('</g>')
    s.save(c['file'])


# --------------------------------------------------------------------------- stack
STACK = [
    ('LANGUAGES', CYAN, [('rust', 'Rust'), ('py', 'Python'), ('c', 'C'), ('cpp', 'C++'), ('js', 'JavaScript'), ('php', 'PHP')]),
    ('SECURITY & SYSTEMS', ROSE, [('kali', 'Kali'), ('linux', 'Linux'), ('bash', 'Bash'), ('docker', 'Docker'), ('git', 'Git')]),
    ('AI & DATA', EMER, [('pytorch', 'PyTorch'), ('tensorflow', 'TensorFlow'), ('tensorrt', 'TensorRT'), ('opencv', 'OpenCV'), ('sklearn', 'scikit-learn')]),
    ('WEB', SKY, [('django', 'Django'), ('flask', 'Flask'), ('fastapi', 'FastAPI')]),
    ('HARDWARE', AMBER, [('arduino', 'Arduino'), ('raspberrypi', 'Raspberry Pi'), ('esp32', 'ESP32'), ('arm', 'ARM')]),
]
ROWS = [[0, 1], [2, 3, 4]]


def custom_icon(name, s):
    """Icons the icon set does not have, drawn in the same tile style."""
    tile = '<rect width="256" height="256" rx="60" fill="#242938"/>'
    if name == 'tensorrt':
        body = (s.t(128, 150, 'TRT', 'Inter', 700, 82, '#76B900', anchor='middle', ls=-2)
                + '<rect x="62" y="172" width="132" height="12" rx="6" fill="#76B900" opacity=".55"/>')
    elif name == 'esp32':
        pins = ''.join(f'<rect x="{x}" y="44" width="10" height="26" rx="3" fill="#E7352C"/><rect x="{x}" y="186" width="10" height="26" rx="3" fill="#E7352C"/>'
                       for x in (78, 104, 130, 156, 168)[:4])
        pins += ''.join(f'<rect x="44" y="{y}" width="26" height="10" rx="3" fill="#E7352C"/><rect x="186" y="{y}" width="26" height="10" rx="3" fill="#E7352C"/>'
                        for y in (88, 114, 140, 166)[:4])
        body = (pins + '<rect x="66" y="66" width="124" height="124" rx="14" fill="#1B1F2A" stroke="#E7352C" stroke-width="8"/>'
                + s.t(128, 142, 'ESP32', 'Inter', 700, 34, '#FFFFFF', anchor='middle', ls=-0.5))
    elif name == 'arm':
        body = s.t(128, 158, 'arm', 'Inter', 700, 92, '#29A8E0', anchor='middle', ls=-3)
    else:
        raise KeyError(name)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">{tile}{body}</svg>'


def load_icon(name, prefix, s=None):
    if not os.path.exists(os.path.join(ICONS, f'{name}.svg')):
        return custom_icon(name, s)
    raw = open(os.path.join(ICONS, f'{name}.svg'), encoding='utf-8').read()
    start = raw.index('<svg', raw.index('translate(0, 0)'))
    inner = raw[start:raw.rindex('</g>')].strip()
    ids = set(re.findall(r'id="([^"]+)"', inner))
    for i in ids:
        inner = inner.replace(f'id="{i}"', f'id="{prefix}{i}"').replace(f'#{i})', f'#{prefix}{i})').replace(f'"#{i}"', f'"#{prefix}{i}"')
    return inner


def stack():
    W = 1200
    s = Svg(W, 0, 'Tech stack')
    s.css += ['@keyframes pop{from{opacity:0;transform:translateY(10px) scale(.96)}to{opacity:1;transform:none}}',
              '.p{opacity:0;animation:pop .6s cubic-bezier(.22,1,.36,1) forwards;transform-box:fill-box;transform-origin:center}']
    ISZ, step, gap, ph = 52, 90, 20, 140
    y, n = 0, 0
    for row in ROWS:
        groups = [STACK[i] for i in row]
        total_icons = sum(len(g[2]) for g in groups)
        avail = W - gap * (len(groups) - 1)
        x = 0
        for gi, (label, col, items) in enumerate(groups):
            pw = round(avail * len(items) / total_icons) if gi < len(groups) - 1 else W - x
            s.body.append(f'<rect x="{x + .5}" y="{y + .5}" width="{pw - 1}" height="{ph - 1}" rx="14" fill="{SURF}" stroke="{BORDER}"/>')
            s.body.append(f'<circle cx="{x + 28}" cy="{y + 30}" r="3.5" fill="{col}"/>')
            s.body.append(s.t(x + 40, y + 34.5, label, 'JBM', 600, 11.5, col, ls=1.2))
            ix = x + (pw - len(items) * step) / 2 + (step - ISZ) / 2
            for ic, name in items:
                n += 1
                svg = load_icon(ic, f'i{ic}_', s)
                svg = svg.replace('<svg ', f'<svg x="{ix:.1f}" y="{y + 50}" ', 1).replace('width="256" height="256"', f'width="{ISZ}" height="{ISZ}"', 1)
                s.body.append(f'<g class="p" style="animation-delay:{0.05 * n:.2f}s">{svg}'
                              + s.t(ix + ISZ / 2, y + 50 + ISZ + 22, name, 'Inter', 500, 12, TEXT2, anchor='middle') + '</g>')
                ix += step
            x += pw + gap
        y += ph + gap
    s.h = y - gap
    s.save('stack.svg')


# --------------------------------------------------------------------------- footer
def footer():
    W, H = 1200, 150
    s = Svg(W, H, 'jafarov007.github.io')
    s.defs += [f'<linearGradient id="w1" x1="0" x2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity=".0"/><stop offset=".5" stop-color="{CYAN}" stop-opacity=".22"/><stop offset="1" stop-color="{SKY}" stop-opacity=".0"/></linearGradient>',
               f'<linearGradient id="w2" x1="0" x2="1"><stop offset="0" stop-color="{SKY}" stop-opacity=".0"/><stop offset=".5" stop-color="{SKY}" stop-opacity=".16"/><stop offset="1" stop-color="{CYAN}" stop-opacity=".0"/></linearGradient>']
    s.css += ['@keyframes wave{from{transform:translateX(0)}to{transform:translateX(-600px)}}',
              '.w1{animation:wave 14s linear infinite}.w2{animation:wave 22s linear infinite reverse}',
              '@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.blink{animation:blink 1.05s step-end infinite}']

    def wave(amp, base, period=600):
        d = f'M0 {base}'
        for i in range(0, W + period * 2, period):
            d += f' q{period / 4} {-amp} {period / 2} 0 t{period / 2} 0'
        return d + f' V{H} H0 Z'
    s.body.append(f'<g class="w2"><path d="{wave(14, 92)}" fill="url(#w2)"/></g>')
    s.body.append(f'<g class="w1"><path d="{wave(10, 104)}" fill="url(#w1)"/></g>')
    line = 'thanks for visiting — jafarov007.github.io'
    s.body.append(s.t(W / 2 - 6, 52, line, 'JBM', 500, 14, TEXT3, anchor='middle'))
    lw = measure(line, 'JBM', 500, 14)
    s.body.append(f'<rect class="blink" x="{W / 2 - 6 + lw / 2 + 5:.1f}" y="40" width="8" height="16" fill="{CYAN}"/>')
    s.save('footer.svg')


# --------------------------------------------------------------------------- live stats
IGNORE_LANGS = {'HTML', 'CSS', 'SCSS', 'Jupyter Notebook', 'Makefile', 'Dockerfile', 'Shell', 'Batchfile', 'PowerShell'}


def gql(query, variables):
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    req = urllib.request.Request('https://api.github.com/graphql',
                                 data=json.dumps({'query': query, 'variables': variables}).encode(),
                                 headers={'Authorization': f'bearer {token}', 'User-Agent': 'profile-readme-builder'})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if 'errors' in data:
        raise SystemExit(data['errors'])
    return data['data']


PRIVATE_FILE = os.path.join(ROOT, 'scripts', 'private-stats.json')


def fetch_stats():
    """Public numbers from the API, plus private aggregates from private-stats.json.

    The workflow only has access to this repository, so private repositories are
    summarised locally (`build.py private`) into totals without any repo names.
    """
    q = '''query($login:String!){ user(login:$login){
        followers{totalCount}
        contributionsCollection{ contributionCalendar{ totalContributions } totalCommitContributions restrictedContributionsCount }
        repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC){
          totalCount nodes{ stargazerCount
            languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } } }
        allPublic: repositories(ownerAffiliations:OWNER, privacy:PUBLIC){ totalCount }
        pullRequests(states:MERGED){ totalCount } } }'''
    u = gql(q, {'login': USER})['user']
    langs = {}
    for repo in u['repositories']['nodes']:
        for e in repo['languages']['edges']:
            n = e['node']['name']
            if n in IGNORE_LANGS:
                continue
            langs.setdefault(n, [0, e['node']['color'] or TEXT3])[0] += e['size']
    cc = u['contributionsCollection']
    d = dict(contrib=cc['contributionCalendar']['totalContributions'],
             commits=cc['totalCommitContributions'] + cc['restrictedContributionsCount'],
             prs=u['pullRequests']['totalCount'], repos=u['allPublic']['totalCount'],
             stars=sum(r['stargazerCount'] for r in u['repositories']['nodes']),
             followers=u['followers']['totalCount'], langs=langs, private=False)
    if os.path.exists(PRIVATE_FILE):
        p = json.load(open(PRIVATE_FILE, encoding='utf-8'))
        d['repos'] += p['repos']
        d['prs'] += p['merged_prs']
        for n, (size, color) in p['langs'].items():
            langs.setdefault(n, [0, color])[0] += size
        d['private'] = True
    return d


def summarise_private():
    """Run locally with `gh` auth: writes only totals (no names) for private repos."""
    q = '''query($login:String!, $after:String){ user(login:$login){
        repositories(first:100, after:$after, ownerAffiliations:OWNER, isFork:false, privacy:PRIVATE){
          totalCount pageInfo{ hasNextPage endCursor }
          nodes{ languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } } } } }'''
    langs, after, total = {}, None, 0
    while True:
        r = gql(q, {'login': USER, 'after': after})['user']['repositories']
        total = r['totalCount']
        for repo in r['nodes']:
            for e in repo['languages']['edges']:
                n = e['node']['name']
                if n not in IGNORE_LANGS:
                    langs.setdefault(n, [0, e['node']['color'] or TEXT3])[0] += e['size']
        if not r['pageInfo']['hasNextPage']:
            break
        after = r['pageInfo']['endCursor']
    total = gql('''query($login:String!){ user(login:$login){ repositories(ownerAffiliations:OWNER, privacy:PRIVATE){ totalCount } } }''',
                {'login': USER})['user']['repositories']['totalCount']
    prs = gql('''query($q:String!){ search(query:$q, type:ISSUE, first:1){ issueCount } }''',
              {'q': f'author:{USER} is:pr is:merged is:private'})['search']['issueCount']
    out = {'repos': total, 'merged_prs': prs, 'langs': dict(sorted(langs.items(), key=lambda kv: -kv[1][0])),
           'updated': datetime.now(timezone.utc).strftime('%Y-%m-%d')}
    with open(PRIVATE_FILE, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, indent=2)
        fh.write('\n')
    print(f"  private-stats.json: {total} repos, {prs} merged PRs, {len(langs)} languages")


def stats(data=None):
    d = data or fetch_stats()
    W, H = 1200, 236
    s = Svg(W, H, 'GitHub stats')
    s.css += ['@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}',
              '.r{opacity:0;animation:rise .8s cubic-bezier(.22,1,.36,1) forwards}',
              '@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}',
              '.bar{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:grow 1.2s cubic-bezier(.22,1,.36,1) .4s forwards}']
    b = s.body
    LW = 560
    # left: numbers
    b.append('<g class="r">')
    b.append(f'<rect x=".5" y=".5" width="{LW - 1}" height="{H - 1}" rx="14" fill="{SURF}" stroke="{BORDER}"/>')
    b.append(f'<circle cx="28" cy="30" r="3.5" fill="{CYAN}"/>' + s.t(40, 34.5, 'GITHUB ACTIVITY', 'JBM', 600, 11.5, CYAN, ls=1.2))
    year = datetime.now(timezone.utc).year
    cells = [(f"{d['contrib']:,}", f'Contributions in {year}'), (f"{d['commits']:,}", 'Commits this year'),
             (f"{d['prs']:,}", 'Merged pull requests'), (f"{d['repos']}", 'Repositories' if d.get('private') else 'Public repositories'),
             (f"{d['stars']}", 'Stars earned'), (f"{d['followers']}", 'Followers')]
    cw = (LW - 48) / 3
    for i, (v, lab) in enumerate(cells):
        cx, cy = 24 + (i % 3) * cw, 88 + (i // 3) * 84
        b.append(s.t(cx, cy, v, 'Inter', 700, 30, TEXT, ls=-0.6) + s.t(cx + 1, cy + 24, lab, 'Inter', 500, 12.5, TEXT3))
    b.append('</g>')
    # right: languages
    RX, RW = LW + 20, W - LW - 20
    top = sorted(d['langs'].items(), key=lambda kv: -kv[1][0])[:6]
    tot = sum(v[0] for _, v in top) or 1
    b.append('<g class="r" style="animation-delay:.12s">')
    b.append(f'<rect x="{RX + .5}" y=".5" width="{RW - 1}" height="{H - 1}" rx="14" fill="{SURF}" stroke="{BORDER}"/>')
    b.append(f'<circle cx="{RX + 28}" cy="30" r="3.5" fill="{EMER}"/>' + s.t(RX + 40, 34.5, 'TOP LANGUAGES · ALL REPOS' if d.get('private') else 'TOP LANGUAGES · PUBLIC REPOS', 'JBM', 600, 11.5, EMER, ls=1.2))
    s.defs.append(f'<clipPath id="barc"><rect x="{RX + 24}" y="60" width="{RW - 48}" height="12" rx="6"/></clipPath>')
    bx = RX + 24
    b.append(f'<g clip-path="url(#barc)"><rect x="{bx}" y="60" width="{RW - 48}" height="12" fill="{SURF2}"/><g class="bar">')
    for name, (size, color) in top:
        w = (RW - 48) * size / tot
        b.append(f'<rect x="{bx:.1f}" y="60" width="{w + .6:.1f}" height="12" fill="{color}"/>')
        bx += w
    b.append('</g></g>')
    colw = (RW - 48) / 2
    for i, (name, (size, color)) in enumerate(top):
        lx, ly = RX + 24 + (i % 2) * colw, 108 + (i // 2) * 38
        pct = f'{100 * size / tot:.1f}%'
        b.append(f'<circle cx="{lx + 6}" cy="{ly - 4.5}" r="5.5" fill="{color}"/>'
                 + s.t(lx + 20, ly, name, 'Inter', 600, 14, TEXT)
                 + s.t(lx + colw - 20, ly, pct, 'JBM', 500, 13, TEXT3, anchor='end'))
    b.append('</g>')
    stamp = datetime.now(timezone.utc).strftime('updated %Y-%m-%d')
    b.append(s.t(W - 18, H - 14, stamp, 'JBM', 400, 10, TEXT3, anchor='end', extra='opacity=".7"'))
    s.save('stats.svg')


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    mode = sys.argv[1] if len(sys.argv) > 1 else 'static'
    if mode in ('static', 'all'):
        header(); highlights()
        for i, c in enumerate(CARDS):
            card(c, delay=0.08 * (i % 2))
        stack(); footer()
    if mode in ('stats', 'all'):
        stats()
    if mode == 'private':
        summarise_private()
