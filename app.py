"""
Design console for the 10 kWe He-Xe closed Brayton cycle model (PBL-CON-09, UPES).
Calls the same cbc_cycle / cbc_sizing / cbc_mass code used for the report, so numbers match.
Run:  streamlit run app.py
"""
from dataclasses import replace
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st
from cbc_cycle import Inputs, calibrate_parasitic, summary
from cbc_sizing import ENV, converge, PINCH, DT_HP
from cbc_mass import system_mass, sweep, T_RAD_MIN, N_DES

st.set_page_config(page_title="He-Xe Brayton design console", layout="wide", initial_sidebar_state="expanded")

BG, PANEL, LINE, MUTED, FG = "#262626", "#303030", "#4A4A4A", "#BFBFBF", "#FFFFFF"
REPORT = {"Deep space": (330.0, 1.8, 1215), "Lunar eq. vertical": (380.0, 1.7, 1349),
          "Lunar eq. horizontal": (360.0, 1.8, 1400)}  # report optimum: T1 [K], PR, total [kg]
DEFAULTS = dict(env="Deep space", P_e=10.0, M=40.0, T1=330.0, PR=1.8, T4=1150.0, eta_c=0.78, eta_t=0.88,
                eps=0.95, loss="FSP 2025 (baseline)", areal=5.5, enforce=True)

st.html(f"""<style>
section[data-testid="stSidebar"] {{ min-width: 330px; border-right: 1px solid {LINE}; }}
section[data-testid="stSidebar"] h4 {{ margin: 14px 0 2px; padding-top: 10px; border-top: 1px solid {LINE};
  font-size: 15px; font-weight: 600; color: {FG}; }}
.block-container {{ padding-top: 3.6rem; max-width: 1500px; }}
.num {{ font-family: 'IBM Plex Mono', monospace; font-variant-numeric: tabular-nums; }}
.head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 16px; flex-wrap: wrap;
  border-bottom: 1px solid {LINE}; padding-bottom: 8px; margin-bottom: 14px; }}
.head h1 {{ font-size: 28px; font-weight: 600; margin: 0; padding: 0; }}
.head .ctx {{ color: {MUTED}; font-size: 15px; }}
.loop {{ display: grid; grid-template-columns: repeat(6, 1fr); border: 1px solid {LINE}; background: {PANEL}; }}
.stn {{ padding: 10px 14px 12px; border-right: 1px solid {LINE}; position: relative; }}
.stn:last-child {{ border-right: none; }}
.stn.hot {{ background: #3A3A3A; }}
.stn .id {{ color: {MUTED}; font-size: 13px; }}
.stn .t {{ font-size: 26px; color: {FG}; line-height: 1.2; }}
.stn .p {{ color: {MUTED}; font-size: 13px; }}
.stn .to {{ color: {FG}; font-size: 13px; margin-top: 6px; border-top: 1px dashed {LINE}; padding-top: 5px; }}
.stn:not(:last-child)::after {{ content: ""; position: absolute; right: -6px; top: 22px; width: 10px; height: 10px;
  background: {PANEL}; border-top: 1px solid {MUTED}; border-right: 1px solid {MUTED}; transform: rotate(45deg); z-index: 1; }}
.stn.hot:not(:last-child)::after {{ background: #3A3A3A; }}
.ro {{ display: grid; grid-template-columns: repeat(6, 1fr); border: 1px solid {LINE}; border-top: none; margin-bottom: 18px; }}
.ro > div {{ padding: 8px 14px; border-right: 1px solid {LINE}; }}
.ro > div:last-child {{ border-right: none; }}
.ro .l {{ color: {MUTED}; font-size: 13px; }}
.ro .v {{ font-size: 21px; color: {FG}; }}
.ro .d {{ color: {MUTED}; font-size: 12px; }}
.state {{ font-size: 14px; line-height: 1.45; padding: 8px 10px; border: 1px solid {LINE}; background: {BG}; }}
.state b {{ font-size: 16px; }}
@media (max-width: 1000px) {{ .loop, .ro {{ grid-template-columns: repeat(3, 1fr); }}
  .stn:nth-child(3n)::after {{ display: none; }} }}
</style>""")


@st.cache_data
def cal():
    return calibrate_parasitic()


@st.cache_data(show_spinner=False)
def curve(env, key, areal, t_min, var, values):
    """Total mass as one input varies, others fixed. Infeasible points dropped."""
    base, out = Inputs(*key), []
    for v in values:
        try:
            out.append((v, system_mass(replace(base, **{var: v}), env, areal=areal, t_min=t_min)["total"]))
        except ValueError:
            pass
    return pd.DataFrame(out, columns=[var, "mass"])


@st.cache_data(show_spinner="Searching about 500 designs for the lightest one…")
def optimum(env, key, areal, t_min):
    best = sweep(Inputs(*key), env, np.arange(260, 561, 10.0), np.arange(1.5, 3.01, 0.1), areal=areal, t_min=t_min)
    return [(T1, s["total"], round(s["inp"].PR, 2)) for T1, s in best]


def load(env):
    st.session_state.update(DEFAULTS, env=env, T1=REPORT[env][0], PR=REPORT[env][1])
    st.session_state.pop("opt", None)


def apply_opt():
    T1, _, PR = st.session_state["opt"]["best"]
    st.session_state.update(T1=float(T1), PR=float(PR))


def gray_chart(ch, height=320):
    return (ch.properties(height=height, background="transparent")
            .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=LINE, domainColor=LINE, tickColor=LINE,
                            labelFont="IBM Plex Mono", titleFont="IBM Plex Sans Condensed", titleFontWeight=400)
            .configure_legend(labelColor=MUTED, titleColor=MUTED, orient="bottom", labelFont="IBM Plex Sans Condensed")
            .configure_view(stroke=None))


def kv(rows):
    st.dataframe(pd.DataFrame(rows, columns=["Quantity", "Value", "Unit"]), hide_index=True, width="stretch")


for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)
c = cal()
LOSS = {"FSP 2025 (baseline)": c["fsp"], "JIMO design": c["jimo"],
        "BPCU test rig (pessimistic)": c["bpcu"], "Optimistic 4 %": c["optimistic"]}

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    status = st.empty()
    st.markdown("#### Load a report design")
    for env_k, (T1r, PRr, kg) in REPORT.items():
        st.button(f"{env_k}: T1 {T1r:.0f} K, PR {PRr}, {kg} kg", on_click=load, args=(env_k,), width="stretch")

    st.markdown("#### Mission")
    env = st.selectbox("Environment", list(ENV), key="env")
    sides, T_sink, desc = ENV[env]
    st.caption(f"{desc[0].upper() + desc[1:]}. Radiator sees a {T_sink:.0f} K sink.")
    P_e = st.slider("Electrical output [kWe]", 2.0, 50.0, step=0.5, key="P_e")

    st.markdown("#### Working fluid")
    M = st.slider("He-Xe molar mass [g/mol]", 10.0, 80.0, step=1.0, key="M")
    x_xe = (M - 4.002602) / (131.293 - 4.002602)
    st.caption(f"Xe mole fraction {x_xe:.3f}, cp {2.5 * 8314.462 / M:.1f} J/kg·K")

    st.markdown("#### Cycle")
    T1 = st.slider("Compressor inlet T1 [K]", 260.0, 560.0, step=5.0, key="T1")
    T4 = st.slider("Turbine inlet T4 [K]", 900.0, 1300.0, step=10.0, key="T4")
    PR = st.slider("Compressor pressure ratio", 1.3, 3.0, step=0.05, key="PR")
    st.caption(f"T1/T4 = {T1 / T4:.3f}, Carnot limit {1 - T1 / T4:.1%}")

    st.markdown("#### Components")
    eta_c = st.slider("Compressor efficiency", 0.65, 0.90, step=0.01, key="eta_c")
    eta_t = st.slider("Turbine efficiency", 0.75, 0.95, step=0.01, key="eta_t")
    eps = st.slider("Recuperator effectiveness", 0.80, 0.98, step=0.01, key="eps")

    st.markdown("#### Model assumptions")
    loss = st.selectbox("Bearing and windage loss", list(LOSS), key="loss")
    st.caption(f"{LOSS[loss]:.3f} of turbine power, calibrated to published data")
    areal = st.slider("Radiator areal mass [kg/m²]", 3.0, 9.0, step=0.1, key="areal")
    enforce = st.checkbox(f"Enforce {T_RAD_MIN:.0f} K radiator minimum", key="enforce")
    st.caption(f"Design minimum for the radiator cold end, set above the freezing points of the heat pipes "
               f"(Ti-water 273 K) and the NaK-78 loop (261 K). Untick it to see the unconstrained trend.")
    t_min = T_RAD_MIN if enforce else 0.0

# ---------------------------------------------------------------- solve
inp = Inputs(P_e=P_e * 1e3, M=M, T1=T1, PR=PR, T4=T4, eta_c=eta_c, eta_t=eta_t, eps=eps, f_par=LOSS[loss])
key = tuple(getattr(inp, f) for f in Inputs.__dataclass_fields__)
st.html(f"""<div class="head"><h1>He-Xe closed Brayton, {P_e:g} kWe</h1>
<span class="ctx">{env}, {T_sink:.0f} K sink, {sides}-sided radiator</span></div>""")

try:
    s = system_mass(inp, env, areal=areal, t_min=t_min)
except ValueError as e:
    status.html(f'<div class="state"><b>Infeasible</b><br>{e}</div>')
    st.markdown(f"**This design can't run.** {e} Lower the pressure ratio, raise T1, or load a report design "
                "from the sidebar.")
    st.stop()

r, tm, ci = s["r"], s["tm"], s["inp"]
_, _, rec, gc, _ = converge(ci)
T, p, g = r["T"], r["p"], r["gas"]
T_rad_hot, T_rad_cold = T[6] - PINCH - DT_HP, T[1] - PINCH - DT_HP
ref = REPORT[env][2]
status.html(f"""<div class="state"><b>Feasible</b><br>
Radiator cold end <span class="num">{T_rad_cold:.0f} K</span>, {(f"{T_rad_cold - T_RAD_MIN:+.0f} K from the {T_RAD_MIN:.0f} K design minimum" if enforce else f"{T_RAD_MIN:.0f} K minimum not enforced")}<br>
<span class="num">{s['total'] - ref:+.0f} kg</span> against the report optimum for {env.lower()}</div>""")

# ---------------------------------------------------------------- station loop + readouts
legs = [("Compressor inlet", f"compressor, PR {PR:.2f}"),
        ("Compressor exit", f"recuperator, +{T[3] - T[2]:.0f} K"),
        ("Reactor inlet", f"reactor, +{r['Q_in'] / 1e3:.1f} kWt"),
        ("Turbine inlet", f"turbine, PR {r['PR_t']:.2f}"),
        ("Turbine exit", f"recuperator, −{T[5] - T[6]:.0f} K"),
        ("Radiator inlet", f"radiator, −{r['Q_rej'] / 1e3:.1f} kWt, back to 1")]
cells = "".join(
    f'<div class="stn{" hot" if n == 4 else ""}"><div class="id">{n} {name}</div>'
    f'<div class="t num">{T[n]:.0f} K</div><div class="p num">{p[n] / 1e6:.3f} MPa</div>'
    f'<div class="to">to {to}</div></div>' for n, (name, to) in enumerate(legs, 1))
ro = [("System mass", f"{s['total']:.0f} kg", f"{s['total'] - ref:+.0f} kg vs report"),
      ("Specific mass", f"{s['spec']:.0f} kg/kWe", f"{P_e:g} kWe net"),
      ("Electrical efficiency", f"{r['eta_e']:.1%}", f"{r['eta_e'] / r['eta_carnot']:.0%} of Carnot"),
      ("Radiator area", f"{s['A']:.1f} m²", f"{T_rad_hot:.0f} → {T_rad_cold:.0f} K panel"),
      ("Reactor heat", f"{r['Q_in'] / 1e3:.1f} kWt", f"{r['Q_rej'] / 1e3:.1f} kWt rejected"),
      ("Mass flow", f"{r['m_dot']:.3f} kg/s", f"p1 {ci.p1 / 1e6:.3f} MPa")]
rocells = "".join(f'<div><div class="l">{l}</div><div class="v num">{v}</div><div class="d">{d}</div></div>'
                  for l, v, d in ro)
st.html(f'<div class="loop">{cells}</div><div class="ro">{rocells}</div>')

# ---------------------------------------------------------------- tabs
t_cyc, t_mass, t_hw, t_trade = st.tabs(["Cycle", "Mass", "Hardware", "Trade study"])

with t_cyc:
    a, b = st.columns([3, 2], gap="large")
    with a:
        rows = []
        for (i, j), proc in {(1, 2): "Compression / expansion", (2, 3): "Recuperator", (3, 4): "Reactor heat input",
                             (4, 5): "Compression / expansion", (5, 6): "Recuperator",
                             (6, 1): "Radiator heat rejection"}.items():
            Tl, pl = np.linspace(T[i], T[j], 40), np.linspace(p[i], p[j], 40)
            rows += [dict(s=g.s(x, y), T=x, leg=f"{i}-{j}", process=proc) for x, y in zip(Tl, pl)]
        df = pd.DataFrame(rows)
        procs = ["Reactor heat input", "Recuperator", "Radiator heat rejection", "Compression / expansion"]
        lines = alt.Chart(df).mark_line(strokeWidth=2.2).encode(
            x=alt.X("s:Q", title="Specific entropy s [J/kg·K]"), y=alt.Y("T:Q", title="Temperature T [K]",
                                                                      scale=alt.Scale(zero=False)),
            detail="leg:N",
            color=alt.Color("process:N", title=None, scale=alt.Scale(domain=procs, range=[FG, MUTED, MUTED, FG])),
            strokeDash=alt.StrokeDash("process:N", title=None, scale=alt.Scale(domain=procs,
                                                                             range=[[1, 0], [1, 0], [6, 4], [2, 3]])))
        pts = pd.DataFrame({"station": [f"{n} {legs[n - 1][0]}" for n in range(1, 7)], "T": T[1:],
                            "p_MPa": p[1:] / 1e6, "s": g.s(T[1:], p[1:]), "n": [str(n) for n in range(1, 7)]})
        dots = alt.Chart(pts).mark_circle(size=70, color=FG).encode(
            x="s:Q", y="T:Q", tooltip=["station", alt.Tooltip("T:Q", format=".1f", title="T [K]"),
                                       alt.Tooltip("p_MPa:Q", format=".4f", title="p [MPa]"),
                                       alt.Tooltip("s:Q", format=".1f", title="s [J/kg·K]")])
        labels = dots.mark_text(dx=9, dy=-9, color=FG, font="IBM Plex Mono").encode(text="n:N")
        st.altair_chart(gray_chart(lines + dots + labels, 380), width="stretch", theme=None)
        st.caption("Hover a station for its state. Dotted lines are the real compression and expansion paths.")
    with b:
        e = pd.DataFrame({"flow": ["Reactor heat in", "Turbine work", "Compressor work", "Bearing + windage",
                                   "Net shaft", "Electrical out", "Heat rejected"],
                          "kW": [r["Q_in"], r["W_t"], r["W_c"], r["W_par"], r["W_shaft"], r["P_e"], r["Q_rej"]]})
        e["kW"] /= 1e3
        bars = alt.Chart(e).mark_bar(color=MUTED, height=16).encode(
            y=alt.Y("flow:N", sort=None, title=None),
            x=alt.X("kW:Q", title="Power [kW]", scale=alt.Scale(domain=[0, e["kW"].max() * 1.18])),
            tooltip=["flow", alt.Tooltip("kW:Q", format=".2f")])
        txt = bars.mark_text(align="left", dx=4, color=FG, font="IBM Plex Mono").encode(text=alt.Text("kW:Q", format=".1f"))
        st.altair_chart(gray_chart(bars + txt, 250), width="stretch", theme=None)
        st.caption(f"Energy balance closes: {r['Q_in'] / 1e3:.2f} kWt in = {r['W_shaft'] / 1e3:.2f} shaft + "
                   f"{r['Q_rej'] / 1e3:.2f} rejected. Back-work ratio {r['bwr']:.2f}.")
        with st.expander("All cycle quantities"):
            kv([(k, f"{v:.4g}", u) for k, v, u in summary(r)])

with t_mass:
    a, b = st.columns([3, 2], gap="large")
    m = pd.DataFrame({"item": [k.replace("Margin (20%)", "Margin (20% of subtotal)") for k in s["mass"]],
                      "kg": list(s["mass"].values())})
    m["share"] = m["kg"] / s["total"]
    with a:
        bars = alt.Chart(m).mark_bar(color=MUTED, height=18).encode(
            y=alt.Y("item:N", sort="-x", title=None),
            x=alt.X("kg:Q", title="Mass [kg]", scale=alt.Scale(domain=[0, m["kg"].max() * 1.12])),
            tooltip=["item", alt.Tooltip("kg:Q", format=".1f"), alt.Tooltip("share:Q", format=".1%")])
        txt = bars.mark_text(align="left", dx=4, color=FG, font="IBM Plex Mono").encode(text=alt.Text("kg:Q", format=".0f"))
        st.altair_chart(gray_chart(bars + txt, 330), width="stretch", theme=None)
    with b:
        st.dataframe(m.sort_values("kg", ascending=False).style.format({"kg": "{:.1f}", "share": "{:.1%}"}),
                     hide_index=True, width="stretch")
        top = m.sort_values("kg", ascending=False).iloc[:2]
        st.caption(f"{top.iloc[0]['item']} and {top.iloc[1]['item'].lower()} are "
                   f"{top['share'].sum():.0%} of the total. Reactor and shield scale with reactor heat, so "
                   "efficiency buys mass back faster than a smaller radiator does.")

with t_hw:
    a, b, cc = st.columns(3, gap="large")
    with a:
        st.markdown("**Turbomachinery**")
        kv([("Shaft speed", f"{N_DES / 1e3:.0f}", "krpm"),
            ("Compressor wheel", f"{tm['D2_mm']:.1f}", "mm"), ("Compressor tip speed", f"{tm['U2']:.0f}", "m/s"),
            ("Compressor Ns / Ds", f"{tm['Ns_c']:.3f} / {tm['Ds_c']:.2f}", "-"),
            ("Turbine wheel", f"{tm['D4_mm']:.1f}", "mm"), ("Turbine tip speed", f"{tm['U4']:.0f}", "m/s"),
            ("Turbine Ns / Ds", f"{tm['Ns_t']:.3f} / {tm['Ds_t']:.2f}", "-"),
            ("Compressor inlet pressure", f"{ci.p1 / 1e6:.3f}", "MPa")])
    with b:
        st.markdown("**Recuperator**")
        kv([("Effectiveness", f"{eps:.2f}", "-"), ("UA", f"{rec['UA'] / 1e3:.2f}", "kW/K"),
            ("Area per side", f"{rec['A_side']:.2f}", "m²"), ("Flow length", f"{rec['L'] * 1e3:.0f}", "mm"),
            ("Pressure loss hot / cold", f"{rec['dp_hot']:.2%} / {rec['dp_cold']:.2%}", "-"),
            ("Reynolds hot / cold", f"{rec['Re_hot']:.0f} / {rec['Re_cold']:.0f}", "-"),
            ("Core mass", f"{rec['mass']:.1f}", "kg")])
        st.markdown("**Gas cooler**")
        kv([("Area (gas side)", f"{gc['A_side']:.2f}", "m²"), ("Pressure loss", f"{gc['dp_hot']:.2%}", "-"),
            ("Core mass", f"{gc['mass']:.1f}", "kg")])
    with cc:
        st.markdown("**Radiator**")
        kv([("Planform area", f"{s['A']:.2f}", "m²"), ("Radiating sides", f"{sides}", "-"),
            ("Sink temperature", f"{T_sink:.0f}", "K"), ("Panel hot / cold end", f"{T_rad_hot:.0f} / {T_rad_cold:.0f}", "K"),
            ("Heat rejected", f"{r['Q_rej'] / 1e3:.2f}", "kWt"), ("Areal mass", f"{areal:.1f}", "kg/m²"),
            ("System mass", f"{s['A'] * areal:.1f}", "kg")])

with t_trade:
    st.caption("Each curve moves one input and keeps every other sidebar value fixed. The white point is the "
               "current design.")
    a, b = st.columns(2, gap="large")
    for col, var, vals, title in [(a, "T1", tuple(np.arange(260, 561, 10.0)), "Compressor inlet T1 [K]"),
                                  (b, "PR", tuple(np.round(np.arange(1.3, 3.01, 0.1), 2)), "Compressor pressure ratio")]:
        with col:
            d = curve(env, key, areal, t_min, var, vals)
            if d.empty:
                st.markdown("No feasible design along this line.")
                continue
            ln = alt.Chart(d).mark_line(color=MUTED, strokeWidth=2, point=alt.OverlayMarkDef(color=MUTED, size=25)).encode(
                x=alt.X(f"{var}:Q", title=title, scale=alt.Scale(zero=False)),
                y=alt.Y("mass:Q", title="System mass [kg]", scale=alt.Scale(zero=False)),
                tooltip=[alt.Tooltip(f"{var}:Q", format=".2f"), alt.Tooltip("mass:Q", format=".0f", title="kg")])
            cur = alt.Chart(pd.DataFrame({var: [getattr(inp, var)], "mass": [s["total"]]})).mark_circle(
                color=FG, size=110).encode(x=f"{var}:Q", y="mass:Q")
            st.altair_chart(gray_chart(ln + cur, 280), width="stretch", theme=None)

    st.markdown("**Lightest design for these inputs**")
    st.caption("Searches T1 from 260 to 560 K and PR from 1.5 to 3.0, the same grid as the report.")
    if st.button("Find the lightest design"):
        rows = optimum(env, key, areal, t_min)
        st.session_state["opt"] = dict(key=(env, key, areal, t_min), rows=rows,
                                       best=min(rows, key=lambda x: x[1]) if rows else None)
    o = st.session_state.get("opt")
    if o and o["key"] == (env, key, areal, t_min):
        if not o["best"]:
            st.markdown("No feasible design in the search range. Try a higher T4 or a lower loss assumption.")
        else:
            T1o, mo, PRo = o["best"]
            st.markdown(f"Lightest: T1 = **{T1o:.0f} K**, PR = **{PRo:.1f}**, **{mo:.0f} kg** "
                        f"({mo - s['total']:+.0f} kg against the current design).")
            st.button("Use this design", on_click=apply_opt)
            with st.expander("Best pressure ratio at each T1"):
                st.dataframe(pd.DataFrame([(t, p, kg, kg - mo, kg / mo - 1) for t, kg, p in o["rows"]],
                                          columns=["T1 [K]", "PR", "Mass [kg]", "Δ vs lightest [kg]", "Δ [%]"])
                             .style.format({"T1 [K]": "{:.0f}", "PR": "{:.1f}", "Mass [kg]": "{:.0f}",
                                            "Δ vs lightest [kg]": "{:+.0f}", "Δ [%]": "{:+.1%}"}),
                             hide_index=True, width="stretch")

st.caption("Model: cbc_cycle.py, cbc_sizing.py and cbc_mass.py, the same code behind the PBL-CON-09 report.")
