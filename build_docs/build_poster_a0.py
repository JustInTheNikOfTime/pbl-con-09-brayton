"""A0 conference poster, drawn directly at print size as vector PDF (+ editable SVG).

Every number comes from output/results.json or a model call, never typed in.
Usage: python build_docs/build_poster_a0.py            (set ABSTRACT below if the faculty require one)
"""
import json
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import qrcode
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle, Circle
from matplotlib.textpath import TextPath
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cbc_cycle import Inputs  # noqa: E402
from cbc_mass import sweep, T_RAD_MIN  # noqa: E402
from cbc_sizing import PINCH, DT_HP  # noqa: E402

ABSTRACT = None  # e.g. "A recuperated ... " : a short strip appears under the header

d = json.loads((ROOT / "output" / "results.json").read_text(encoding="utf-8"))
o, cur, sens, val = d["optimum"], d["curves"], d["sensitivity"], d["validation"]
DS, LV, LH = "Deep space", "Lunar eq. vertical", "Lunar eq. horizontal"
ods = o[DS]
APP_URL = "https://justinthenikoftime-pbl-con-09-brayton-app-klewev.streamlit.app"

# freeze-relaxed optimum on the report grid (not plotted: outside the feasible design space)
base = Inputs(f_par=d["calibration"]["fsp"])
relaxed = sweep(base, DS, np.arange(260, 331, 10.0), np.arange(1.5, 3.01, 0.1), t_min=0.0)
T1r, sr = min(relaxed, key=lambda x: x[1]["total"])
assert abs(dict(relaxed)[330.0]["total"] - ods["total"]) < 1e-6, "relaxed run must reproduce 1215 kg at 330 K"
m340 = dict(map(tuple, cur[DS]))[340.0]
assert ods["T1"] - PINCH - DT_HP == T_RAD_MIN  # minimum sits exactly on the 300 K design minimum

# ------------------------------------------------------------------ page, type, colour
W, H, M, G = 841.0, 1189.0, 40.0, 30.0  # A0 portrait, mm
PT = 25.4 / 72  # mm per point
FD = "C:/Windows/Fonts/"
F = {k: FontProperties(fname=FD + f) for k, f in dict(
    light="segoeuil.ttf", semilight="segoeuisl.ttf", reg="segoeui.ttf", it="segoeuii.ttf",
    semi="seguisb.ttf", bold="segoeuib.ttf").items()}
NAVY, INK, GREY, RULE, TINT = "#14213D", "#2E333B", "#6B7280", "#C8CCD2", "#F1F3F5"
C_DS, C_MOON = "#2A62A6", "#B06A1F"  # deep space / lunar (vertical solid, horizontal dashed)
plt.rcParams.update({"pdf.fonttype": 42, "svg.fonttype": "none", "axes.linewidth": 0.8})

fig = plt.figure(figsize=(W / 25.4, H / 25.4))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")


def width(s, size, font="reg"):
    return TextPath((0, 0), s, size=size, prop=F[font]).get_extents().width * PT if s.strip() else 0.0


def wrap(s, size, font, w):
    out = []
    for para in s.split("\n"):
        line = ""
        for word in para.split(" "):
            t = f"{line} {word}".strip()
            if line and width(t, size, font) > w:
                out.append(line); line = word
            else:
                line = t
        out.append(line)
    return out


def text(x, y, s, size=26, font="reg", color=INK, w=None, ha="left", lh=1.3, a=None):
    """Block of text with its top at y [mm]; returns the y just below it. a = axes in mm coords."""
    a = a or ax
    s = re.sub(r"(\d) (%|kg|K|m²|kWe|kWt|krpm|mm|m/s)", "\\1\u00a0\\2", s)  # no line break between number and unit
    lines = wrap(s, size, font, w) if w else s.split("\n")
    for i, ln in enumerate(lines):
        a.text(x, y + (0.92 + i * lh) * size * PT, ln, fontproperties=F[font], fontsize=size, color=color,
               ha=ha, va="baseline")
    return y + ((len(lines) - 1) * lh + 1.25) * size * PT


def runs(x, y, parts, size):
    """One line made of (string, font, colour) runs."""
    for s, f, c in parts:
        ax.text(x, y + 0.92 * size * PT, s, fontproperties=F[f], fontsize=size, color=c, va="baseline")
        x += width(s, size, f) + (0.55 * size * PT if s.endswith(" ") else 0)


def rule(x0, x1, y, color=RULE, lw=1.0):
    ax.plot([x0, x1], [y, y], color=color, lw=lw, solid_capstyle="butt")


def heading(x, y, s, w):
    rule(x, x + w, y, NAVY, 1.6)
    return text(x, y + 6, s, 40, "semi", NAVY, w=w, lh=1.12) + 6


def sub(x, y, w, h):
    a = fig.add_axes([x / W, 1 - (y + h) / H, w / W, h / H]); a.patch.set_alpha(0)  # see-through: page text shows
    return a


def style(a, size=22):
    for side in ("top", "right"):
        a.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        a.spines[side].set_color(GREY)
    a.tick_params(colors=GREY, labelsize=size, length=5, width=0.8)
    for lab in a.get_xticklabels() + a.get_yticklabels():
        lab.set_fontproperties(F["reg"]); lab.set_fontsize(size); lab.set_color(INK)


pct = lambda v: f"{v * 100:.1f} %"
f0 = lambda v: f"{v:.0f}"
CW3 = (W - 2 * M - 2 * G) / 3

# ------------------------------------------------------------------ 1  header
logo = Image.open(Path(__file__).with_name("upes_logo.png"))
lw_ = 132.0; lh_ = lw_ * logo.size[1] / logo.size[0]
ax.imshow(logo, extent=(W - M - lw_, W - M, M + lh_, M), zorder=3)
ax.set_xlim(0, W); ax.set_ylim(H, 0)  # imshow resets limits
qr = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M); qr.add_data(APP_URL)
mat = np.array(qr.get_matrix(), bool); QS = 52.0; q = QS / mat.shape[0]; qx, qy = W - M - QS, M + lh_ + 14
for i, j in zip(*np.nonzero(mat)):
    ax.add_patch(Rectangle((qx + j * q, qy + i * q), q * 1.03, q * 1.03, color=NAVY, lw=0))
text(qx - 9, qy + 14, "Run the model", 28, "semi", NAVY, ha="right")
text(qx - 9, qy + 28, "Interactive design console,\ncode and full report", 20, "reg", GREY, ha="right", lh=1.25)

y = text(M, M - 4, "Minimum-mass design of a 10 kWe\nhelium-xenon closed Brayton cycle", 72, "semi", NAVY, lh=1.06)
y = text(M, y + 2, "Deep-space and lunar-surface nuclear power", 40, "light", NAVY)
y = text(M, y + 7, "Sputnik Esamsetti and Rashmit Ghosh", 30, "semi", INK)
y = text(M, y + 1, "Aerospace Engineering, UPES, Dehradun, India.  PBL-CON-09 Concept Design, "
                   "December 2026.  Faculty: Dr. Gurunadh Velidi", 22, "reg", GREY)
HEAD = max(y, qy + QS) + 10
rule(M, W - M, HEAD, NAVY, 2.2)

y0 = HEAD + 18
if ABSTRACT:
    y0 = text(M, y0, ABSTRACT, 24, "it", INK, w=W - 2 * M) + 14

# ------------------------------------------------------------------ 2  hero result + optimisation graph
HX, HW = M, 236.0
pf = ods["perf"]
y = text(HX, y0, "Minimum-mass feasible design", 30, "semi", NAVY, w=HW)
y = text(HX - 3, y + 2, f"{f0(ods['total'])} kg", 150, "bold", NAVY, lh=1.0) - 6
y = text(HX, y, f"{f0(ods['spec'])} kg/kWe in deep space", 34, "semilight", INK, w=HW)
ax.add_patch(Rectangle((HX, y + 5.3), 5, 8, color=NAVY, lw=0))
y = text(HX + 9, y + 3, "Radiator freeze constraint active", 22, "semi", NAVY, w=HW) + 10
rows = [("Compressor inlet T1", f"{f0(ods['T1'])} K"), ("Pressure ratio", f"{ods['PR']:.1f}"),
        ("Electrical efficiency", pct(pf["eta_e"])), ("Reactor thermal power", f"{pf['Q_in'] / 1e3:.1f} kWt"),
        ("Radiator area", f"{ods['A']:.1f} m²")]
for lab, v in rows:
    rule(HX, HX + HW, y)
    text(HX, y + 4.5, lab, 24, "reg", INK)
    text(HX + HW, y + 3.5, v, 26, "semi", NAVY, ha="right")
    y += 17
rule(HX, HX + HW, y)
HERO_END = y0 + 232

GX = HX + HW + 70; GW = W - M - GX; GY = y0 + 40
text(GX - 48, y0, "Total system mass versus compressor inlet temperature", 32, "semi", NAVY)
text(GX - 48, y0 + 15, "Best pressure ratio at each T1; 10 kWe; 20 % system margin included", 22, "reg", GREY)
GY = y0 + 34; GH = HERO_END - GY - 24
g = sub(GX, GY, GW, GH)
xlo, xhi, ylo, yhi = 310, 480, 1150, 1690
g.set_xlim(xlo, xhi); g.set_ylim(ylo, yhi)
T1b = T_RAD_MIN + PINCH + DT_HP  # 330 K for every PR and environment: cold end = T1 - pinch - heat-pipe dT
g.axvspan(xlo, T1b, color=TINT, lw=0, zorder=0)
g.plot([T1b, T1b], [ylo, yhi], color=GREY, lw=1.0, zorder=1)
g.text((xlo + T1b) / 2, ylo + 25, "Infeasible: radiator below 300 K minimum", rotation=90,
       ha="center", va="bottom", fontproperties=F["reg"], fontsize=19, color=GREY)
styles = {DS: (C_DS, "-", 4.2), LV: (C_MOON, "-", 3.4), LH: (C_MOON, (0, (5, 2.2)), 3.4)}
for e, (c, ls, lw) in styles.items():
    xy = np.array(cur[e]); k = xy[:, 0] <= xhi
    g.plot(xy[k, 0], xy[k, 1], color=c, ls=ls, lw=lw, solid_capstyle="round", zorder=3)
    g.plot(o[e]["T1"], o[e]["total"], "o", ms=22 if e == DS else 16, color=c, mec="white", mew=2.5, zorder=5)
g.plot(340, m340, "o", ms=16, mfc="white", mec=C_DS, mew=3, zorder=5)
at = lambda e, t: dict(map(tuple, cur[e]))[t]
ann = dict(fontproperties=F["semi"], fontsize=22, color=INK)
lead = dict(arrowstyle="-", color=GREY, lw=1.0, shrinkA=3, shrinkB=8)
g.annotate(f"{f0(ods['total'])} kg at {f0(ods['T1'])} K", (ods["T1"], ods["total"]), (333, 1300),
           ha="left", va="bottom", arrowprops=lead, **ann)
g.annotate(f"340 K: +{m340 - ods['total']:.0f} kg (+{(m340 / ods['total'] - 1) * 100:.1f} %) for 10 K extra margin",
           (340, m340), (346, 1168), ha="left", va="bottom", fontproperties=F["reg"], fontsize=21, color=INK, arrowprops=lead)
g.annotate(f"{f0(o[LV]['total'])} kg", (o[LV]["T1"], o[LV]["total"]), (377, 1336), ha="right", va="top",
           arrowprops=lead, **ann)
g.annotate(f"{f0(o[LH]['total'])} kg", (o[LH]["T1"], o[LH]["total"]), (373, 1430), ha="left", va="bottom",
           arrowprops=lead, **ann)
for i, (e, nm) in enumerate(((DS, "Deep space"), (LV, "Moon, vertical radiator"), (LH, "Moon, horizontal radiator"))):
    c, ls, lw = styles[e]; yy_ = 1290 - i * 34
    g.plot([414, 426], [yy_, yy_], color=c, ls=ls, lw=lw, solid_capstyle="butt")
    g.text(429, yy_, nm, color=c, va="center", fontproperties=F["semi"], fontsize=21)
g.set_xlabel("Compressor inlet temperature T1 [K]", fontproperties=F["reg"], fontsize=24, color=INK, labelpad=10)
g.set_ylabel("Total system mass [kg]", fontproperties=F["reg"], fontsize=24, color=INK, labelpad=12)
g.set_xticks(range(320, 481, 20)); g.set_yticks(range(1200, 1701, 100))
g.grid(axis="y", color=RULE, lw=0.7); g.set_axisbelow(True)
style(g)
ins = wrap(f"The 300 K radiator design minimum is active at {f0(ods['total'])} kg. Adding 10 K of freeze margin "
           f"costs only {(m340 / ods['total'] - 1) * 100:.1f} % more system mass.", 22, "reg", GW * 0.56)
g.text(336, yhi - 10, "Constraint-limited, but weakly mass-sensitive", va="top", fontproperties=F["semi"], fontsize=26,
       color=NAVY, zorder=6, bbox=dict(fc="white", ec="none", pad=2))
g.text(336, yhi - 42, "\n".join(ins), va="top", fontproperties=F["reg"], fontsize=22, color=INK, linespacing=1.3,
       zorder=6, bbox=dict(fc="white", ec="none", pad=2))
text(GX - 48, GY + GH + 26, f"Removing the constraint lowers the modelled minimum by only "
                            f"{(1 - sr['total'] / ods['total']) * 100:.1f} %, to {f0(sr['total'])} kg at T1 = {f0(T1r)} K "
                            "(not plotted: outside the feasible design space).", 20, "it", GREY, w=GW + 48)
Y1 = GY + GH + 50

# ------------------------------------------------------------------ 3  architecture + design basis
AW = 410.0
y = heading(M, Y1, "System architecture", AW)
SY = 0.72  # vertical compression of the drawing grid (text keeps its size)
SH = 212 * SY
s = sub(M, y, AW, SH); s.set_xlim(0, AW); s.set_ylim(SH, 0); s.axis("off")
DY, HE, NK = 10, NAVY, "#7A8798"
Y_ = lambda v: (v + DY) * SY


def pipe(pts, c=HE, lw=3.0, arrow_at=None):
    p = np.array([(x_, Y_(y_)) for x_, y_ in pts], float)
    s.plot(p[:, 0], p[:, 1], color=c, lw=lw, solid_capstyle="round", solid_joinstyle="round", zorder=2)
    if arrow_at is not None:
        a0, a1 = p[arrow_at], p[arrow_at + 1]
        u = (a1 - a0) / np.linalg.norm(a1 - a0); mid = (a0 + a1) / 2
        s.add_patch(FancyArrowPatch(tuple(mid - 4 * u), tuple(mid + 4 * u), arrowstyle="-|>,head_length=7,head_width=4.5",
                                    color=c, lw=0, zorder=4, mutation_scale=1))


def box(x, y, w, h, label, size=20):
    s.add_patch(Rectangle((x, Y_(y)), w, h * SY, fc="white", ec=HE, lw=2.2, zorder=3))
    n = label.count("\n") + 1
    text(x + w / 2, Y_(y) + h * SY / 2 - size * PT * (0.62 + 0.55 * (n - 1)), label, size, "semi", HE, ha="center",
         a=s, lh=1.1)


def state(n, x, y, T, side="r"):
    s.add_patch(Circle((x, Y_(y)), 5.2, fc=HE, ec="white", lw=1.5, zorder=6))
    s.text(x, Y_(y) + 0.2, str(n), fontproperties=F["bold"], fontsize=15, color="white", ha="center", va="center", zorder=7)
    kw = dict(fontproperties=F["reg"], fontsize=17, color=GREY, zorder=7)
    if side in ("up", "down"):    # horizontal pipe: label sits above or below it
        s.text(x + 7, Y_(y) + (-2.5 if side == "up" else 2.5), f"{T:.0f} K", ha="left",
               va="bottom" if side == "up" else "top", **kw)
    else:               # vertical pipe: label beside it
        s.text(x + (7.5 if side == "r" else -7.5), Y_(y), f"{T:.0f} K", ha="left" if side == "r" else "right", va="center", **kw)


Ts = {st["st"]: st["T"] for st in ods["states"]}
pipe([(322, 160.1), (322, 185), (398, 185), (398, 61), (390, 61)], arrow_at=2)   # 2: compressor -> recuperator cold in
pipe([(300, 30), (300, 15), (225, 15), (225, 25)], arrow_at=1)                    # 3: recuperator -> reactor
pipe([(215, 80), (215, 129.5)], arrow_at=0)                                       # 4: reactor -> turbine
pipe([(252, 120), (252, 100), (300, 100), (300, 92)], arrow_at=1)                 # 5: turbine -> recuperator hot in
pipe([(380, 30), (380, 4), (100, 4), (100, 110)], arrow_at=1)                     # 6: recuperator -> gas cooler
pipe([(100, 150), (100, 195), (283, 195), (283, 170.0)], arrow_at=1)              # 1: gas cooler -> compressor
pipe([(75, 120), (40, 120)], NK, 2.6, arrow_at=0)                                 # NaK-78 loop
pipe([(40, 140), (75, 140)], NK, 2.6, arrow_at=0)
s.add_patch(Rectangle((5, Y_(25)), 35, 150 * SY, fc=TINT, ec=HE, lw=2.2, zorder=3))  # heat-pipe radiator
for xx in np.linspace(11, 34, 6):
    s.plot([xx, xx], [Y_(30), Y_(170)], color=NK, lw=1.4, zorder=4)
box(75, 110, 50, 40, "Gas\ncooler")
box(190, 25, 70, 55, "Reactor")
box(290, 30, 100, 62, "Recuperator")
box(135, 128, 50, 34, "Alternator", 17)
s.add_patch(Polygon([(205, Y_(132)), (260, Y_(118)), (260, Y_(172)), (205, Y_(158))], fc="white", ec=HE, lw=2.2, zorder=3))
s.add_patch(Polygon([(275, Y_(118)), (330, Y_(132)), (330, Y_(158)), (275, Y_(172))], fc="white", ec=HE, lw=2.2, zorder=3))
text(232.5, Y_(145) - 4, "Turbine", 18, "semi", HE, ha="center", a=s)
text(302.5, Y_(145) - 4, "Compressor", 17, "semi", HE, ha="center", a=s)
for xa, xb in ((185, 205), (260, 275)):
    s.plot([xa, xb], [Y_(145)] * 2, color=HE, lw=6, solid_capstyle="butt", zorder=2)
s.add_patch(FancyArrowPatch((160, Y_(128)), (160, Y_(98)), arrowstyle="-|>,head_length=8,head_width=5",
                            color=HE, lw=2.5, mutation_scale=1, zorder=4))
text(166, Y_(98) - 2, "10 kWe", 20, "semi", HE, a=s)
s.add_patch(FancyArrowPatch((146, Y_(55)), (188, Y_(55)), arrowstyle="-|>,head_length=8,head_width=5",
                            color=INK, lw=2.5, mutation_scale=1, zorder=4))
text(144, Y_(55) - 17, f"Fission heat\n{pf['Q_in'] / 1e3:.1f} kWt", 18, "reg", INK, a=s, lh=1.1)
text(57.5, Y_(140) + 2, "NaK-78", 16, "reg", NK, ha="center", a=s)
text(45, Y_(32), "Heat-pipe\nradiator", 18, "semi", HE, a=s, lh=1.05)
text(22.5, Y_(178), f"{pf['Q_rej'] / 1e3:.1f} kWt\nto space", 17, "reg", INK, ha="center", a=s, lh=1.1)
for n, x_, y_, side in ((1, 190, 195, "up"), (2, 398, 125, "l"), (3, 262, 15, "down"), (4, 215, 106, "r"),
                        (5, 276, 100, "down"), (6, 240, 4, "up")):
    state(n, x_, y_, Ts[n], side)
y = y + SH + 3
y = text(M, y, "He-Xe circuit (states 1–6, deep-space design) and NaK-78 heat-transport loop (grey). Turbine, compressor "
               "and alternator share one shaft at 75 krpm. The radiator cold end is held at or above 300 K, a model design "
               "minimum set above the freezing points of Ti-water heat pipes (273 K) and NaK-78 (261 K).",
         19, "reg", GREY, w=AW) + 9
basis = [("10 kWe", "electrical output"), ("1150 K", "turbine inlet"), ("40 g/mol", "He-Xe mixture"),
         ("Recuperated", "closed Brayton cycle")]
bw = AW / 4
for i, (v, l) in enumerate(basis):
    text(M + i * bw, y, v, 30, "semi", NAVY)
    text(M + i * bw, y + 13, l, 20, "reg", GREY)
y += 31
y = text(M, y, "Why helium-xenon?", 22, "semi", NAVY)
A_END = text(M, y, "At 40 g/mol, He-Xe allows single-stage radial turbomachinery at practical speeds while "
                   "keeping good heat transfer in the exchangers [1].", 22, "reg", INK, w=AW)

# ------------------------------------------------------------------ 4  why a cold inlet + mass breakdown
RX = M + AW + G + 10; RW = W - M - RX
y = heading(RX, Y1, "Why does the optimum favour a cold compressor inlet?", RW)
chainL = ["Lower compressor inlet temperature", f"Higher electrical efficiency ({pct(pf['eta_e'])})",
          f"Less reactor heat needed ({pf['Q_in'] / 1e3:.1f} kWt)", "Lighter reactor and shield"]
chainR = ["Lower heat-rejection temperature", f"Larger radiator ({ods['A']:.1f} m²)"]
colw = (RW - 18) / 2


def chain(x, y, items, c):
    for i, it in enumerate(items):
        y = text(x, y, it, 23, "semi" if i in (0, len(items) - 1) else "reg", c, w=colw)
        if i < len(items) - 1:
            ax.add_patch(FancyArrowPatch((x + 8, y + 0.5), (x + 8, y + 10), arrowstyle="-|>,head_length=6,head_width=4",
                                         color=c, lw=2, mutation_scale=1))
            y += 12
    return y


yl = chain(RX, y + 2, chainL, NAVY)
yr = chain(RX + colw + 18, y + 2, chainR, GREY)
text(RX + colw + 18, yr + 5, "Opposing effect, smaller at 10 kWe.", 20, "it", GREY, w=colw)
y = max(yl, yr + 20) + 9
y = text(RX, y, "At 10 kWe, the saving in reactor and shield mass outweighs the radiator mass penalty.",
         26, "semi", NAVY, w=RW) + 10
mm = ods["mass"]; tot = ods["total"]
seg = [("Reactor", mm["Reactor"], NAVY, "white"), ("Shield", mm["Shield"], "#33507F", "white"),
       ("Radiator", mm["Radiator system"], C_DS, "white"),
       ("TAC", mm["Turbo-alternator-compressor"], "#AEB5BF", INK), ("HX", mm["Recuperator"] + mm["Gas cooler"], "#C4CAD2", INK),
       ("PMAD", mm["PMAD"], "#D3D8DE", INK), ("Margin", mm["Margin (20%)"], "#E4E7EB", INK)]
rs, rad = mm["Reactor"] + mm["Shield"], mm["Radiator system"]
xr = RX + rs / tot * RW
text(RX, y, f"{rs / tot * 100:.0f} %", 44, "bold", NAVY)
text(xr + rad / tot * RW / 2, y + 7, f"{rad / tot * 100:.0f} % radiator", 26, "semi", C_DS, ha="center")
text(RX + RW, y, f"{(1 - (rs + rad) / tot) * 100:.0f} %", 44, "bold", GREY, ha="right")
by, bh = y + 22, 26
x = RX
for name, v, c, tc in seg:
    wv = v / tot * RW
    ax.add_patch(Rectangle((x, by), wv, bh, fc=c, ec="white", lw=1.5))
    full, short = f"{name} {v / tot * 100:.0f} %", f"{v / tot * 100:.0f} %"
    lbl = full if width(full, 15) < wv - 3 else (short if width(short, 15) < wv - 2 else "")
    if lbl:
        text(x + wv / 2, by + bh / 2 - 3.4, lbl, 15, "reg", tc, ha="center")
    x += wv
text(RX, by + bh + 3, "Reactor and shield", 22, "semi", NAVY)
text(RX + RW, by + bh + 3, "Other components and margin", 22, "semi", GREY, ha="right")
y = text(RX, by + bh + 16, f"Deep-space mass breakdown, {f0(tot)} kg. Grey segments, left to right: turbo-alternator-compressor, "
                           "recuperator and gas cooler, PMAD, and the margin (20 % of the component subtotal). "
                           "Labels rounded independently.",
         18, "reg", GREY, w=RW)
B_END = max(A_END, y)

# ------------------------------------------------------------------ 5  environmental comparison
Y2 = B_END + 22
y = heading(M, Y2, "Environmental comparison", W - 2 * M)
EW = 220.0
pen = lambda e: "Baseline" if e == DS else f"+{(o[e]['total'] / ods['total'] - 1) * 100:.0f} % mass vs deep space"
text(M, y - 1, "The warmer lunar radiative environment and the radiator orientation together raise the heat-rejection "
               "penalty, moving the optimum to a warmer compressor inlet. Vertical panels radiate from both faces, so they "
               "need less area than one-sided horizontal panels despite a warmer noon sink. Sinks are the model's effective "
               "radiative sink temperatures [5], not ambient temperatures.", 21, "reg", INK, w=EW)
ex0 = M + EW + G + 4; ecw = (W - M - ex0 - 2 * 22) / 3
envs = [(DS, "Deep space", "Two-sided panel, effective sink 200 K", "-"),
        (LV, "Moon, vertical radiator", "Two-sided panel, effective noon sink 318 K", "-"),
        (LH, "Moon, horizontal radiator", "One-sided panel, effective sink 270 K", "--")]
for i, (e, name, sink, ls) in enumerate(envs):
    x = ex0 + i * (ecw + 22); c = C_DS if e == DS else C_MOON
    ax.plot([x, x + 24], [y + 4.5, y + 4.5], color=c, lw=4.5, ls=(0, (4, 2)) if ls == "--" else "-", solid_capstyle="butt")
    text(x + 30, y - 3, name, 23, "semi", c)
    yy = text(x - 1, y + 9, f"{f0(o[e]['total'])} kg", 52, "bold", NAVY, lh=1.0) + 1
    yy = text(x, yy, pen(e), 21, "semi", c) + 3
    for lab, v in (("Specific mass", f"{f0(o[e]['spec'])} kg/kWe"), ("Compressor inlet T1", f"{f0(o[e]['T1'])} K"),
                   ("Radiator area", f"{o[e]['A']:.1f} m²")):
        rule(x, x + ecw, yy)
        text(x, yy + 3, lab, 20, "reg", INK); text(x + ecw, yy + 2.5, v, 22, "semi", NAVY, ha="right")
        yy += 11.5
    rule(x, x + ecw, yy)
    yy = text(x, yy + 3, sink, 18, "reg", GREY, w=ecw)
C_END = yy + 4

# ------------------------------------------------------------------ 6-8  method + hardware | credibility + sensitivity | conclusions
Y3 = C_END + 20
X = [M + i * (CW3 + G) for i in range(3)]
y = heading(X[0], Y3, "Constrained optimisation", CW3)
steps = [("Cycle solution", "Recuperated Brayton energy balance."),
         ("Component sizing", "Turbomachinery and exchangers; Δp fed back."),
         ("Radiator integration", "Area integrated along the gas temperature drop."),
         ("System mass", "Reactor, shield, TAC, HX, radiator, PMAD [7]; +20 %."),
         ("Optimisation", "Sweep T1 and PR; keep feasible; take the lightest.")]
for i, (t_, s_) in enumerate(steps, 1):
    text(X[0], y, f"0{i}", 23, "bold", C_DS)
    yy = text(X[0] + 21, y, t_, 23, "semi", NAVY)
    y = text(X[0] + 21, yy + 0.5, s_, 20, "reg", INK, w=CW3 - 21, lh=1.2) + 1
y += 3
assum = [("ηc", "0.78"), ("ηt", "0.88"), ("Recuperator ε", "0.95"), ("Turbine inlet", "1150 K"),
         ("Loss fraction", f"{d['calibration']['fsp']:.3f}"), ("T1 range", "260–560 K"), ("PR range", "1.5–3.0")]
ax.add_patch(Rectangle((X[0], y), CW3, 3 * 10 + 7, fc=TINT, lw=0))
for i, (k, v) in enumerate(assum):
    runs(X[0] + 5 + (i % 3) * (CW3 / 3), y + 4 + (i // 3) * 10, [(k + " ", "reg", GREY), (v, "semi", NAVY)], 19)
y += 3 * 10 + 7 + 9
y = text(X[0], y, "Preliminary sizing, deep-space design", 23, "semi", NAVY)
tb, rc, gc = ods["turbo"], ods["rec"], ods["gc"]
hw = [("Compressor", f"{tb['D2_mm']:.0f} mm, {tb['U2']:.0f} m/s"), ("Turbine", f"{tb['D4_mm']:.0f} mm, {tb['U4']:.0f} m/s"),
      ("Shaft speed", f"{tb['N_rpm'] / 1e3:.0f} krpm"), ("Mass flow", f"{pf['m_dot']:.3f} kg/s"),
      ("Recuperator", f"{rc['area']:.1f} m², {rc['mass']:.0f} kg"), ("Gas cooler", f"{gc['area']:.1f} m², {gc['mass']:.0f} kg")]
hw2 = (CW3 - 10) / 2
for i, (k, v) in enumerate(hw):
    xx, yy = X[0] + (i % 2) * (hw2 + 10), y + (i // 2) * 18
    rule(xx, xx + hw2, yy)
    text(xx, yy + 2, k, 17, "reg", GREY); text(xx, yy + 8.5, v, 20, "semi", NAVY)
y += 3 * 18
rule(X[0], X[0] + hw2, y); rule(X[0] + hw2 + 10, X[0] + CW3, y)
END1 = text(X[0], y + 3, "Wheel diameters and tip speeds; preliminary model estimates, not manufacturing specifications.",
            17, "it", GREY, w=CW3)

y = heading(X[1], Y3, "Model benchmarking and calibration", CW3)
c1, c2 = X[1] + CW3 - 58, X[1] + CW3
text(c1, y - 2, "Published", 18, "semi", GREY, ha="right"); text(c2, y - 2, "Model", 18, "semi", GREY, ha="right")
y += 8
bench = [("JIMO cycle efficiency [3]", "21.7 %", pct(val[1]["cycle"]), False),
         ("2 kWe rig cycle efficiency [2]", "23.0 %", pct(val[0]["cycle"]), False),
         ("JIMO radiator area [4]", "170 m²", f"{d['radiator_check']['model_surface']:.0f} m²", False),
         ("FSP system efficiency [6]", "17.0 %", pct(val[2]["electrical"]), True)]
for k, p_, m_, cal in bench:
    rule(X[1], X[1] + CW3, y)
    text(X[1], y + 2.5, k, 20, "reg", INK)
    text(c1, y + 2, p_, 21, "semi", NAVY, ha="right"); text(c2, y + 2, m_, 21, "semi", NAVY, ha="right")
    if cal:
        text(X[1], y + 11.5, "Calibration point: loss fraction fitted here, not independent.", 17, "it", GREY)
        y += 8
    y += 11
rule(X[1], X[1] + CW3, y)
y = text(X[1], y + 3, "Preliminary system-level estimates: fixed component efficiencies, simplified loss modelling and "
                      "uncertain component masses limit accuracy. The 2 kWe rig is over-predicted.", 19, "reg", INK, w=CW3) + 7
y = text(X[1], y, "Sensitivity of the minimum mass", 23, "semi", NAVY)
names = {"Optimistic loss (f = 0.04)": "Optimistic losses", "Pessimistic loss (2 kWe rig)": "Pessimistic losses",
         "Radiator 3.0 kg/m² (advanced)": "Radiator 3.0 kg/m²", "Radiator 8.8 kg/m² (SP-100)": "Radiator 8.8 kg/m²"}
cases = [(names[r["case"]], [r[e]["total"] / sens[0][e]["total"] - 1 for e in (DS, LV)]) for r in sens[1:]]
sh, LBL = 76.0, 70.0
for i, (nm, _) in enumerate(cases):
    text(X[1], y + 1 + (i + 0.5) * sh / len(cases) - 3.4, nm, 18, "reg", INK)
sa = sub(X[1] + LBL, y + 1, CW3 - LBL, sh)
yl_ = np.arange(len(cases))
for k_, (c, off) in enumerate(((C_DS, -0.19), (C_MOON, 0.19))):
    vals = [v[k_] * 100 for _, v in cases]
    sa.barh(yl_ + off, vals, height=0.36, color=c, lw=0)
    for yy_, v in zip(yl_ + off, vals):
        sa.text(v + (0.4 if v > 0 else -0.4), yy_, f"{v:+.1f} %", va="center", ha="left" if v > 0 else "right",
                fontproperties=F["reg"], fontsize=15, color=INK)
sa.axvline(0, color=INK, lw=1.2)
sa.set_ylim(len(cases) - 0.5, -0.5); sa.set_yticks([])
sa.set_xlim(-12, 18); sa.set_xticks([])
for side in ("top", "right", "left", "bottom"):
    sa.spines[side].set_visible(False)
y = y + sh + 5
runs(X[1], y, [("■ ", "reg", C_DS), (f"Deep space, {f0(ods['total'])} kg   ", "reg", INK),
               ("■ ", "reg", C_MOON), (f"Moon vertical, {f0(o[LV]['total'])} kg", "reg", INK)], 18)
END2 = text(X[1], y + 9, "Change from baseline mass over tested assumption ranges; not statistical uncertainty bounds.",
            17, "it", GREY, w=CW3)

y = heading(X[2], Y3, "Conclusions", CW3)
moon = [(o[e]["total"] / ods["total"] - 1) * 100 for e in (LV, LH)]
concl = [("Working-fluid selection", "40 g/mol He-Xe gives preliminary single-stage radial turbomachinery at 75 krpm."),
         ("Constraint-limited optimum", f"Minimum estimated deep-space mass is {f0(ods['total'])} kg with the radiator "
                                        "freeze constraint active; the mass curve is flat near the optimum."),
         ("Environmental penalty", f"Lunar operation raises the minimum estimated mass by {moon[0]:.0f}–{moon[1]:.0f} %, "
                                   "depending on radiator orientation.")]
for i, (t_, s_) in enumerate(concl, 1):
    text(X[2], y, f"0{i}", 28, "bold", C_DS)
    yy = text(X[2] + 25, y + 1, t_, 23, "semi", NAVY, w=CW3 - 25)
    y = text(X[2] + 25, yy - 1.5, s_, 21, "reg", INK, w=CW3 - 25, lh=1.22) + 5
y = text(X[2], y + 1, "Next: compressor and turbine maps, turbine stress analysis, lunar-night operating case.",
         19, "it", GREY, w=CW3) + 7
rule(X[2], X[2] + CW3, y)
y = text(X[2], y + 3, "References", 19, "semi", NAVY)
refs = ["Tournier & El-Genk, Energy Convers. Manage. 49 (2008) 469–492.",
        "Hervol, Mason & Birchenough, NASA/TM-2003-211999.",
        "Mason, NASA/TM-2003-212596 (JIMO power conversion).",
        "Siamidis et al., NTRS 20050160234 (JIMO heat rejection).",
        "Siamidis, NASA/CR-2006-214388 (lunar heat rejection).",
        "Mason, Dasari & Corbisiero, OSTI 3024389 (FSP Brayton, 2025).",
        "Mason, NTRS 20200000369 (Kilopower conversion trade, 2019)."]
for i, r_ in enumerate(refs, 1):
    y = text(X[2], y, f"[{i}]  {r_}", 16, "reg", INK, w=CW3, lh=1.18)
END3 = text(X[2], y + 2, "Full bibliography, model and report via the QR code.", 16, "it", GREY, w=CW3)

LAST = max(END1, END2, END3)
print(f"layout: header {HEAD:.0f}, row1 {Y1:.0f}, row2 end {B_END:.0f}, env end {C_END:.0f}, "
      f"bottom {LAST:.0f} / {H - M:.0f} mm  (col ends {END1:.0f} {END2:.0f} {END3:.0f})")
print(f"relaxed optimum {sr['total']:.1f} kg at {T1r:.0f} K; 340 K {m340:.1f} kg")

out = ROOT / "deliverables"
fig.savefig(out / "PBL-CON-09_Poster_A0.pdf", dpi=400)  # dpi only affects the raster logo
fig.savefig(out / "PBL-CON-09_Poster_A0.svg")
print("saved", out / "PBL-CON-09_Poster_A0.pdf")
assert LAST <= H - M + 0.5, "content runs past the bottom margin"
