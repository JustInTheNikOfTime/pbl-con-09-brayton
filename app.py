"""
Interactive front end for the 10 kWe He-Xe closed Brayton cycle model (PBL-CON-09, UPES).
Calls the same cbc_cycle / cbc_sizing / cbc_mass code used for the report, so numbers match.
Run:  streamlit run app.py
"""
import io
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from cbc_cycle import Inputs, calibrate_parasitic, plot_Ts, summary
from cbc_sizing import ENV
from cbc_mass import system_mass, sweep

st.set_page_config(page_title="He-Xe Brayton – 10 kWe space power", layout="wide")

DARK, LIGHT, WHITE = "#262626", "#BFBFBF", "#FFFFFF"  # palette: dark gray, light gray, white
TS_RC = {"figure.facecolor": DARK, "axes.facecolor": DARK, "savefig.facecolor": DARK, "text.color": WHITE,
         "axes.labelcolor": WHITE, "axes.edgecolor": LIGHT, "xtick.color": LIGHT, "ytick.color": LIGHT,
         "grid.color": LIGHT, "legend.facecolor": DARK, "legend.edgecolor": LIGHT}


@st.cache_data
def cal():
    return calibrate_parasitic()


@st.cache_data(show_spinner="Sweeping ~500 designs…")
def optimum(env, inp_tuple, areal):
    best = sweep(Inputs(*inp_tuple), env, np.arange(260, 561, 10.0), np.arange(1.5, 3.01, 0.1), areal=areal)
    return [(T1, s["total"], s["inp"].PR) for T1, s in best]


c = cal()
LOSS = {"FSP 2025 (baseline)": c["fsp"], "JIMO design": c["jimo"],
        "BPCU test rig (pessimistic)": c["bpcu"], "Optimistic 4 %": c["optimistic"]}

st.title("10 kWe He-Xe closed Brayton cycle")
st.caption("Recuperated CBC for deep space and the lunar surface. Model: PBL-CON-09, UPES.")

with st.sidebar:
    st.header("Inputs")
    env = st.selectbox("Environment", list(ENV))
    st.caption(ENV[env][2])
    P_e = st.slider("Electrical output [kWe]", 2.0, 50.0, 10.0, 0.5)
    M = st.slider("He-Xe molar mass [g/mol]", 10.0, 80.0, 40.0, 1.0)
    T1 = st.slider("Compressor inlet T1 [K]", 260.0, 560.0, 330.0, 5.0)
    PR = st.slider("Pressure ratio", 1.3, 3.0, 1.8, 0.05)
    T4 = st.slider("Turbine inlet T4 [K]", 900.0, 1300.0, 1150.0, 10.0)
    eta_c = st.slider("Compressor efficiency", 0.65, 0.90, 0.78, 0.01)
    eta_t = st.slider("Turbine efficiency", 0.75, 0.95, 0.88, 0.01)
    eps = st.slider("Recuperator effectiveness", 0.80, 0.98, 0.95, 0.01)
    loss = st.selectbox("Parasitic loss calibration", list(LOSS))
    areal = st.slider("Radiator areal mass [kg/m²]", 3.0, 9.0, 5.5, 0.1)

inp = Inputs(P_e=P_e * 1e3, M=M, T1=T1, PR=PR, T4=T4, eta_c=eta_c, eta_t=eta_t, eps=eps, f_par=LOSS[loss])

try:
    s = system_mass(inp, env, areal=areal)
except ValueError as e:
    st.markdown(f"**Infeasible design:** {e} Try a lower pressure ratio or a warmer compressor inlet.")
    st.stop()

r, tm = s["r"], s["tm"]
k = st.columns(5)
k[0].metric("System mass", f"{s['total']:.0f} kg")
k[1].metric("Specific mass", f"{s['spec']:.0f} kg/kWe")
k[2].metric("Electrical efficiency", f"{r['eta_e']:.1%}")
k[3].metric("Radiator area", f"{s['A']:.1f} m²")
k[4].metric("Reactor heat", f"{r['Q_in']/1e3:.1f} kWt")

left, right = st.columns(2)
with left:
    st.subheader("T–s diagram")
    buf = io.BytesIO()
    with plt.rc_context(TS_RC):
        plot_Ts(r, buf, colors=(LIGHT, WHITE, "#808080", WHITE))
    st.image(buf.getvalue())
    st.subheader("State points")
    g, T, p = r["gas"], r["T"], r["p"]
    names = ["Compressor inlet", "Compressor exit", "Reactor inlet", "Turbine inlet", "Turbine exit", "Radiator inlet"]
    st.dataframe(pd.DataFrame({"Station": names, "T [K]": T[1:].round(1), "p [MPa]": (p[1:] / 1e6).round(4),
                               "h [kJ/kg]": (g.h(T[1:]) / 1e3).round(2), "s [J/kg·K]": g.s(T[1:], p[1:]).round(2)},
                              index=range(1, 7)), use_container_width=True)
with right:
    st.subheader("Mass breakdown [kg]")
    st.bar_chart(pd.Series(s["mass"]).round(1), horizontal=True, color=LIGHT)
    st.subheader("Turbomachinery (75 krpm)")
    st.table(pd.DataFrame({"Compressor": [tm["D2_mm"], tm["Ns_c"], tm["Ds_c"]],
                           "Turbine": [tm["D4_mm"], tm["Ns_t"], tm["Ds_t"]]},
                          index=["Wheel diameter [mm]", "Specific speed Ns", "Specific diameter Ds"]).round(3))
    st.caption(f"Compressor inlet pressure set to {s['inp'].p1/1e6:.3f} MPa to hold Ns = 0.6.")
    with st.expander("Full cycle summary"):
        st.dataframe(pd.DataFrame(summary(r), columns=["Quantity", "Value", "Unit"]), use_container_width=True)

st.divider()
st.subheader("Minimum-mass search")
st.write("For each compressor inlet temperature, picks the pressure ratio that gives the lightest system "
         "with the inputs above (T1 and PR sliders are ignored here; same 10 K grid as the report).")
if st.button("Find optimum"):
    rows = optimum(env, tuple(getattr(inp, f) for f in Inputs.__dataclass_fields__), areal)
    if not rows:
        st.markdown("No feasible design in the sweep range.")
    else:
        df = pd.DataFrame(rows, columns=["T1 [K]", "Total mass [kg]", "Best PR"]).set_index("T1 [K]")
        best = df["Total mass [kg]"].idxmin()
        st.markdown(f"**Lightest:** T1 = {best:.0f} K, PR = {df.loc[best, 'Best PR']:.1f}, "
                   f"{df.loc[best, 'Total mass [kg]']:.0f} kg")
        st.line_chart(df["Total mass [kg]"], color=LIGHT)
