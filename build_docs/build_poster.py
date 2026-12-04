"""IEEE-style A0 portrait poster (841 x 1189 mm) for PBL-CON-09; numbers from output/results.json.
Layout is written in A4 millimetres and scaled x4 (A0 = 4 x A4, same aspect), so it also prints exactly at A4.
usage: python build_poster.py <cbc_project dir>"""
import json
import sys
from pathlib import Path
from PIL import Image
import qrcode
from pptx import Presentation
from pptx.util import Mm, Pt
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

S = 4  # A4 -> A0
U = lambda mm: Mm(mm * S)
F = lambda pt: Pt(pt * S)

P = Path(sys.argv[1])
OUT = P / "output"
d = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
o = d["optimum"]
ENVS = list(o)
DS, LV, LH = ENVS

NAVY, ORANGE, GREY, LIGHT = RGBColor(0x1B, 0x2A, 0x41), RGBColor(0x5B, 0x6B, 0x7F), RGBColor(0x22, 0x22, 0x22), RGBColor(0xF2, 0xF2, 0xF2)  # ORANGE kept as a name: now a slate accent
WHITE, MID = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0x7F, 0x7F, 0x7F)
FONT = "Times New Roman"  # IEEE body face

prs = Presentation()
prs.slide_width, prs.slide_height = U(210), U(297)
s = prs.slides.add_slide(prs.slide_layouts[6])


def rect(x, y, w, h, fill=None, dashed=False):
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, U(x), U(y), U(w), U(h))
    r.shadow.inherit = False
    if fill:
        r.fill.solid(); r.fill.fore_color.rgb = fill; r.line.fill.background()
    else:
        r.fill.background(); r.line.color.rgb = MID; r.line.width = F(0.5)
        if dashed:
            r.line.dash_style = MSO_LINE.DASH


def text(x, y, w, h, paras, anchor=MSO_ANCHOR.TOP):
    """paras: list of (runs, opts); runs: list of (text, font dict); opts: align, bullet, space."""
    tf = s.shapes.add_textbox(U(x), U(y), U(w), U(h)).text_frame
    tf.word_wrap = True; tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = U(0.6); tf.margin_top = tf.margin_bottom = U(0.4)
    for i, (runs, opt) in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = opt.get("align", PP_ALIGN.JUSTIFY)
        p.space_after = F(opt.get("space", 2))
        if opt.get("bullet"):
            runs = [("• ", {"bold": True, "color": NAVY})] + runs
        for t, f in runs:
            r = p.add_run(); r.text = t
            r.font.name = f.get("font", FONT); r.font.size = F(f.get("size", 7.9)); r.font.bold = f.get("bold", False)
            r.font.italic = f.get("italic", False); r.font.color.rgb = f.get("color", GREY)
    return y + h


def md(line, size):
    """'**bold** plain' -> runs."""
    return [(seg, {"size": size, "bold": i % 2 == 1}) for i, seg in enumerate(line.split("**")) if seg]


def body(x, y, w, h, lines, size=7.9, bullets=False):
    return text(x, y, w, h, [(md(l, size), {"bullet": bullets, "space": 2}) for l in lines])


def heading(x, y, w, title):
    """Section title in navy with an orange rule underneath."""
    text(x, y, w, 6, [([(title.upper(), {"size": 10, "bold": True, "color": NAVY, "font": "Arial"})], {"align": PP_ALIGN.LEFT})],
         anchor=MSO_ANCHOR.BOTTOM)
    rect(x, y + 6.2, w, 0.45, NAVY)
    return y + 8.2


def image(x, y, w, name, caption):
    fp = OUT / f"{name}.png"
    iw, ih = Image.open(fp).size
    h = w * ih / iw
    s.shapes.add_picture(str(fp), U(x), U(y), U(w), U(h))
    return text(x, y + h, w, 6, [([(caption, {"size": 6.6})], {"align": PP_ALIGN.CENTER})]) + 0.5


def table(x, y, w, caption, rows, colw, size=6.8, rowh=3.9):
    """IEEE puts table captions above the table."""
    y = text(x, y, w, 6.5, [([(c, {"size": 6.6})], {"align": PP_ALIGN.CENTER, "space": 0}) for c in caption.split("\n")])
    nr, nc = len(rows), len(rows[0])
    gt = s.shapes.add_table(nr, nc, U(x), U(y), U(w), U(rowh * nr)).table
    for j, cw in enumerate(colw):
        gt.columns[j].width = U(w * cw / sum(colw))
    for i, row in enumerate(rows):
        gt.rows[i].height = U(rowh)
        for j, v in enumerate(row):
            c = gt.cell(i, j)
            c.margin_left = c.margin_right = U(0.6); c.margin_top = c.margin_bottom = U(0.15)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid(); c.fill.fore_color.rgb = NAVY if i == 0 else (LIGHT if i % 2 else WHITE)
            p = c.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            p.font.size = F(size)  # end-of-paragraph mark, else empty cells default to 18 pt
            r = p.add_run(); r.text = str(v) or " "; r.font.name = FONT; r.font.size = F(size)
            r.font.bold = i == 0 or str(row[0]).startswith("Total")
            r.font.color.rgb = WHITE if i == 0 else GREY
    return y + rowh * nr + 2.5


f0 = lambda v: f"{v:.0f}"
mass = o[DS]["mass"]
rs_share = (mass["Reactor"] + mass["Shield"]) / o[DS]["total"]
rad_share = mass["Radiator system"] / o[DS]["total"]
pr = [r for r in d["properties"] if r["M"] != 50]
val = d["validation"]
t = o[DS]["turbo"]
sens = d["sensitivity"]
rng = [r[e]["total"] / sens[0][e]["total"] - 1 for r in sens for e in (DS, LV)]
moon = [o[e]["total"] / o[DS]["total"] - 1 for e in (LV, LH)]

# ---------------- header: white, logo and QR slots, centred title block
logo = Path(__file__).with_name("upes_logo.png")
lw, lh = Image.open(logo).size
s.shapes.add_picture(str(logo), U(5), U(15.5 - 26 * lh / lw / 2), U(26), U(26 * lh / lw))
APP_URL = "https://justinthenikoftime-pbl-con-09-brayton-app-klewev.streamlit.app"
qr_png = Path(__file__).with_name("qr_app.png")
qrcode.make(APP_URL, border=1, box_size=20).save(qr_png)
s.shapes.add_picture(str(qr_png), U(181.5), U(2.5), U(21), U(21))
text(178, 23.6, 28, 4, [([("Run the model live", {"size": 6, "color": MID, "font": "Arial"})], {"align": PP_ALIGN.CENTER})])
text(33, 1.5, 144, 17, [([("Minimum-Mass Design of a 10 kWe Helium-Xenon Closed Brayton Cycle for Deep-Space and Lunar-Surface Nuclear Power",
                         {"size": 13.5, "bold": True, "color": NAVY, "font": "Arial"})], {"align": PP_ALIGN.CENTER})], anchor=MSO_ANCHOR.MIDDLE)
text(33, 19.5, 144, 5.5, [([("Sputnik Esamsetti, Rashmit Ghosh", {"size": 10.5, "bold": True})], {"align": PP_ALIGN.CENTER})])
text(33, 25, 144, 6, [([("UPES, Dehradun, India  ·  Aerospace Engineering  ·  PBL-CON-09 Concept Design  ·  December 2026",
                         {"size": 7.5, "italic": True, "color": MID})], {"align": PP_ALIGN.CENTER})])
rect(0, 31, 210, 0.9, NAVY)

# ---------------- three columns
M, G = 6, 5
CW = (210 - 2 * M - 2 * G) / 3
X1, X2, X3 = M, M + CW + G, M + 2 * (CW + G)
Y0 = 36
BOTTOM = 286

# ---- column 1: abstract, introduction, fluid, methods
y = text(X1, Y0, CW, 40, [(
    [("Abstract", {"bold": True, "italic": True}),
     (f"—A recuperated closed Brayton cycle (CBC) using a 40 g/mol He-Xe mixture was modelled, sized and mass-optimised for a 10 kWe space "
      f"reactor power system with a 1150 K turbine inlet. The recuperator and gas cooler were sized with laminar plate-fin correlations and their "
      f"pressure drops fed back into the cycle; the radiator area was integrated along the gas temperature drop. The minimum system mass is {f0(o[DS]['total'])} kg "
      f"({f0(o[DS]['spec'])} kg/kWe) in deep space and {f0(o[LV]['total'])} kg on the lunar equator with vertical radiators.", {"bold": True})],
    {"space": 2})])
y = text(X1, y, CW, 9, [([("Index Terms", {"size": 7.2, "bold": True, "italic": True}),
                          ("—closed Brayton cycle, He-Xe, space nuclear power, radiator, specific mass.", {"size": 7.2, "italic": True})], {})])

y = heading(X1, y, CW, "I. Introduction")
y = body(X1, y, CW, 44, [
    "Fission power is the only practical source of steady multi-kilowatt power far from the Sun and through the 354-hour lunar night. "
    "A CBC turns part of the reactor heat into electricity, and a radiator rejects the rest to space. NASA has tested a 2 kWe Brayton unit [3] "
    "and studied the cycle for JIMO [4] and Fission Surface Power [6].",
    "A space power system is judged on mass. Rejecting heat at a lower temperature raises efficiency, which shrinks the reactor and shield, but "
    "radiated power falls as T⁴, so the radiator grows. We sized that trade-off at 10 kWe.",
])

y = heading(X1, y, CW, "II. Working-Fluid Selection")
y = body(X1, y, CW, 22, [
    "Helium transfers heat best, but its low molar mass means many compressor stages. Adding xenon up to 40 g/mol raises the enthalpy rise per "
    f"stage tenfold, while conductivity falls by a factor of only {pr[0]['k']/pr[2]['k']:.1f} and Pr drops to about 0.2 [1], [2].",
])
y = table(X1, y, CW, "TABLE I\nHe-Xe Properties at 700 K (Chapman–Enskog Model)",
          [["M [g/mol]", "4.0", "15", "40", "83.8"],
           ["k [W/m·K]"] + [f"{r['k']:.3f}" for r in pr],
           ["c_p [J/kg·K]"] + [f0(2.5 * 8314.46 / r["M"]) for r in pr],
           ["Pr [–]"] + [f"{r['Pr']:.2f}" for r in pr]], [1.7, 1, 1, 1, 1])

y = heading(X1, y, CW, "III. Methods")
y = image(X1, y, CW, "schematic", "Fig. 1.  Recuperated CBC, states 1–6; NaK loop to a heat-pipe radiator.")
body(X1, y, CW, BOTTOM - y, [
    "Perfect monatomic gas, ηc = 0.78, ηt = 0.88, recuperator ε = 0.95, T4 = 1150 K; first-law closure asserted on every solve.",
    "Bearing, windage and leakage losses lumped as f = 0.073 of turbine power, calibrated to FSP 2025 [6].",
    "Plate-fin recuperator and gas cooler (Nu = 6.0, f·Re = 80); sized Δp fed back until the cycle converges.",
    "Balje Ns–Ds turbomachinery [9]; radiator A = ∫ṁc_p dT / [nεσ(T⁴ − T_s⁴)].",
    "T1 swept from 260 to 560 K and PR from 1.5 to 3.0, minimising reactor and shield [8], turbomachinery, heat exchangers, radiator, power electronics and 20 % margin.",
], size=7.6, bullets=True)

# ---- column 2: key finding, results
rect(X2, Y0, CW, 31, LIGHT)
rect(X2, Y0, 1.6, 31, NAVY)
text(X2 + 3, Y0, CW - 4, 31, [
    ([(f"{f0(o[DS]['total'])} kg for 10 kWe in deep space.", {"size": 12.5, "bold": True, "color": NAVY, "font": "Arial"})], {"align": PP_ALIGN.LEFT, "space": 3}),
    ([(f"The reactor and shield are {rs_share:.0%} of that mass, so the lightest design runs a cold compressor inlet (T1/T4 = {o[DS]['T1']/1150:.2f}).",
       {"size": 9, "bold": True, "color": NAVY, "font": "Arial"})], {"align": PP_ALIGN.LEFT})], anchor=MSO_ANCHOR.MIDDLE)
y = Y0 + 33

y = heading(X2, y, CW, "IV. Results")
y = image(X2, y, CW, "mass_vs_T1", "Fig. 2.  Total mass vs. compressor inlet temperature (best PR at each T1).")
y = table(X2, y, CW, "TABLE II\nMinimum-Mass Design Points (Mass Estimate)",
          [["", "Deep space", "Moon vert.", "Moon horiz."],
           ["T1 [K] / PR"] + [f"{f0(o[e]['T1'])} / {o[e]['PR']:.1f}" for e in ENVS],
           ["Electrical η"] + [f"{o[e]['perf']['eta_e']:.1%}" for e in ENVS],
           ["Reactor [kWt]"] + [f"{o[e]['perf']['Q_in']/1e3:.1f}" for e in ENVS],
           ["Radiator [m²]"] + [f"{o[e]['A']:.1f}" for e in ENVS],
           ["Total mass [kg]"] + [f0(o[e]["total"]) for e in ENVS],
           ["kg/kWe"] + [f0(o[e]["spec"]) for e in ENVS]], [1.6, 1.2, 1.2, 1.2])
y = image(X2, y, CW, "Ts_deep_space", f"Fig. 3.  T–s diagram, deep-space optimum (T1 = {f0(o[DS]['T1'])} K, PR = {o[DS]['PR']:.1f}).")
y = table(X2, y, CW, "TABLE III\nModel vs. Published Data (f = 0.073)",
      [["Check", "Published", "Model"],
       ["JIMO 100 kWe cycle η [4]", "21.7 %", f"{val[1]['cycle']:.1%}"],
       ["FSP 11.7 kWe system η [6]", "17.0 %", f"{val[2]['electrical']:.1%} (cal.)"],
       ["2 kWe test-rig cycle η [3]", "23.0 %", f"{val[0]['cycle']:.1%}"],
       ["JIMO radiator area [7]", "170 m²", f"{d['radiator_check']['model_surface']:.0f} m²"]], [2.4, 1.1, 1.2])
table(X2, y, CW, "TABLE IV\nSensitivity of the Optimum Total Mass [kg]",
      [["Case", "Deep space", "Moon vert."]] + [[r["case"].replace(" (f = 0.04)", "").replace(" (2 kWe rig)", ""),
       f0(r[DS]["total"]), f0(r[LV]["total"])] for r in sens], [2.4, 1.1, 1.2])

# ---- column 3: breakdown, sizing, discussion, conclusions, references
y = image(X3, Y0, CW, "mass_breakdown", f"Fig. 4.  Mass breakdown: reactor + shield = {rs_share:.0%}, radiator = {rad_share:.0%} (deep space).")
y = table(X3, y, CW, "TABLE V\nSized Components at the Optimum",
          [["Quantity", "Deep space", "Moon (vert.)"],
           ["Compressor D / U [mm, m/s]", f"{f0(t['D2_mm'])} / {f0(t['U2'])}", f"{f0(o[LV]['turbo']['D2_mm'])} / {f0(o[LV]['turbo']['U2'])}"],
           ["Turbine D / U [mm, m/s]", f"{f0(t['D4_mm'])} / {f0(t['U4'])}", f"{f0(o[LV]['turbo']['D4_mm'])} / {f0(o[LV]['turbo']['U4'])}"],
           ["Mass flow [kg/s] at 75 krpm", f"{o[DS]['perf']['m_dot']:.3f}", f"{o[LV]['perf']['m_dot']:.3f}"],
           ["Recuperator [m² / kg]", f"{o[DS]['rec']['area']:.1f} / {o[DS]['rec']['mass']:.0f}", f"{o[LV]['rec']['area']:.1f} / {o[LV]['rec']['mass']:.0f}"],
           ["Gas cooler [m² / kg]", f"{o[DS]['gc']['area']:.1f} / {o[DS]['gc']['mass']:.0f}", f"{o[LV]['gc']['area']:.1f} / {o[LV]['gc']['mass']:.0f}"]],
          [2.4, 1.3, 1.3])

y = heading(X3, y, CW, "V. Discussion")
y = body(X3, y, CW, 55, [
    f"At 10 kWe the reactor and shield weigh about {rs_share/rad_share:.0f} times as much as the radiator, so the efficiency gained from a colder "
    f"compressor inlet saves more mass than the larger radiator adds. At 100 kWe the radiator is heavier, and JIMO chose T1/T4 near 0.36 [4]. In deep space the minimum sits on the 300 K radiator freeze limit; "
    f"T1 = 340 K buys 10 K of margin for {d['curves'][DS][1][1] - o[DS]['total']:.0f} kg.",
    f"On the lunar surface the system is {moon[0]:.0%} to {moon[1]:.0%} heavier, because the warm surface pushes the optimum to a hotter T1. "
    f"Vertical panels radiating from both faces need {o[LV]['A']:.0f} m², against {o[LH]['A']:.0f} m² for horizontal panels.",
    f"The wheel sizes are close to NASA's 12 kWe unit (85 and 90 mm) [5]. Varying the loss fraction and the radiator areal mass moves the total by "
    f"{min(rng):+.0%} to {max(rng):+.0%}. Efficiency is optimistic, since component efficiencies are held fixed, and the recuperator mass is probably low.",
], size=7.6)

bands = [o[e]["flat"][1] - o[e]["flat"][0] for e in (DS, LV, LH)]
y = heading(X3, y, CW, "VI. Conclusions")
y = body(X3, y, CW, 31, [
    "He-Xe at 40 g/mol allows single-stage radial turbomachinery at 75 krpm.",
    f"Minimum mass is {f0(o[DS]['total'])} kg ({f0(o[DS]['spec'])} kg/kWe) in deep space and {f0(o[LV]['total'])} kg on the Moon with vertical radiators.",
    f"Mass stays within 2 % of the minimum over a {min(bands):.0f} to {max(bands):.0f} K band of T1.",
    "Next steps: compressor and turbine maps, a turbine stress check and a lunar-night case.",
], size=7.6, bullets=True)

y = heading(X3, y, CW, "References")
refs = [
    'J.-M. Tournier and M. S. El-Genk, "Properties of noble gases and binary mixtures for closed Brayton cycle applications," Energy Convers. Manage., vol. 49, pp. 469–492, 2008.',
    'M. S. El-Genk and J.-M. Tournier, "Noble-gas binary mixtures for closed-Brayton-cycle space reactor power systems," J. Propuls. Power, vol. 23, no. 4, pp. 863–873, 2007.',
    'D. S. Hervol, L. S. Mason, and A. G. Birchenough, "Experimental results from a 2 kW Brayton power conversion unit," NASA/TM-2003-211999, 2003.',
    'L. S. Mason, "Power conversion candidates for the Jupiter Icy Moons Orbiter," NASA/TM-2003-212596, 2003.',
    'L. S. Mason, "Small closed Brayton cycle engines for space," MIT Gas Turbine Workshop, NTRS 20230006422, 2023.',
    'L. S. Mason, V. Dasari, and J. Corbisiero, "Fission Surface Power Brayton system study," OSTI 3024389, 2025.',
    'J. Siamidis et al., "Heat rejection system for the Jupiter Icy Moons Orbiter," NTRS 20050160234, 2005.',
    'L. S. Mason, "Kilopower power conversion trade study," NTRS 20200000369, 2019.',
    'O. E. Balje, Turbomachines: A Guide to Design, Selection and Theory. New York, NY, USA: Wiley, 1981.',
]
text(X3, y, CW, BOTTOM - y, [([(f"[{i}]  {r}", {"size": 5.6})], {"space": 0.8, "align": PP_ALIGN.LEFT}) for i, r in enumerate(refs, 1)])

# ---------------- footer: thin rule and one line
rect(0, 288.5, 210, 0.45, NAVY)
text(6, 289.5, 198, 6, [([("Python model, cycle sheets and full report: PBL-CON-09 project files  ·  Sputnik Esamsetti, Rashmit Ghosh  ·  UPES",
                           {"size": 6.8, "color": MID})], {"align": PP_ALIGN.CENTER})], anchor=MSO_ANCHOR.MIDDLE)

dst = P / "deliverables" / "PBL-CON-09_Poster_IEEE_A0.pptx"
prs.save(dst)
print("saved", dst)
