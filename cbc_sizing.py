"""
Stage 2 - Component sizing for the 10 kWe He-Xe CBC: transport properties, turbomachinery,
recuperator, gas cooler, radiator (deep space vs lunar surface). PBL-CON-09, UPES.
Imports the Stage-1 cycle model.
"""
import csv
from dataclasses import replace
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from cbc_cycle import Inputs, solve, calibrate_parasitic, M_HE, M_XE

SIGMA = 5.670374e-8

# ---------------------------------------------------------------- transport properties
# Chapman-Enskog dilute gas, Lennard-Jones 12-6 parameters (Poling, Prausnitz & O'Connell, App. B)
LJ = {"He": (2.551, 10.22, M_HE), "Xe": (4.047, 231.0, M_XE)}  # sigma [A], eps/k [K], M [g/mol]


def _omega_mu(Ts):  # Neufeld et al. 1972 collision integral
    return 1.16145 * Ts ** -0.14874 + 0.52487 * np.exp(-0.77320 * Ts) + 2.16178 * np.exp(-2.43787 * Ts)


def pure_mu(gas, T):
    s, ek, M = LJ[gas]
    return 2.6693e-6 * np.sqrt(M * T) / (s ** 2 * _omega_mu(T / ek))  # Pa s


def transport(M_mix, T):
    """Viscosity (Wilke) and conductivity (Mason-Saxena) of He-Xe at molar mass M_mix.
    Monatomic: lambda_i = 15/4 R mu_i / M_i exactly.
    shortcut: Wilke rules are approximate for very unequal He/Xe masses (checked against Tournier &
    El-Genk Pr in main); upgrade to their 2008 correlations if the coefficient tables are obtained."""
    x = np.array([(M_XE - M_mix) / (M_XE - M_HE), (M_mix - M_HE) / (M_XE - M_HE)])  # He, Xe
    M = np.array([M_HE, M_XE])
    mu = np.array([pure_mu("He", T), pure_mu("Xe", T)])
    lam = 3.75 * 8.314462 / (M / 1000) * mu
    phi = np.array([[(1 + np.sqrt(mu[i] / mu[j]) * (M[j] / M[i]) ** 0.25) ** 2 / np.sqrt(8 * (1 + M[i] / M[j]))
                     for j in range(2)] for i in range(2)])
    den = phi @ x
    mu_m = float(np.sum(x * mu / den)); lam_m = float(np.sum(x * lam / den))
    cp = 2.5 * 8.314462 / (M_mix / 1000)
    return mu_m, lam_m, cp * mu_m / lam_m


# ---------------------------------------------------------------- turbomachinery
PSI_C = 0.70       # compressor work coefficient dh/U^2 (backswept radial impeller, typical 0.65-0.75)
NU_T = 0.70        # radial-inflow turbine velocity ratio U/C0 (optimum ~0.7, Dixon & Hall)


def turbomachinery(r, N_rpm):
    g, T, p, m = r["gas"], r["T"], r["p"], r["m_dot"]
    w = N_rpm * 2 * np.pi / 60
    Q1 = m / (p[1] / (g.R * T[1]))
    dhs_c = g.cp * T[1] * ((p[2] / p[1]) ** g.k - 1)
    U2 = np.sqrt(g.cp * (T[2] - T[1]) / PSI_C)
    D2 = 2 * U2 / w
    Q5 = m / (p[5] / (g.R * T[5]))
    dhs_t = g.cp * T[4] * (1 - r["PR_t"] ** -g.k)
    U4 = NU_T * np.sqrt(2 * dhs_t)
    D4 = 2 * U4 / w
    return dict(N_rpm=N_rpm,
                Ns_c=w * np.sqrt(Q1) / dhs_c ** 0.75, Ds_c=D2 * dhs_c ** 0.25 / np.sqrt(Q1),
                D2_mm=D2 * 1e3, U2=U2, Q1=Q1,
                Ns_t=w * np.sqrt(Q5) / dhs_t ** 0.75, Ds_t=D4 * dhs_t ** 0.25 / np.sqrt(Q5),
                D4_mm=D4 * 1e3, U4=U4, Q5=Q5)


def p1_for_Ns(inp, N_rpm, Ns_target):
    """Compressor inlet pressure giving Ns_target at speed N. Cycle temperatures do not depend on p1
    (fractional losses) and Ns ~ sqrt(Q) ~ p1^-1/2, so one pass is exact."""
    tm = turbomachinery(solve(inp), N_rpm)
    return inp.p1 * (tm["Ns_c"] / Ns_target) ** 2


# ---------------------------------------------------------------- heat exchangers
# Plate-fin counterflow core, laminar fully developed (Shah & London): Nu ~ 6.0, f*Re ~ 80 (Darcy)
NU_L, FRE = 6.0, 80.0
DH = 1.5e-3        # hydraulic diameter [m]
ETA_O = 0.90       # overall surface (fin) efficiency
T_SHEET = 0.15e-3  # average metal sheet thickness [m]
RHO_METAL = 8440   # Inconel 625 [kg/m3]
F_HDR = 0.6        # headers, shell, manifolds as fraction of core mass (assumed)
RE_MAX = 2000      # keep flow laminar so the Nu / f*Re correlations stay valid


def _side(M, m, T_mean, p, R):
    mu, k, _ = transport(M, T_mean)
    return dict(mu=mu, k=k, rho=p / (R * T_mean), h=NU_L * k / DH, m=m)


def size_hx(M, R, m, NTU, C, hot, cold, dp_frac_target, liquid_cold=False):
    """Counterflow plate-fin HX. hot/cold = (T_mean, p). Both gas sides share flow area and length;
    flow area is set so the LOW-pressure gas side meets dp_frac_target exactly (dp ~ 1/A_ff^2).
    liquid_cold: cold side is a liquid-metal loop, its resistance neglected."""
    sh = _side(M, m, *hot, R)
    sc = None if liquid_cold else _side(M, m, *cold, R)
    UA = NTU * C
    A = UA * (1 / (ETA_O * sh["h"]) + (0 if liquid_cold else 1 / (ETA_O * sc["h"])))  # m2 per gas side

    def dp(side, A_ff):
        G = side["m"] / A_ff
        Re = G * DH / side["mu"]
        L = A * DH / (4 * A_ff)
        return FRE / Re * L / DH * G ** 2 / (2 * side["rho"]), Re, L

    if liquid_cold or hot[1] <= cold[1]:
        low, p_low = sh, hot[1]
    else:
        low, p_low = sc, cold[1]
    A_ff = np.sqrt(dp(low, 1.0)[0] / (dp_frac_target * p_low))
    # laminar correlations are only valid for Re < ~2300: enlarge flow area if needed (Re ~ 1/A_ff)
    for s in [sh] + ([] if liquid_cold else [sc]):
        A_ff = max(A_ff, s["m"] * DH / (s["mu"] * RE_MAX))
    dph, Re_h, L = dp(sh, A_ff)
    out = dict(UA=UA, A_side=A, A_ff=A_ff, L=L, Re_hot=Re_h, dp_hot=dph / hot[1], h_hot=sh["h"])
    if not liquid_cold:
        dpc, Re_c, _ = dp(sc, A_ff)
        out.update(Re_cold=Re_c, dp_cold=dpc / cold[1], h_cold=sc["h"])
    # each metal sheet is wetted on both faces, so sheet area ~ A (gas-gas: 2A wetted / 2 faces;
    # gas-liquid: fins on gas side only, plus walls - same order)
    out["mass"] = A * T_SHEET * RHO_METAL * (1 + F_HDR)
    out["frontal"] = (1 if liquid_cold else 2) * A_ff / 0.75  # ~75% open area per side
    return out


# ---------------------------------------------------------------- radiator
ENV = {  # sides radiating, sink temperature [K], description
    "Deep space": (2, 200.0, "two-sided panel, sun-exposed sink 200 K"),
    "Lunar eq. vertical": (2, 318.0, "two-sided vertical, noon worst case (Siamidis 2006)"),
    "Lunar eq. horizontal": (1, 270.0, "one-sided, back insulated from regolith (Siamidis 2006)"),
}
EPS_R, ETA_FIN, PINCH, DT_HP = 0.90, 0.85, 20.0, 10.0  # emissivity, fin eff., gas-cooler pinch, heat-pipe dT


def radiator_area(Q, T_hot, T_cold, sides, T_sink, eps=EPS_R, eta_fin=ETA_FIN):
    """Planform area for a stream cooled linearly T_hot -> T_cold (constant cp):
    A = C * integral dT / (n eps eta sigma (T^4 - Ts^4)), C = Q / (T_hot - T_cold)."""
    if T_cold <= T_sink:
        raise ValueError("Radiator colder than sink.")
    T = np.linspace(T_cold, T_hot, 400)
    return Q / (T_hot - T_cold) * np.trapezoid(1 / (sides * eps * eta_fin * SIGMA * (T ** 4 - T_sink ** 4)), T)


def size_both(inp):
    r = solve(inp); g, T, p, m = r["gas"], r["T"], r["p"], r["m_dot"]
    C = m * g.cp
    rec = size_hx(g.M, g.R, m, inp.eps / (1 - inp.eps), C,
                  hot=((T[5] + T[6]) / 2, p[5]), cold=((T[2] + T[3]) / 2, p[2]), dp_frac_target=inp.dp_rec_lp)
    gc = size_hx(g.M, g.R, m, (T[6] - T[1]) / PINCH, C, hot=((T[6] + T[1]) / 2, p[6]), cold=None,
                 dp_frac_target=inp.dp_cooler, liquid_cold=True)
    return r, rec, gc


def converge(inp):
    """Feed sized heat-exchanger pressure drops back into the cycle until they agree."""
    for it in range(20):
        r, rec, gc = size_both(inp)
        new = replace(inp, dp_rec_hp=rec["dp_cold"], dp_rec_lp=rec["dp_hot"], dp_cooler=gc["dp_hot"])
        if max(abs(new.dp_rec_hp - inp.dp_rec_hp), abs(new.dp_cooler - inp.dp_cooler)) < 1e-6:
            break
        inp = new
    r, rec, gc = size_both(inp)
    return inp, r, rec, gc, it


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    cal = calibrate_parasitic()
    inp = Inputs(f_par=cal["fsp"])

    print("He-Xe transport properties (Chapman-Enskog + Wilke / Mason-Saxena) at 700 K")
    for M in (4.0026, 15, 40, 50, 83.8):
        mu, k, Pr = transport(M, 700)
        print(f"  M {M:6.1f} g/mol: mu {mu*1e6:6.2f} uPa.s  k {k:.4f} W/mK  Pr {Pr:.3f}")
    Ms = np.arange(5, 120, 1.0)
    M_min = Ms[np.argmin([transport(M, 700)[2] for M in Ms])]
    print(f"  model Pr minimum at {M_min:.0f} g/mol (Tournier & El-Genk: ~50 g/mol, Pr 0.218)")

    print("\nShaft speed vs compressor inlet pressure for compressor Ns = 0.6 (Balje radial optimum)")
    for N in (45e3, 60e3, 75e3, 90e3):
        p1 = p1_for_Ns(inp, N, 0.6)
        tm = turbomachinery(solve(replace(inp, p1=p1)), N)
        print(f"  {N/1e3:4.0f} krpm: p1 {p1/1e6:.3f} MPa, compressor D2 {tm['D2_mm']:5.1f} mm,"
              f" turbine D4 {tm['D4_mm']:5.1f} mm, turbine Ns {tm['Ns_t']:.2f}")
    N_DES = 75e3
    inp = replace(inp, p1=round(p1_for_Ns(inp, N_DES, 0.6), -4))
    r = solve(inp)
    tm = turbomachinery(r, N_DES)
    g, T, p, m = r["gas"], r["T"], r["p"], r["m_dot"]
    print(f"\nDESIGN: {N_DES/1e3:.0f} krpm, p1 = {inp.p1/1e6:.2f} MPa, m_dot {m:.3f} kg/s")
    print(f"  Compressor: Ns {tm['Ns_c']:.2f}, Ds {tm['Ds_c']:.2f}, D2 {tm['D2_mm']:.1f} mm, tip {tm['U2']:.0f} m/s")
    print(f"  Turbine:    Ns {tm['Ns_t']:.2f}, Ds {tm['Ds_t']:.2f}, D4 {tm['D4_mm']:.1f} mm, tip {tm['U4']:.0f} m/s")

    eta0 = r["eta_e"]
    inp, r, rec, gc, it = converge(inp)
    g, T, p, m = r["gas"], r["T"], r["p"], r["m_dot"]
    tm = turbomachinery(r, N_DES)
    C = m * g.cp
    print(f"\nPressure-drop loop closed in {it} iterations: electrical efficiency {eta0:.2%} -> {r['eta_e']:.2%}")
    print(f"  final: m_dot {m:.3f} kg/s, heat in {r['Q_in']/1e3:.1f} kWt, compressor Ns {tm['Ns_c']:.2f},"
          f" turbine Ns {tm['Ns_t']:.2f}, total dp/p {1 - r['PR_t'] / inp.PR:.2%}")
    print(f"\nRecuperator: duty {r['Q_rec']/1e3:.1f} kWt, NTU {inp.eps/(1-inp.eps):.0f}, UA {rec['UA']:.0f} W/K,"
          f" h {rec['h_hot']:.0f}/{rec['h_cold']:.0f} W/m2K")
    print(f"  area/side {rec['A_side']:.1f} m2, flow length {rec['L']*1e3:.0f} mm, frontal {rec['frontal']*1e4:.0f} cm2")
    print(f"  Re hot {rec['Re_hot']:.0f} / cold {rec['Re_cold']:.0f} (laminar < 2300)")
    print(f"  dp/p LP {rec['dp_hot']:.2%} (target {inp.dp_rec_lp:.1%}), HP {rec['dp_cold']:.2%}"
          f" (assumed {inp.dp_rec_hp:.1%}); mass {rec['mass']:.1f} kg = {r['Q_rec']/1e3/rec['mass']:.2f} kWt/kg"
          f" (Barrett 2003 target 2.3-2.7 kWt/kg)")

    dTg = T[6] - T[1]
    print(f"\nGas cooler (gas -> NaK loop, {PINCH:.0f} K approach): duty {C*dTg/1e3:.1f} kWt, NTU {dTg/PINCH:.1f},"
          f" area {gc['A_side']:.1f} m2, length {gc['L']*1e3:.0f} mm, Re {gc['Re_hot']:.0f},"
          f" dp/p {gc['dp_hot']:.2%}, mass {gc['mass']:.1f} kg")

    Th, Tc = T[6] - PINCH - DT_HP, T[1] - PINCH - DT_HP
    print(f"\nRadiator: rejects {r['Q_rej']/1e3:.1f} kWt, panel {Th:.0f} -> {Tc:.0f} K, eps {EPS_R}, fin eff {ETA_FIN}")
    A_j = radiator_area(364e3, 556, 399, 2, 200, 0.9, 1.0)
    print(f"  Check vs JIMO HRS (364 kWt, 556->399 K, Ts 200 K, two-sided, ideal fins): model planform"
          f" {A_j:.0f} m2 = {2*A_j:.0f} m2 radiating surface; published 170 m2")
    rad = {}
    for name, (n, Ts, desc) in ENV.items():
        rad[name] = radiator_area(r["Q_rej"], Th, Tc, n, Ts)
        print(f"  {name:22} {desc:56} planform {rad[name]:5.1f} m2")

    print("\nRadiator planform vs loss assumption (deep space / lunar vertical)")
    for k in ("optimistic", "fsp", "bpcu"):
        rr = solve(replace(inp, f_par=cal[k]))
        a = [radiator_area(rr["Q_rej"], rr["T"][6] - PINCH - DT_HP, rr["T"][1] - PINCH - DT_HP, *ENV[e][:2])
             for e in ("Deep space", "Lunar eq. vertical")]
        print(f"  {k:10} f_par {cal[k]:.3f}: rejects {rr['Q_rej']/1e3:5.1f} kWt -> {a[0]:5.1f} / {a[1]:5.1f} m2")

    rows = [("Shaft speed", N_DES / 1e3, "krpm"), ("Compressor inlet pressure", inp.p1 / 1e6, "MPa"),
            ("Mass flow", m, "kg/s"),
            ("Compressor Ns", tm["Ns_c"], "-"), ("Compressor tip diameter", tm["D2_mm"], "mm"),
            ("Compressor tip speed", tm["U2"], "m/s"), ("Turbine Ns", tm["Ns_t"], "-"),
            ("Turbine tip diameter", tm["D4_mm"], "mm"), ("Turbine tip speed", tm["U4"], "m/s"),
            ("Recuperator area per side", rec["A_side"], "m2"), ("Recuperator flow length", rec["L"] * 1e3, "mm"),
            ("Recuperator LP dp/p", rec["dp_hot"] * 100, "%"), ("Recuperator HP dp/p", rec["dp_cold"] * 100, "%"),
            ("Recuperator mass", rec["mass"], "kg"), ("Gas cooler area", gc["A_side"], "m2"),
            ("Gas cooler mass", gc["mass"], "kg"), ("Heat rejected", r["Q_rej"] / 1e3, "kWt")]
    rows += [(f"Radiator planform - {k}", v, "m2") for k, v in rad.items()]
    with open("output/sizing_baseline.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Quantity", "Value", "Unit"])
        for a, b, c in rows:
            w.writerow([a, f"{b:.4g}", c])

    fig, ax = plt.subplots(figsize=(6, 3.6), dpi=300)
    bars = ax.bar(list(rad), list(rad.values()), color=["#2c3e50", "#c0392b", "#e67e22"])
    ax.bar_label(bars, fmt="%.1f m²", fontsize=8)
    ax.set_ylabel("Radiator planform area [m²]")
    ax.set_title(f"Radiator for 10 kWe He-Xe CBC ({r['Q_rej']/1e3:.1f} kWt rejected)", fontsize=10)
    ax.grid(axis="y", alpha=0.3); fig.tight_layout(); fig.savefig("output/radiator_environments.png"); plt.close(fig)
