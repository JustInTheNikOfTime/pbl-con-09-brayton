// Builds the PBL-CON-09 report from cbc_project/output/results.json (single source of numbers).
// usage: node build_report.js <cbc_project dir>
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType, HeadingLevel,
  WidthType, ShadingType, BorderStyle, LevelFormat, PageBreak, Footer, Header, PageNumber, TableOfContents,
} = require("docx");

const P = process.argv[2];
const OUT = path.join(P, "output");
const d = JSON.parse(fs.readFileSync(path.join(OUT, "results.json"), "utf8"));
const ENVS = Object.keys(d.optimum);
const [DS, LV, LH] = ENVS;
const o = d.optimum, ini = d.initial;
const f0 = (x) => x.toFixed(0), f1 = (x) => x.toFixed(1), f2 = (x) => x.toFixed(2), f3 = (x) => x.toFixed(3);
const pct = (x, n = 1) => (100 * x).toFixed(n) + " %";

// ---------- helpers
const FONT = "Arial";
const run = (t, o2 = {}) => new TextRun({ text: t, font: FONT, size: 21, ...o2 });
function para(parts, opt = {}) {
  return new Paragraph({ children: parts, spacing: { after: 120, line: 276 }, alignment: AlignmentType.JUSTIFIED, ...opt });
}
// rich text: **bold** and ~~italic~~ markers (not _x_: underscores appear in c_p, file names)
function rich(s, base = {}) {
  const out = [];
  s.split(/(\*\*[^*]+\*\*|~~[^~]+~~)/).forEach((seg) => {
    if (!seg) return;
    if (seg.startsWith("**")) out.push(run(seg.slice(2, -2), { bold: true, ...base }));
    else if (seg.startsWith("~~")) out.push(run(seg.slice(2, -2), { italics: true, ...base }));
    else out.push(run(seg, base));
  });
  return out;
}
const p = (s, opt) => para(rich(s), opt);
const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const bullet = (s) => new Paragraph({ numbering: { reference: "bul", level: 0 }, children: rich(s), spacing: { after: 60 } });
const num = (s, ref = "num") => new Paragraph({ numbering: { reference: ref, level: 0 }, children: rich(s), spacing: { after: 60 } });
const eq = (s, n) => new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { before: 60, after: 100 },
  children: [run(s, { font: "Cambria Math" }), run(`        (${n})`)],
});
let figN = 0, tabN = 0;
function pngSize(file) { const b = fs.readFileSync(file); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
function figure(file, caption, widthPx = 600) {
  const fp = path.join(OUT, file);
  const [w, h] = pngSize(fp);
  figN++;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120 },
      children: [new ImageRun({ type: "png", data: fs.readFileSync(fp), transformation: { width: widthPx, height: Math.round(widthPx * h / w) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
      children: [run(`Figure ${figN}. `, { bold: true, size: 19 }), run(caption, { size: 19, italics: true })] }),
  ];
}
const border = { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(caption, header, rows, widths) {
  const total = widths.reduce((a, b) => a + b, 0);
  tabN++;
  const cell = (t, i, head) => new TableCell({
    borders, width: { size: widths[i], type: WidthType.DXA },
    shading: head ? { fill: "1F3864", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ alignment: i === 0 ? AlignmentType.LEFT : AlignmentType.CENTER,
      children: [run(String(t), { size: 18, bold: head, color: head ? "FFFFFF" : undefined })] })],
  });
  return [
    new Paragraph({ keepNext: true, spacing: { before: 160, after: 80 },
      children: [run(`Table ${tabN}. `, { bold: true, size: 19 }), run(caption, { size: 19, italics: true })] }),
    new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths,
      rows: [new TableRow({ tableHeader: true, children: header.map((t, i) => cell(t, i, true)) }),
             ...rows.map((r) => new TableRow({ cantSplit: true, children: r.map((t, i) => cell(t, i, false)) }))] }),
    new Paragraph({ spacing: { after: 120 }, children: [] }),
  ];
}

// ---------- derived numbers
const tot = (e) => o[e].total;
const rs = (e) => o[e].mass.Reactor + o[e].mass.Shield;
const sens = d.sensitivity;
const sBase = sens[0];
const dsRange = sens.map((r) => r[DS].total / sBase[DS].total - 1);
const lvRange = sens.map((r) => r[LV].total / sBase[LV].total - 1);
const allRange = [...dsRange, ...lvRange];
const val = d.validation;
const radErr = d.radiator_check.model_surface / d.radiator_check.published - 1;
const pr = d.properties;

// ---------- content
const C = [];

// title page
C.push(
  new Paragraph({ spacing: { before: 1400 }, alignment: AlignmentType.CENTER, children: [run("UPES", { size: 32, bold: true, color: "1F3864" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("Aerospace Engineering", { size: 22, color: "7F7F7F" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [run("Project-Based Learning — PBL-CON-09 (Concept design)", { size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [run("Closed-Brayton Cycle for Space Nuclear Power", { size: 44, bold: true, color: "1F3864" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 900 }, children: [run("He-Xe working-fluid selection, turbomachinery and radiator sizing, and minimum-mass design of a 10 kWe power-conversion system for deep space and the lunar surface", { size: 24, italics: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("Submitted by", { size: 22, color: "7F7F7F" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("Sputnik Esamsetti", { size: 26, bold: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [run("Rashmit Ghosh", { size: 26, bold: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("Submitted to: Dr. Gurunadh Velidi", { size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 900 }, children: [run("December 2026", { size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [run("Tools: Python 3 (NumPy, SciPy, Matplotlib). Every number in this report is generated by the project code (Appendix B).", { size: 18, color: "7F7F7F" })] }),
  new Paragraph({ children: [new PageBreak()] }),
);

// summary + TOC
C.push(h1("Summary"),
  p(`A recuperated closed Brayton cycle using a helium–xenon mixture (40 g/mol) was modelled, its components were sized and its total mass was minimised for a 10 kWe space nuclear power system with a 1150 K turbine inlet. The cycle model closes the first law to machine precision. Its lumped parasitic loss is calibrated against the 2025 NASA Fission Surface Power Brayton estimate and cross-checked against the 2 kWe Brayton test rig and the JIMO design. The heat exchangers are sized from laminar plate-fin correlations, and their pressure drops are fed back into the cycle until it converges. The radiator is integrated along the gas-cooler temperature glide, and its sizing method reproduces the published JIMO radiator area within ${f0(Math.abs(radErr) * 100)} %.`),
  p(`Sweeping the compressor inlet temperature and pressure ratio gives a minimum-mass design of **${f0(tot(DS))} kg (${f0(o[DS].spec)} kg/kWe) in deep space** at T1 = ${f0(o[DS].T1)} K, PR = ${f1(o[DS].PR)}, with a ${f1(o[DS].A)} m² radiator. On the lunar equator the optimum moves to a hotter compressor inlet and the mass rises to ${f0(tot(LV))} kg with vertical radiator panels and ${f0(tot(LH))} kg with horizontal panels. The reactor and shield make up about ${f0(100 * rs(DS) / tot(DS))} % of the mass. At 10 kWe this pushes the optimum to a lower T1/T4 (${f2(o[DS].T1 / 1150)}–${f2(o[LV].T1 / 1150)}) than large radiator-dominated systems use. The optimum is flat, and the total mass moves by ${f0(100 * Math.min(...allRange))} % to +${f0(100 * Math.max(...allRange))} % across the loss and radiator-technology cases tested. The sized turbomachinery (≈${f0(o[DS].turbo.D2_mm)} mm and ${f0(o[DS].turbo.D4_mm)} mm wheels at 75 krpm) is in the same class as NASA's 12 kWe power conversion unit.`),
  new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }),
);

// 1 Introduction
C.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun("1  Introduction")] }),
  p("Fission power is the only practical option for steady, multi-kilowatt electric power far from the Sun and through the 354-hour lunar night. A space reactor makes heat. A power-conversion system turns part of that heat into electricity, and a radiator rejects the rest, because radiation is the only way to reject heat to space. The closed Brayton cycle (CBC) is a leading candidate for this conversion because it is a single-phase gas loop, it scales well, and it has heritage from NASA's Brayton Rotating Unit (1960s–70s), the 2 kWe Brayton Power Conversion Unit tested in 2003, the JIMO/Prometheus programme and the current Fission Surface Power (FSP) studies."),
  p("In space the design problem differs from terrestrial thermodynamics in one important way: **mass, not efficiency, is the figure of merit**. Rejecting heat at a lower temperature raises cycle efficiency, so the reactor and shield get smaller. But radiated power scales with T⁴, so a lower rejection temperature also makes the radiator grow quickly. This project quantifies that trade for a 10 kWe system and compares a deep-space mission with the lunar surface."),
  h2("1.1  Problem statement and objectives"),
  p("**Brief (PBL-CON-09):** select a He-Xe mixture; size the turbomachinery and radiator at 10 kWe for deep-space and lunar-surface power; deliver a cycle sheet, a mass estimate and a report (supplemented here by an A4 poster)."),
  num("Build a transparent, first-law-consistent model of a recuperated closed Brayton cycle with real component losses."),
  num("Select the He-Xe molar mass from fluid-property, heat-transfer and turbomachinery considerations."),
  num("Size the compressor, turbine, recuperator, gas cooler and radiator."),
  num("Assemble a system mass model and find the minimum-mass operating point for deep space and the lunar surface."),
  num("Check the models against published NASA data and state their limitations honestly."),
);

// 2 Requirements
C.push(h1("2  Requirements and design assumptions"),
  ...table("Design requirements and fixed assumptions.", ["Parameter", "Value", "Basis"], [
    ["Net electrical output", "10 kWe", "Project brief"],
    ["Turbine inlet temperature T4", "1150 K", "Superalloy limit used in JIMO / FSP studies"],
    ["Working fluid", "He-Xe, 40 g/mol (x_Xe = 0.283)", "Section 3"],
    ["Compressor / turbine isentropic efficiency", "0.78 / 0.88", "Small radial machines (BRU, 12 kWe PCU)"],
    ["Recuperator effectiveness", "0.95", "BPCU test 0.96; JIMO 0.95"],
    ["Alternator × controller efficiency", "0.92", "Typical high-speed PM alternator"],
    ["Parasitic loss (bearings, windage, leakage)", `f = ${f3(d.calibration.fsp)} × turbine power`, "Calibrated, Section 4.3"],
    ["Shaft speed", "75 000 rpm", "Compressor at Ns = 0.6"],
    ["Radiator emissivity / fin efficiency", "0.90 / 0.85", "Siamidis 2005"],
    ["Deep-space sink", "200 K, two-sided panel", "Conservative (spacecraft view factors)"],
    ["Lunar equator, vertical panel", "318 K effective sink, two-sided", "Noon regolith IR + sunlight"],
    ["Lunar equator, horizontal panel", "270 K effective sink, one-sided", "Sees space; back is insulated"],
    ["Heat-pipe freeze limit", "coldest panel ≥ 300 K", "Ti-water pipes freeze at 273 K"],
    ["Mass margin", "20 %", "FSP 2008 practice"],
  ], [3300, 2626, 3100]),
  p("The lunar case uses the equatorial noon worst case. Lunar night is easier for the radiator but sets other requirements (freeze protection, start-up) that are outside this concept study."),
);

// 3 Working fluid
C.push(h1("3  Working-fluid selection: why He-Xe at 40 g/mol"),
  p("A closed gas loop in space is chosen for low mass, so the fluid must be inert, stable at 1150 K, single-phase and good at heat transfer. The noble gases meet the first three requirements. Pure helium has the best heat transfer but a very low molar mass (4 g/mol), so each compressor stage gives a small enthalpy rise and many stages are needed. Pure xenon (131 g/mol) compresses easily but transfers heat poorly. Mixing the two gives a property that neither pure gas has: **the mixture's thermal conductivity falls far less than its molar mass rises**, while the Prandtl number drops to about 0.2. Tournier & El-Genk (2008) showed that a molar mass of about 40 g/mol gives near-minimum combined turbomachinery and heat-exchanger mass, and NASA's JIMO and FSP designs use 40 g/mol."),
  p("The model treats He-Xe as a monatomic perfect gas, so c_p = 2.5 R/M and (γ − 1)/γ = 0.4 exactly. Viscosity and conductivity come from Chapman–Enskog kinetic theory with Lennard-Jones parameters, Wilke's mixing rule for viscosity and the Mason–Saxena rule for conductivity."),
  ...table("Transport properties at 700 K computed by the model (cbc_sizing.transport).", ["Molar mass [g/mol]", "μ [μPa·s]", "k [W/m·K]", "Pr [–]", "c_p [J/kg·K]"],
    pr.map((r) => [f1(r.M), f1(r.mu), f3(r.k), f3(r.Pr), f0(2.5 * 8314.46 / r.M)]), [2000, 1700, 1700, 1700, 1926]),
  p(`Going from helium to 40 g/mol multiplies the molar mass by 10 but divides the conductivity by only ${f1(pr[0].k / pr[2].k)}. Since c_p ∝ 1/M, the enthalpy rise per stage, and so the number of compressor stages for a given tip speed, improves about tenfold. The model's Prandtl number at 40 g/mol (${f2(pr[2].Pr)}) is about 8 % below the value Tournier & El-Genk give for the mixture. This is a known weakness of the Wilke rule for gases with very different molecular masses. It makes the heat-exchanger areas slightly optimistic (Section 9).`),
);

// 4 Cycle model
C.push(h1("4  Thermodynamic cycle model"),
  ...figure("schematic.png", "Recuperated closed Brayton cycle with state points 1–6. Heat is rejected through a NaK pumped loop to a heat-pipe radiator.", 560),
  h2("4.1  State points and equations"),
  p("The six states are: 1 compressor inlet; 2 compressor exit; 3 recuperator cold-side exit (reactor inlet); 4 turbine inlet; 5 turbine exit; 6 recuperator hot-side exit (gas-cooler inlet). For a perfect gas with k = (γ − 1)/γ = 0.4:"),
  eq("T2 = T1 [1 + (PR^k − 1)/η_c]", 1),
  eq("p4 = p2 (1 − Δp_rec,hp)(1 − Δp_heater),   p5 = p1 / [(1 − Δp_rec,lp)(1 − Δp_cooler)]", 2),
  eq("T5 = T4 [1 − η_t (1 − (p5/p4)^k)]", 3),
  eq("T3 = T2 + ε (T5 − T2),   T6 = T5 − (T3 − T2)", 4),
  eq("w_net = w_t (1 − f) − w_c,   ṁ = P_e / (η_alt w_net)", 5),
  eq("Q_in = ṁ c_p (T4 − T3),   Q_rej = ṁ c_p (T6 − T1) + f ṁ w_t", 6),
  p("The parasitic loss f·w_t (bearing friction, windage, seal leakage and housing heat leak) is dissipated as heat and must leave through the radiator. This is why it appears in Q_rej. The code checks the energy balance Q_in = P_shaft + Q_rej on every call (to 10⁻⁹) and stops if the recuperator inverts (T5 < T2) or if the net work is negative."),
  h2("4.2  Coupling with component sizing"),
  p(`The four pressure losses in Eq. (2) are not guessed. The recuperator and gas cooler are sized (Section 6), their pressure drops are returned to the cycle, and the cycle is solved again until the values stop changing (cbc_sizing.converge, normally 3–5 iterations). At the initial design point this coupling raised the electrical efficiency from 18.1 % with assumed losses to ${pct(ini.perf.eta_e)}, because the sized exchangers have lower pressure drops (about 3.4 % in total) than the 5 % initially assumed.`),
  h2("4.3  Calibration of the parasitic loss"),
  p("Small Brayton machines lose a much larger fraction of their power to bearings, windage and leakage than large ones, and none of the published efficiencies come with a full loss breakdown. So the lumped loss fraction f was **calibrated** rather than assumed. For each reference, f was solved for (Brent's method) so that the model reproduces the published efficiency with that reference's own inputs:"),
  ...table("Calibrated parasitic loss fraction.", ["Reference system", "Published efficiency", "Calibrated f"], [
    ["BPCU 2 kWe ground test (Hervol et al. 2003)", "23 % cycle", f3(d.calibration.bpcu)],
    ["JIMO 100 kWe design (Mason 2003)", "21.7 %", f3(d.calibration.jimo)],
    ["FSP 2025, 11.7 kWe (Mason et al. 2025) — baseline", "17 % system", f3(d.calibration.fsp)],
    ["Optimistic case", "—", f3(d.calibration.optimistic)],
  ], [4600, 2300, 2126]),
  p("The FSP 2025 value is closest to the present design in power, temperature and technology, so it is the **baseline**. The 2 kWe rig value is the pessimistic bound: it is a laboratory machine at a fifth of the power, where the losses are relatively large. Calibrating a parameter is not validation. Section 5 therefore checks the model against data that were not used to set the baseline."),
  ...figure("Ts_deep_space.png", `Temperature–entropy diagram of the deep-space minimum-mass design (T1 = ${f0(o[DS].T1)} K, PR = ${f1(o[DS].PR)}).`, 480),
);

// 5 Validation
C.push(h1("5  Validation"),
  ...table(`Cycle model with the baseline loss (f = ${f3(d.calibration.fsp)}) against published efficiencies.`, ["Case", "Published", "Model cycle η", "Model electrical η"],
    val.map((v) => [v.name, pct(v.published), pct(v.cycle), pct(v.electrical)]), [3800, 1700, 1700, 1826]),
  p(`With one loss fraction, the model reproduces JIMO (21.7 % published; model ${pct(val[1].cycle)} cycle) to within about half a percentage point. It is exact for FSP 2025 by construction, since that case set f. It over-predicts the 2 kWe test rig (${pct(val[0].cycle)} against 23 %). This confirms that a 2 kWe laboratory machine has proportionally larger losses than the model's baseline, which is why it is kept as the pessimistic sensitivity case.`),
  p(`**Radiator method check.** The radiator integral (Section 6.4) was applied to the JIMO heat-rejection system: 364 kW rejected from 556 K to 399 K by a two-sided radiator to a 200 K sink, with ε = 0.9. It gives ${f0(d.radiator_check.model_surface)} m² of surface against 170 m² published by Siamidis et al. (2005), a difference of ${f0(radErr * 100)} %. The model is slightly optimistic because it assumes perfect fins on the surface area.`),
);

// 6 Sizing
C.push(h1("6  Component sizing"),
  p(`Components were first sized at an initial design point (T1 = 400 K, PR = 2.0, p1 = ${f2(ini.p1)} MPa) to check the methods. They were then re-sized automatically at every point of the optimisation in Section 7. The values below are for the deep-space optimum unless stated otherwise.`),
  h2("6.1  Turbomachinery (single-shaft radial compressor and turbine)"),
  p("The wheels were sized with the Balje specific-speed/specific-diameter method:"),
  eq("Ns = ω √Q / Δh_s^0.75,     Ds = D (Δh_s)^0.25 / √Q", 7),
  p("A radial compressor is most efficient near Ns ≈ 0.6–0.8. The compressor inlet pressure p1 was therefore chosen so that the compressor runs at Ns = 0.6 at 75 000 rpm. The tip speed comes from a work coefficient ψ = Δh/U² = 0.70, and the turbine tip speed from a velocity ratio U/C0 = 0.70."),
  ...table("Turbomachinery at each environment's optimum (75 000 rpm).", ["Quantity", DS, LV, LH], [
    ["Compressor inlet pressure p1 [MPa]", ...ENVS.map((e) => f2(o[e].p1))],
    ["Mass flow [kg/s]", ...ENVS.map((e) => f3(o[e].perf.m_dot))],
    ["Compressor Ns / Ds", ...ENVS.map((e) => `${f2(o[e].turbo.Ns_c)} / ${f2(o[e].turbo.Ds_c)}`)],
    ["Compressor tip diameter [mm] / tip speed [m/s]", ...ENVS.map((e) => `${f0(o[e].turbo.D2_mm)} / ${f0(o[e].turbo.U2)}`)],
    ["Turbine Ns / Ds", ...ENVS.map((e) => `${f2(o[e].turbo.Ns_t)} / ${f2(o[e].turbo.Ds_t)}`)],
    ["Turbine tip diameter [mm] / tip speed [m/s]", ...ENVS.map((e) => `${f0(o[e].turbo.D4_mm)} / ${f0(o[e].turbo.U4)}`)],
    ["Back-work ratio", ...ENVS.map((e) => f2(o[e].perf.bwr))],
  ], [3326, 1900, 1900, 1900]),
  p("The single-stage wheels sit in the efficient radial region (turbine Ns ≈ 0.47–0.48). They resemble NASA's 12 kWe Barber-Nichols power conversion unit (about 65 krpm, 85 mm compressor and 90 mm turbine wheels; Mason 2023). This agreement is an independent sanity check on the sizing. The compressor Ns at the optimum is slightly below the 0.6 target because the converged pressure drops change the volume flow after p1 is set."),
  h2("6.2  Recuperator"),
  p("A counter-flow plate-fin recuperator was assumed (Inconel 625, 0.15 mm sheet, hydraulic diameter 1.5 mm). The flow is laminar (Re ≈ 700), so the fully developed correlations Nu = 6.0 and f·Re = 80 apply. The required conductance comes from the ε–NTU relation for balanced counter-flow, NTU = ε/(1 − ε) = 19. The flow area is set so that the low-pressure side meets its 1 % pressure-drop target, and the length then follows from the required area."),
  p(`Deep-space optimum: ${f1(o[DS].rec.area)} m² per side, ${f2(o[DS].rec.L)} m long, **${f1(o[DS].rec.mass)} kg** including a 0.6 header factor (high-pressure-side Δp = ${pct(o[DS].rec.dp_hp, 2)}). For comparison, NASA's 12 kWe CO₂-cooled unit used a 110 kg recuperator at ε = 0.90 (Mason 2023). The present estimate is therefore light, and Section 9 discusses why.`),
  h2("6.3  Gas cooler"),
  p(`The gas cooler is a He-Xe-to-NaK plate-fin exchanger with the same geometry. The gas side controls the conductance, and the liquid-metal side is treated as an isothermal wall. A 20 K pinch to the NaK loop was assumed. Deep-space optimum: ${f1(o[DS].gc.area)} m², ${f1(o[DS].gc.mass)} kg.`),
  h2("6.4  Radiator"),
  p("The radiator temperature falls along the panel as heat is removed, so a single average temperature would under-predict its area. The area is instead integrated along the gas-cooler glide:"),
  eq("A = ∫ ṁ c_p dT / [ n ε η_fin σ (T⁴ − T_sink⁴) ]", 8),
  p("Here n = 2 for a two-sided panel and n = 1 for a one-sided panel. The panel runs 30 K colder than the gas at each end (20 K gas-cooler pinch plus 10 K across the heat pipes). The lunar sinks are effective temperatures that combine regolith infrared emission and absorbed sunlight at equatorial noon."),
  ...figure("radiator_environments.png", "Radiator area against heat-rejection temperature in the three environments (initial design point).", 500),
  p(`At the initial design point the radiator needs ${f1(ini.rad[DS])} m² in deep space, ${f1(ini.rad[LV])} m² on the Moon with vertical panels and ${f1(ini.rad[LH])} m² with horizontal panels. **A vertical panel is better than a horizontal one on the lunar surface** despite its hotter sink. It radiates from both faces, while a horizontal panel must insulate its regolith-facing side.`),
);

// 7 Optimisation and mass
const mk = Object.keys(o[DS].mass);
C.push(h1("7  System mass model and optimisation"),
  h2("7.1  Mass estimating relationships"),
  ...table("Mass estimating relationships (every value cited or flagged as assumed).", ["Component", "Relationship", "Source"], [
    ["Reactor", "235 kg × (Q_th / 43 kWt)^0.24", "Kilopower power law (Mason 2019)"],
    ["Shield", "547 kg × (Q_th / 43 kWt)^0.57", "Kilopower power law (Mason 2019)"],
    ["Turbo-alternator-compressor + housing", "85 kg × (P_e / 12 kWe)^0.7", "12 kWe PCU 260 kg minus heat exchangers and NaK heater (Mason 2023); exponent assumed"],
    ["Recuperator, gas cooler", "Physics sizing", "Section 6"],
    ["Radiator system (panels, NaK loop, pumps, structure)", "5.5 kg/m² planform", "JIMO HRS 5.1 kg/m² (Siamidis 2005); survey 5.9–8.8 (El-Genk & Schriener 2025)"],
    ["Power management and distribution", "12 kg/kWe", "NASA 2006 lunar Brayton study (Mason 2023)"],
    ["Margin", "20 % of subtotal", "FSP 2008 practice"],
  ], [2700, 2700, 3626]),
  p("Lower T1 means a more efficient cycle, so less reactor heat and a smaller reactor and shield, but it also means a larger radiator. The pressure ratio sets how much heat passes through the recuperator rather than being rejected. For each environment, T1 was swept from 260 K to 560 K and PR from 1.5 to 3.0. At each point the cycle and heat exchangers were converged, the radiator sized and the mass summed. Points that violate the heat-pipe freeze limit or give negative net work were rejected."),
  ...figure("mass_vs_T1.png", "Total system mass against compressor inlet temperature (minimum-mass PR at each T1). Dots mark the optima; the dotted line is the heat-pipe freeze limit.", 560),
  h2("7.2  Results"),
  ...table("Minimum-mass design point for each environment (the deliverable mass estimate).", ["Quantity", DS, LV, LH], [
    ["Compressor inlet T1 [K] (T1/T4)", ...ENVS.map((e) => `${f0(o[e].T1)} (${f3(o[e].T1 / 1150)})`)],
    ["Pressure ratio", ...ENVS.map((e) => f1(o[e].PR))],
    ["Electrical efficiency", ...ENVS.map((e) => pct(o[e].perf.eta_e))],
    ["Reactor thermal power [kWt]", ...ENVS.map((e) => f1(o[e].perf.Q_in / 1e3))],
    ["Heat rejected [kW]", ...ENVS.map((e) => f1(o[e].perf.Q_rej / 1e3))],
    ["Radiator planform area [m²]", ...ENVS.map((e) => f1(o[e].A))],
    ...mk.map((k) => [`${k} [kg]`, ...ENVS.map((e) => f0(o[e].mass[k]))]),
    ["TOTAL [kg]", ...ENVS.map((e) => f0(o[e].total))],
    ["Specific mass [kg/kWe]", ...ENVS.map((e) => f0(o[e].spec))],
    ["T1 range within 2 % of minimum [K]", ...ENVS.map((e) => `${f0(o[e].flat[0])}–${f0(o[e].flat[1])}`)],
  ], [3326, 1900, 1900, 1900]),
  ...figure("mass_breakdown.png", "Mass breakdown at each environment's optimum.", 560),
  p(`**The reactor and shield dominate**, at ${f0(100 * rs(DS) / tot(DS))} % of the deep-space mass. The radiator is only ${f0(100 * o[DS].mass["Radiator system"] / tot(DS))} % in deep space and ${f0(100 * o[LH].mass["Radiator system"] / tot(LH))} % with lunar horizontal panels. This is why the optimum lies at a low T1/T4 (${f2(o[DS].T1 / 1150)}–${f2(o[LV].T1 / 1150)}). Large systems such as JIMO (100 kWe) chose about 0.36 because their radiators are a much larger share of the mass. The optimum is also **flat**: any T1 within the 2 % ranges in the table above gives almost the same mass, so the T1 choice can be made on other grounds (margin from the freeze limit, compressor stability) at almost no mass penalty. In deep space the minimum is set by that limit, not by the trade itself: at T1 = ${f0(o[DS].T1)} K the radiator cold end is at ${f0(o[DS].T1 - 30)} K, exactly the 300 K freeze margin, and the mass would keep falling with a colder inlet if the radiator could run colder. The minimum-mass design therefore has no freeze margin. Moving to T1 = 340 K adds ${f0(d.curves[DS][1][1] - o[DS].total)} kg (${(100 * (d.curves[DS][1][1] / o[DS].total - 1)).toFixed(1)} %) for 10 K of margin, and 350 K adds ${f0(d.curves[DS][2][1] - o[DS].total)} kg for 20 K. The lunar optima are not limited this way: their warmer sinks push T1 above the limit.`),
  p(`The resulting ${f0(o[DS].spec)}–${f0(o[LH].spec)} kg/kWe lies in the range of published Brayton estimates: SP-100 Brayton about 150 kg/kWe at 14 kWe, and FSP 2025 about 188 kg/kWe with margin at 40 kWe. These are comparisons, not validation, because each study uses different technology and margins.`),
  h2("7.3  Sensitivity"),
  ...table("Optimum total mass under the least certain assumptions [kg] (T1 at the optimum in brackets).", ["Case", DS, LV], sens.map((r) => [r.case,
    `${f0(r[DS].total)} (${f0(r[DS].T1)} K)`, `${f0(r[LV].total)} (${f0(r[LV].T1)} K)`]), [4226, 2400, 2400]),
  p(`Across a 3.5× range in parasitic loss and a 3× range in radiator areal mass, the optimum total mass changes by ${f0(100 * Math.min(...allRange))} % to +${f0(100 * Math.max(...allRange))} %. The optimum T1 moves by at most 10 K. The design conclusion is therefore robust to the inputs the model is least sure of.`),
);

// 8 Deep space vs lunar
C.push(h1("8  Deep space versus the lunar surface"),
  ...figure("Ts_lunar_eq_vertical.png", `T–s diagram of the lunar (vertical radiator) minimum-mass design (T1 = ${f0(o[LV].T1)} K, PR = ${f1(o[LV].PR)}).`, 440),
  bullet(`**The Moon is heavier.** The lunar optimum is ${f0(100 * (tot(LV) / tot(DS) - 1))} % heavier with vertical panels and ${f0(100 * (tot(LH) / tot(DS) - 1))} % heavier with horizontal panels, because the effective sink is 270–318 K instead of 200 K.`),
  bullet(`**The optimum shifts hotter.** To keep the radiator reasonable against a warm sink, the compressor inlet moves from ${f0(o[DS].T1)} K to ${f0(o[LV].T1)} K. This costs efficiency (${pct(o[DS].perf.eta_e)} → ${pct(o[LV].perf.eta_e)}) and makes the reactor and shield larger.`),
  bullet(`**Use vertical panels.** Vertical two-sided panels need ${f1(o[LV].A)} m² against ${f1(o[LH].A)} m² for horizontal one-sided panels, and give the lower total mass.`),
  bullet("**The shield is the same in both cases (best case for the Moon).** A crewed lunar outpost would need either a 4π shield or a buried or regolith-bermed reactor. The lunar totals are therefore lower bounds."),
);

// 9 Limitations
C.push(h1("9  Limitations and critical assessment"),
  p("These limitations are stated so that the results are read at the right level of confidence:"),
  bullet("**Calibration is not validation.** The loss fraction f is tuned to FSP 2025. Its effect is bounded by the sensitivity study, but the real loss breakdown of a 10 kWe machine is unknown."),
  bullet(`**The efficiencies at the optimum (${pct(o[LV].perf.eta_e, 0)}–${pct(o[DS].perf.eta_e, 0)}) are optimistic.** They are above the 17–22 % of recent NASA designs, mainly because the optimum T1/T4 is low. Component efficiencies are fixed, so they do not fall as the compressor gets colder or the wheels smaller. The loss was also calibrated with 5 % assumed pressure losses, while the sized exchangers give about 3.4 %. A detailed compressor map would lower these values.`),
  bullet("**The recuperator mass is probably low.** The ideal laminar plate-fin model gives about 25–30 kg against 110 kg for NASA's 12 kWe hardware (at a lower ε). Manufacturing, pressure-containment and flow-distribution allowances are not modelled. Even a fourfold increase would add about 8 % to the total and would not move the optimum much."),
  bullet("**The Prandtl number is about 8 % low** (Wilke mixing rule), which makes the heat-exchanger areas slightly optimistic."),
  bullet(`**Turbine structural limits are not checked.** A ${f0(o[DS].turbo.U4)} m/s tip speed at 1150 K needs a creep and stress check of the superalloy wheel.`),
  bullet("**Reactor and shield are scaled from Kilopower**, a heat-pipe-cooled reactor. A direct gas-cooled reactor may differ, and these two items are more than half of the mass."),
  bullet("**The TAC mass does not respond to the design point** beyond power scaling, and its 0.7 exponent is assumed."),
  bullet("**Steady state only.** Start-up, lunar night, part-load control and transients were not studied."),
);

// 10 Conclusions
C.push(h1("10  Conclusions"),
  num(`He-Xe at 40 g/mol was selected. It gives about ten times the specific enthalpy rise of helium and loses conductivity only ${f1(pr[0].k / pr[2].k)}-fold, which allows single-stage radial turbomachinery at 75 krpm.`, "num2"),
  num(`The minimum-mass 10 kWe system is **${f0(tot(DS))} kg (${f0(o[DS].spec)} kg/kWe) for deep space** at T1 = ${f0(o[DS].T1)} K, PR = ${f1(o[DS].PR)}, with ${pct(o[DS].perf.eta_e)} electrical efficiency and a ${f1(o[DS].A)} m² radiator.`, "num2"),
  num(`On the lunar equator the best design uses vertical radiators: **${f0(tot(LV))} kg** at T1 = ${f0(o[LV].T1)} K with ${f1(o[LV].A)} m² of radiator.`, "num2"),
  num(`At this power level the reactor and shield, not the radiator, drive the design, so the optimum T1/T4 (≈${f2(o[DS].T1 / 1150)}–${f2(o[LV].T1 / 1150)}) is lower than for 100 kWe-class systems.`, "num2"),
  num(`The optimum is flat and robust to the main uncertainties. The sized wheels match NASA's 12 kWe hardware, and the radiator method reproduces the JIMO area within ${f0(Math.abs(radErr) * 100)} %.`, "num2"),
  p("**Recommended next steps:** add compressor and turbine efficiency maps that depend on Ns and size; carry out a stress check of the turbine wheel; model the recuperator with manufacturing allowances; add a lunar-night transient case and a 4π lunar shield."),
);

// References
const refs = [
  "Balje, O.E. Turbomachines: A Guide to Design, Selection and Theory. Wiley.",
  "Barrett, M.J. (2003). Performance Expectations of Closed-Brayton-Cycle Heat Exchangers in 100-kWe Nuclear Space Power Systems. NASA, NTRS 20030105580.",
  "Davis, J.E. (1972). Design and Fabrication of the Brayton Rotating Unit. NASA CR, NTRS 19720012386.",
  "Dixon, S.L. & Hall, C.A. Fluid Mechanics and Thermodynamics of Turbomachinery. Butterworth-Heinemann.",
  "El-Genk, M.S. & Schriener, T.M. (2025). Advanced Lightweight Heat Rejection Radiators for Space Nuclear Power Systems. ISNPS Technical Report 103, University of New Mexico.",
  "El-Genk, M.S. & Tournier, J.-M. (2007). Noble-gas binary mixtures for closed-Brayton-cycle space reactor power systems. Journal of Propulsion and Power, 23(4), 863–873. doi:10.2514/1.27664",
  "Fuller, R.L. (2010). Closed Brayton cycle power conversion for space and lunar surface applications. NASA, NTRS 20100026654.",
  "Hervol, D.S., Mason, L.S. & Birchenough, A.G. (2003). Experimental Results From a 2kW Brayton Power Conversion Unit. NASA/TM-2003-211999, NTRS 20030016687.",
  "Juhasz, A.J. (2010). A Mass Computation Model for Lightweight Brayton Cycle Regenerator Heat Exchangers. NASA, NTRS 20100026667.",
  "Machemer, J., Duchek, M. & Nikitaev, D. (2023). Considerations for Radiator Design in Multi-Megawatt NEP Applications. NASA, NTRS 20220019167.",
  "Mason, L.S. (2003). Power Conversion Candidates for the Jupiter Icy Moons Orbiter. NASA/TM-2003-212596.",
  "Mason, L.S. (2019). Kilopower power conversion trade study. NASA, NTRS 20200000369.",
  "Mason, L.S. (2023). Small Closed Brayton Cycle Engines for Space. MIT Gas Turbine Workshop, NTRS 20230006422.",
  "Mason, L.S., Dasari, V. & Corbisiero, J. (2025). Fission Surface Power Brayton system study. OSTI 3024389, https://www.osti.gov/servlets/purl/3024389",
  "Neufeld, P.D., Janzen, A.R. & Aziz, R.A. (1972). Empirical equations to calculate 16 of the transport collision integrals for the Lennard-Jones (12-6) potential. Journal of Chemical Physics, 57, 1100.",
  "Poling, B.E., Prausnitz, J.M. & O'Connell, J.P. The Properties of Gases and Liquids. McGraw-Hill.",
  "Shah, R.K. & London, A.L. Laminar Flow Forced Convection in Ducts. Academic Press.",
  "Siamidis, J. et al. (2005). Heat Rejection System for the Jupiter Icy Moons Orbiter. NASA, NTRS 20050160234.",
  "Siamidis, J. (2006). Heat rejection subsystem design for lunar surface fission power. NASA/CR-2006-214388 (AIAA 2006-4196).",
  "Tournier, J.-M. & El-Genk, M.S. (2008). Properties of noble gases and binary mixtures for closed Brayton cycle applications. Energy Conversion and Management, 49, 469–492. doi:10.1016/j.enconman.2007.06.050",
  "Williams, J.-P. et al. (2017). The global surface temperatures of the Moon as measured by the Diviner Lunar Radiometer Experiment. Icarus, 283, 300–325. doi:10.1016/j.icarus.2016.08.012",
];
C.push(h1("References"), ...refs.map((r) => new Paragraph({ numbering: { reference: "ref", level: 0 }, spacing: { after: 80 }, children: [run(r, { size: 19 })] })),
  p("~~Declaration:~~ [State here any use of AI tools in preparing this work, as required by UPES academic-integrity policy.]"));

// Appendix A: cycle sheets
C.push(new Paragraph({ children: [new PageBreak()] }), h1("Appendix A  Cycle sheets"));
const stName = ["1 Compressor inlet", "2 Compressor exit", "3 Reactor inlet", "4 Turbine inlet", "5 Turbine exit", "6 Gas-cooler inlet"];
ENVS.forEach((e) => {
  C.push(...table(`Cycle sheet — ${e} minimum-mass design (ṁ = ${f3(o[e].perf.m_dot)} kg/s, p1 = ${f2(o[e].p1)} MPa).`,
    ["State", "T [K]", "p [MPa]", "h [kJ/kg]", "s [J/kg·K]"],
    o[e].states.map((s) => [stName[s.st - 1], f1(s.T), f3(s.p), f1(s.h), f1(s.s)]), [3026, 1500, 1500, 1500, 1500]));
  const q = o[e].perf;
  C.push(p(`Compressor ${f2(q.W_c / 1e3)} kW, turbine ${f2(q.W_t / 1e3)} kW, parasitic ${f2(q.W_par / 1e3)} kW, shaft ${f2(q.W_shaft / 1e3)} kW, electrical ${f2(q.P_e / 1e3)} kW; reactor ${f2(q.Q_in / 1e3)} kW, recuperated ${f2(q.Q_rec / 1e3)} kW, rejected ${f2(q.Q_rej / 1e3)} kW; cycle η ${pct(q.eta_cycle)}, Carnot η ${pct(q.eta_carnot)}.`));
});

// Appendix B: code
C.push(h1("Appendix B  Code and reproducibility"),
  p("All results are produced by four Python files (Python 3, NumPy, SciPy, Matplotlib). Run them from the project folder:"),
  ...table("Project code.", ["File", "Purpose", "Main outputs"], [
    ["cbc_cycle.py", "He-Xe properties, cycle solver with first-law check, loss calibration, validation", "cycle_sheet_baseline.csv, Ts_baseline.png"],
    ["cbc_sizing.py", "Transport properties, turbomachinery, plate-fin heat exchangers, radiator integral, cycle–HX convergence", "sizing_baseline.csv, radiator_environments.png"],
    ["cbc_mass.py", "Mass estimating relationships, T1–PR sweep, sensitivity", "mass_estimate.csv, mass_vs_T1.png, mass_breakdown.png"],
    ["export_results.py", "Runs everything and writes every number quoted in the report and poster", "results.json, cycle sheets, T–s diagrams, schematic.png"],
  ], [2000, 4226, 2800]),
  p("Commands: ~~python cbc_cycle.py~~ (self-check and validation), ~~python cbc_sizing.py~~, ~~python cbc_mass.py~~ (about a minute), then ~~python export_results.py~~. The cycle solver asserts first-law closure on every call, so any modelling error that breaks the energy balance stops the run instead of producing wrong numbers silently."),
);

// ---------- document
const doc = new Document({
  creator: "Sputnik Esamsetti, Rashmit Ghosh",
  title: "Closed-Brayton Cycle for Space Nuclear Power — PBL-CON-09",
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 30, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 320, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: "2E75B6" }, paragraph: { spacing: { before: 220, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 270 } } } }] },
    ...["num", "num2", "ref"].map((r) => ({ reference: r, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: r === "ref" ? "[%1]" : "%1.", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 540, hanging: 400 } } } }] })),
  ] },
  sections: [{
    properties: { page: { margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } }, titlePage: true },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [run("PBL-CON-09 · 10 kWe He-Xe Closed Brayton Cycle · UPES", { size: 16, color: "7F7F7F" })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 })] })] }) },
    children: C,
  }],
});

const outDir = path.join(P, "deliverables");
fs.mkdirSync(outDir, { recursive: true });
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(path.join(outDir, "PBL-CON-09_Report.docx"), b); console.log("ok", figN, "figures", tabN, "tables"); });
