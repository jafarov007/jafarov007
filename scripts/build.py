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
        return (f'<text x="{x:g}" y="{y:g}" font-family="{"I" if fam == "Inter" else "M"}{wt}" '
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
            name = ('I' if fam == 'Inter' else 'M') + str(wt)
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
        '@keyframes pulse{0%,100%{opacity:.35}50%{opacity:1}}.pulse{animation:pulse 2.4s ease-in-out infinite}',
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
    b.append(f'<g class="r" style="animation-delay:.05s">'
             f'<rect x="{X}" y="62" width="268" height="30" rx="15" fill="{hex_rgba(CYAN, .08)}" stroke="{hex_rgba(CYAN, .35)}"/>'
             f'<circle class="pulse" cx="{X + 18}" cy="77" r="4" fill="{EMER}"/>'
             + s.t(X + 32, 81.5, 'jafarov007@sec-lab:~$ whoami', 'JBM', 500, 12.5, TEXT2) + '</g>')
    name1, name2 = 'Abdul ', 'Jafarov'
    w1 = measure(name1, 'Inter', 700, 66, -1.8)
    b.append(f'<g class="r" style="animation-delay:.2s">'
             + s.t(X - 3, 166, name1, 'Inter', 700, 66, TEXT, ls=-1.8, extra='xml:space="preserve"')
             + s.t(X - 3 + w1, 166, name2, 'Inter', 700, 66, 'url(#name)', ls=-1.8) + '</g>')

    # typing line (SMIL, exact monospace widths)
    phrases = ['AI & Cyber Security Researcher', 'PhD Student · Computer Engineering',
               'Explainable AI for Vulnerability Detection', 'Rust · Python · Offensive Security']
    size, cw = 21, 21 * 0.6
    tx = X + 2 * cw
    ty = 214
    t_type, t_hold, t_del, t_gap = 0.055, 2.1, 0.022, 0.35
    timeline, cur = [], 0.0
    for p in phrases:
        n = len(p)
        timeline.append((cur, n))
        cur += n * t_type + t_hold + n * t_del + t_gap
    total = cur
    b.append(f'<g class="r" style="animation-delay:.35s">' + s.t(X, ty, '❯', 'JBM', 600, size, CYAN))
    caret_vals, caret_times = [], []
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
    # caret follows the active phrase
    pts = sorted(set(caret_vals))
    ct, cv, seen = [], [], set()
    for t, v in pts:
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
    b.append('<g class="r" style="animation-delay:.5s">' +
             ''.join(s.t(X, 262 + i * 26, d, 'Inter', 400, 16.5, TEXT2) for i, d in enumerate(desc)) + '</g>')
    chips = [('PhD · Düzce University', CYAN), ('HTB Top 0.04%', EMER), ('Metasploit Contributor', AMBER)]
    cx = X
    g = ['<g class="r" style="animation-delay:.65s">']
    for label, col in chips:
        w = measure(label, 'Inter', 600, 13) + 34
        g.append(f'<rect x="{cx}" y="320" width="{w:.1f}" height="32" rx="16" fill="{hex_rgba(col, .09)}" stroke="{hex_rgba(col, .38)}"/>'
                 f'<circle cx="{cx + 15}" cy="336" r="3.5" fill="{col}"/>'
                 + s.t(cx + 25, 340.5, label, 'Inter', 600, 13, TEXT))
        cx += w + 10
    g.append('</g>')
    b.append(''.join(g))

    # ---- right column: terminal window
    TX, TY, TW, TH = 742, 54, 396, 312
    b.append(f'<g class="r" style="animation-delay:.3s">')
    b.append(f'<rect x="{TX}" y="{TY}" width="{TW}" height="{TH}" rx="14" fill="{SURF}" fill-opacity=".92" stroke="{BORDER}"/>')
    b.append(f'<path d="M{TX} {TY + 14}a14 14 0 0 1 14-14h{TW - 28}a14 14 0 0 1 14 14v24H{TX}z" fill="{SURF2}"/>')
    b.append(f'<line x1="{TX}" y1="{TY + 38}" x2="{TX + TW}" y2="{TY + 38}" stroke="{BORDER}"/>')
    for i, col in enumerate(('#FF5F57', '#FEBC2E', '#28C840')):
        b.append(f'<circle cx="{TX + 20 + i * 18}" cy="{TY + 19}" r="5.5" fill="{col}"/>')
    b.append(s.t(TX + TW / 2 + 20, TY + 23.5, 'profile.toml — sec-lab', 'JBM', 500, 12, TEXT3, anchor='middle'))
    rows = [
        [('# ~/.config/abdul/profile.toml', TEXT3)],
        [('[researcher]', ROSE)],
        [('name   ', SKY), ('= ', TEXT3), ('"Abdul Jafarov"', EMER)],
        [('role   ', SKY), ('= ', TEXT3), ('"AI & Security"', EMER)],
        [('phd    ', SKY), ('= ', TEXT3), ('"Düzce Univ. · CE"', EMER)],
        [('focus  ', SKY), ('= ', TEXT3), ('[', TEXT2), ('"XAI"', EMER), (', ', TEXT2), ('"VulnDet"', EMER), (']', TEXT2)],
        [('langs  ', SKY), ('= ', TEXT3), ('[', TEXT2), ('"Rust"', EMER), (', ', TEXT2), ('"Python"', EMER), (', ', TEXT2), ('"C"', EMER), (']', TEXT2)],
        [('htb    ', SKY), ('= ', TEXT3), ('"top 0.04%"', AMBER)],
        [('msf_pr ', SKY), ('= ', TEXT3), ('21616', AMBER)],
        [('status ', SKY), ('= ', TEXT3), ('"building"', EMER)],
    ]
    fs, mcw, lh = 13.5, 13.5 * 0.6, 24.5
    for i, row in enumerate(rows):
        y = TY + 70 + i * lh
        x = TX + 22
        parts = []
        for txt, col in row:
            parts.append(s.t(x, y, txt, 'JBM', 500, fs, col, extra='xml:space="preserve"'))
            x += len(txt) * mcw
        b.append(f'<g class="l" style="animation-delay:{0.7 + i * 0.16:.2f}s">' + ''.join(parts) + '</g>')
        if i == len(rows) - 1:
            b.append(f'<rect class="blink" x="{x + 4:.1f}" y="{y - 12}" width="8" height="16" fill="{CYAN}"/>')
    b.append('</g>')

    b.append(f'<rect class="sweep" x="0" y="0" width="600" height="2" fill="url(#edge)"/>')
    b.append('</g>')
    b.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="19.5" fill="none" stroke="{BORDER}"/>')
    s.save('header.svg')


# --------------------------------------------------------------------------- highlights
def highlights():
    W, H = 1200, 158
    s = Svg(W, H, 'Highlights — HTB top 0.04%, Metasploit module, publications, ICPC')
    s.css += ['@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}',
              '.r{opacity:0;animation:rise .8s cubic-bezier(.22,1,.36,1) forwards}']
    tiles = [
        ('HACK THE BOX', 'Top 0.04%', 'Global ranking', 'AWS Fortress completed', EMER),
        ('METASPLOIT', '#21616', 'Official exploit module', 'Flowise RCE · Rapid7 wrap-up', AMBER),
        ('PUBLICATIONS', '2 papers', 'GNN & explainable AI', 'Vulnerability detection', CYAN),
        ('ICPC NERC 2020', 'Honorable', 'Mention · Finals', 'Northern Eurasia regional', ROSE),
    ]
    gap, tw = 20, (W - 3 * 20) / 4
    for i, (over, big, l1, l2, col) in enumerate(tiles):
        x = i * (tw + gap)
        s.defs.append(f'<linearGradient id="g{i}" x1="0" x2="1"><stop offset="0" stop-color="{col}"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></linearGradient>')
        s.defs.append(f'<radialGradient id="h{i}" cx="1" cy="0" r="1"><stop offset="0" stop-color="{col}" stop-opacity=".14"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
        s.body.append(
            f'<g class="r" style="animation-delay:{0.1 + i * 0.12:.2f}s">'
            f'<rect x="{x + .5:.1f}" y=".5" width="{tw - 1:.1f}" height="{H - 1}" rx="14" fill="{SURF}" stroke="{BORDER}"/>'
            f'<rect x="{x + .5:.1f}" y=".5" width="{tw - 1:.1f}" height="{H - 1}" rx="14" fill="url(#h{i})"/>'
            f'<rect x="{x + 20:.1f}" y="0" width="{tw * .45:.1f}" height="2.5" fill="url(#g{i})"/>'
            + s.t(x + 22, 38, over, 'JBM', 600, 11.5, col, ls=1.2)
            + s.t(x + 21, 84, big, 'Inter', 700, 34, TEXT, ls=-0.8)
            + s.t(x + 22, 112, l1, 'Inter', 600, 14, TEXT2)
            + s.t(x + 22, 134, l2, 'Inter', 400, 12.5, TEXT3)
            + '</g>')
    s.save('highlights.svg')


# --------------------------------------------------------------------------- project cards
CARDS = [
    dict(file='card-ajproxy.svg', kind='OPEN SOURCE · RUST', col=CYAN, ic='swap', title='AJProxy',
         sub='HTTP/HTTPS interception proxy & pentest workbench',
         desc='Native TLS interception, live request editing, an Intruder fuzzing engine with four attack modes, '
              'a WebSocket suite, Repeater, Decoder and Comparer — written from scratch in Rust.',
         tags=['Rust', 'Tokio', 'egui', 'TLS MITM', 'WebSocket'], meta='~7.5k LOC · Pure Rust', status=None),
    dict(file='card-vuldgemma.svg', kind='RESEARCH PAPER · XAI', col=EMER, ic='doc', title='VuldGemma',
         sub='Explainable multi-modal vulnerability detection',
         desc='A multi-modal LLM/GNN framework that flags vulnerable code and explains every prediction '
              'with attention heatmaps and evidence graphs.',
         tags=['Python', 'PyTorch', 'GNN', 'Gemma', 'XAI'], meta='Peer-reviewed research', status=None),
    dict(file='card-phd.svg', kind='DOCTORAL RESEARCH', col=SKY, ic='nodes', title='Neuro-Symbolic Vulnerability Verification',
         sub=None,
         desc='A neuro-symbolic, CPU-first and multi-language vulnerability verification approach '
              'that reasons about source code without compiling it.',
         tags=['Neuro-Symbolic AI', 'Program Analysis', 'Rust'], meta='CPU-first · Multi-language', status='In development'),
    dict(file='card-xdr.svg', kind='SECURITY PLATFORM', col=ROSE, ic='shield', title='Unified XDR Platform',
         sub=None,
         desc='Rust-based cross-platform EDR agent, SIEM/SOAR server and AI-assisted detection pipeline.',
         tags=['Rust', 'EDR', 'SIEM/SOAR', 'AI Detection'], meta='Linux · Windows · macOS', status='In development'),
    dict(file='card-metasploit.svg', kind='METASPLOIT · PR #21616', col=AMBER, ic='term', title='Flowise RCE Module',
         sub='Official Metasploit Framework exploit module',
         desc='Exploit module targeting authenticated RCE and session security bypass vectors in Flowise, '
              'featured in the Rapid7 Metasploit release wrap-up.',
         tags=['Ruby', 'Metasploit', 'RCE', 'Exploit Dev'], meta='Rapid7 · Metasploit Framework', status=None),
    dict(file='card-graphormer.svg', kind='INTERNATIONAL CONFERENCE', col=CYAN2, ic='graph', title='Graphormer × CodeBERT',
         sub='Hybrid vulnerability detection',
         desc='Fuses Graphormer structure-aware graph embeddings with CodeBERT token semantics '
              'to detect deep security flaws in source code.',
         tags=['GNN', 'Transformers', 'CodeBERT', 'NLP'], meta='Hybrid GNN + NLP', status=None),
]


def card(c, delay=0.0):
    W, H = 600, 284
    s = Svg(W, H, f"{c['title']} — {c['kind'].title()}")
    col = c['col']
    s.css += ['@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}',
              f'.r{{opacity:0;animation:rise .8s cubic-bezier(.22,1,.36,1) {delay:.2f}s forwards}}',
              '@keyframes sweep{0%{transform:translateX(-260px)}60%,100%{transform:translateX(860px)}}',
              '.sw{animation:sweep 6s ease-in-out infinite}',
              '@keyframes pulse{0%,100%{opacity:.35}50%{opacity:1}}.pulse{animation:pulse 2.2s ease-in-out infinite}']
    s.defs += [f'<clipPath id="c"><rect width="{W}" height="{H}" rx="16"/></clipPath>',
               f'<radialGradient id="glow" cx="1" cy="0" r=".9"><stop offset="0" stop-color="{col}" stop-opacity=".13"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>',
               f'<linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="{col}" stop-opacity="0"/><stop offset=".5" stop-color="{col}"/><stop offset="1" stop-color="{col}" stop-opacity="0"/></linearGradient>']
    b = s.body
    b.append('<g class="r"><g clip-path="url(#c)">')
    b.append(f'<rect width="{W}" height="{H}" fill="{SURF}"/><rect width="{W}" height="{H}" fill="url(#glow)"/>')
    b.append(f'<rect class="sw" x="0" y="0" width="240" height="2" fill="url(#edge)"/>')
    b.append('</g>')
    b.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="15.5" fill="none" stroke="{BORDER}"/>')
    # icon + kind badge
    b.append(f'<rect x="26" y="26" width="44" height="44" rx="12" fill="{hex_rgba(col, .10)}" stroke="{hex_rgba(col, .30)}"/>')
    b.append(icon(c['ic'], 36, 36, col))
    kw = measure(c['kind'], 'JBM', 600, 11, 1) + 24
    b.append(f'<rect x="{W - 26 - kw:.1f}" y="34" width="{kw:.1f}" height="26" rx="13" fill="{hex_rgba(col, .08)}" stroke="{hex_rgba(col, .35)}"/>')
    b.append(s.t(W - 26 - kw / 2, 51.5, c['kind'], 'JBM', 600, 11, col, anchor='middle', ls=1))
    y = 104
    b.append(s.t(26, y, c['title'], 'Inter', 700, 21 if len(c['title']) > 28 else 23, TEXT, ls=-0.3))
    if c['sub']:
        y += 23
        b.append(s.t(26, y, c['sub'], 'Inter', 500, 14, col))
    y += 26
    for ln in wrap(c['desc'], W - 52, fam='Inter', wt=400, size=14.5)[:3]:
        b.append(s.t(26, y, ln, 'Inter', 400, 14.5, TEXT2))
        y += 22
    # tags
    tx, ty = 26, H - 64
    for tg in c['tags']:
        w = measure(tg, 'JBM', 500, 11.5) + 20
        b.append(f'<rect x="{tx}" y="{ty}" width="{w:.1f}" height="24" rx="7" fill="{SURF2}" stroke="{BORDER}"/>')
        b.append(s.t(tx + 10, ty + 16, tg, 'JBM', 500, 11.5, TEXT2))
        tx += w + 7
    b.append(f'<line x1="26" y1="{H - 28}" x2="{W - 26}" y2="{H - 28}" stroke="{BORDER}" opacity="0"/>')
    b.append(s.t(26, H - 18, c['meta'], 'JBM', 500, 11.5, TEXT3))
    if c['status']:
        sw = measure(c['status'], 'Inter', 600, 12)
        b.append(f'<circle class="pulse" cx="{W - 32 - sw:.1f}" cy="{H - 22}" r="4" fill="{AMBER}"/>')
        b.append(s.t(W - 26, H - 18, c['status'], 'Inter', 600, 12, AMBER, anchor='end'))
    b.append('</g>')
    s.save(c['file'])


# --------------------------------------------------------------------------- stack
STACK = [
    ('LANGUAGES', CYAN, [('rust', 'Rust'), ('py', 'Python'), ('c', 'C'), ('cpp', 'C++'), ('js', 'JavaScript'), ('php', 'PHP')]),
    ('AI & WEB', EMER, [('pytorch', 'PyTorch'), ('django', 'Django')]),
    ('SECURITY & SYSTEMS', ROSE, [('kali', 'Kali'), ('linux', 'Linux'), ('bash', 'Bash'), ('docker', 'Docker'), ('git', 'Git')]),
    ('HARDWARE', AMBER, [('arduino', 'Arduino'), ('raspberrypi', 'Raspberry Pi')]),
]


def load_icon(name, prefix):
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
    # layout: two rows of panels -> [LANGUAGES | AI & WEB] / [SECURITY | HARDWARE]
    rows = [[STACK[0], STACK[1]], [STACK[2], STACK[3]]]
    ISZ, step, pad, gap, ph = 52, 86, 24, 20, 140
    y, n = 0, 0
    for row in rows:
        total_icons = sum(len(g[2]) for g in row)
        avail = W - gap * (len(row) - 1)
        x = 0
        for gi, (label, col, items) in enumerate(row):
            pw = len(items) * step + 2 * pad - (step - ISZ) + 30 if gi == 0 else avail - x + (0 if gi == 0 else gap) - gap
            if gi == 0:
                pw = round(avail * (len(items) / total_icons))
            else:
                pw = W - x
            s.body.append(f'<rect x="{x + .5}" y="{y + .5}" width="{pw - 1}" height="{ph - 1}" rx="14" fill="{SURF}" stroke="{BORDER}"/>')
            s.body.append(f'<circle cx="{x + 28}" cy="{y + 30}" r="3.5" fill="{col}"/>')
            s.body.append(s.t(x + 40, y + 34.5, label, 'JBM', 600, 11.5, col, ls=1.2))
            inner_w = len(items) * step
            ix = x + (pw - inner_w) / 2 + (step - ISZ) / 2
            for k, (ic, name) in enumerate(items):
                n += 1
                svg = load_icon(ic, f'i{ic}_')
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


def fetch_stats():
    q = '''query($login:String!){ user(login:$login){
        createdAt followers{totalCount}
        contributionsCollection{ contributionCalendar{ totalContributions } totalCommitContributions totalPullRequestContributions }
        repositories(first:100, ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false){
          totalCount nodes{ stargazerCount
            languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } } }
        pullRequests(states:MERGED){ totalCount } } }'''
    u = gql(q, {'login': USER})['user']
    langs = {}
    for repo in u['repositories']['nodes']:
        for e in repo['languages']['edges']:
            n = e['node']['name']
            if n in IGNORE_LANGS:
                continue
            langs.setdefault(n, [0, e['node']['color'] or TEXT3])[0] += e['size']
    stars = sum(r['stargazerCount'] for r in u['repositories']['nodes'])
    return dict(contrib=u['contributionsCollection']['contributionCalendar']['totalContributions'],
                commits=u['contributionsCollection']['totalCommitContributions'],
                prs=u['pullRequests']['totalCount'], repos=u['repositories']['totalCount'],
                stars=stars, followers=u['followers']['totalCount'], langs=langs)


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
             (f"{d['prs']:,}", 'Merged pull requests'), (f"{d['repos']}", 'Public repositories'),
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
    b.append(f'<circle cx="{RX + 28}" cy="30" r="3.5" fill="{EMER}"/>' + s.t(RX + 40, 34.5, 'TOP LANGUAGES · PUBLIC REPOS', 'JBM', 600, 11.5, EMER, ls=1.2))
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
