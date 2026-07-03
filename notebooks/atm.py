import marimo

__generated_with = "0.0.0"
app = marimo.App()


@app.cell
def _():
    import marimo as mo

    return mo


@app.cell
def _(mo):
    # --- Inputs (UI elements for display, .value for computation) ---
    planet_atm_pressure = mo.ui.number(
        start=0.0,
        stop=100.0,
        step=0.01,
        value=1.0,
        label="Atmospheric Pressure (atm) — Earth = 1 atm",
    )

    planet_atm_o2 = mo.ui.number(
        start=0.0,
        stop=1.0,
        step=0.001,
        value=0.2095,
        label="O₂ fraction — Earth ≈ 0.2095",
    )

    planet_atm_co2 = mo.ui.number(
        start=0.0,
        stop=1.0,
        step=0.0001,
        value=0.0004,
        label="CO₂ fraction — Earth ≈ 0.0004",
    )

    planet_atm_ar = mo.ui.number(
        start=0.0,
        stop=1.0,
        step=0.0001,
        value=0.0093,
        label="Ar fraction — Earth ≈ 0.0093",
    )

    mo.vstack(
        [
            planet_atm_pressure,
            planet_atm_o2,
            planet_atm_co2,
            planet_atm_ar,
        ]
    )

    return (
        planet_atm_pressure,
        planet_atm_o2,
        planet_atm_co2,
        planet_atm_ar,
    )


@app.cell
def _(
    planet_atm_pressure,
    planet_atm_o2,
    planet_atm_co2,
    planet_atm_ar,
    mo,
):
    # --- Unwrap .value from UI elements ---
    atm = planet_atm_pressure.value
    f_o2 = planet_atm_o2.value
    f_co2 = planet_atm_co2.value
    f_ar = planet_atm_ar.value

    # --- Derived values ---
    f_n2 = 1.0 - f_o2 - f_co2 - f_ar

    # Partial pressures
    pp_o2 = atm * f_o2
    pp_co2 = atm * f_co2
    pp_ar = atm * f_ar
    pp_n2 = atm * f_n2

    # --- Habitable pressure range for given O2% ---
    habitable_pressure_table = {
        10: (0.75, 3.40),
        20: (0.48, 2.72),
        30: (0.34, 1.84),
        40: (0.27, 1.36),
        50: (0.23, 1.09),
        60: (0.20, 0.88),
        70: (0.18, 0.75),
        80: (0.16, 0.68),
        90: (0.15, 0.65),
        100: (0.14, 0.61),
    }

    o2_pct = f_o2 * 100
    o2_keys = sorted(habitable_pressure_table.keys())
    o2_pct_clamped = max(o2_keys[0], min(o2_keys[-1], o2_pct))

    lower_key = max(k for k in o2_keys if k <= o2_pct_clamped)
    upper_key = min(k for k in o2_keys if k >= o2_pct_clamped)

    if lower_key == upper_key:
        p_min, p_max = habitable_pressure_table[lower_key]
    else:
        frac = (o2_pct_clamped - lower_key) / (upper_key - lower_key)
        lo = habitable_pressure_table[lower_key]
        hi = habitable_pressure_table[upper_key]
        p_min = lo[0] + frac * (hi[0] - lo[0])
        p_max = lo[1] + frac * (hi[1] - lo[1])

    # --- Validation checks ---
    checks = []

    # Gas fractions must sum to ≤ 1
    if f_n2 < 0:
        checks.append(
            ("❌", "Gas fractions sum to more than 1.0 — no room for Nitrogen.")
        )
    else:
        checks.append(("✅", f"N₂ fraction: {f_n2:.4f} ({f_n2*100:.1f}%)"))

    # O₂ partial pressure: 0.16 – 0.5 atm
    if pp_o2 < 0.16:
        checks.append(
            ("❌", f"pO₂ = {pp_o2:.3f} atm — too low (min 0.16 atm, hypoxia risk)")
        )
    elif pp_o2 > 0.5:
        checks.append(
            ("❌", f"pO₂ = {pp_o2:.3f} atm — too high (max 0.5 atm, oxygen toxicity)")
        )
    else:
        checks.append(
            ("✅", f"pO₂ = {pp_o2:.3f} atm — within habitable range [0.16, 0.50]")
        )

    # CO₂ partial pressure: < 0.02 atm, optimal < 0.005 atm
    if pp_co2 > 0.02:
        checks.append(
            ("❌", f"pCO₂ = {pp_co2:.4f} atm — too high (max 0.02 atm, toxicity)")
        )
    elif pp_co2 > 0.005:
        checks.append(
            (
                "⚠️",
                f"pCO₂ = {pp_co2:.4f} atm — tolerable but suboptimal (optimal < 0.005 atm)",
            )
        )
    else:
        checks.append(("✅", f"pCO₂ = {pp_co2:.4f} atm — optimal (< 0.005 atm)"))

    # Ar partial pressure: < 1.6 atm
    if pp_ar > 1.6:
        checks.append(
            ("❌", f"pAr = {pp_ar:.3f} atm — too high (max 1.6 atm, narcosis risk)")
        )
    else:
        checks.append(("✅", f"pAr = {pp_ar:.3f} atm — within safe limit (< 1.6 atm)"))

    # N₂ partial pressure: < 3 atm
    if pp_n2 > 3.0:
        checks.append(
            ("❌", f"pN₂ = {pp_n2:.3f} atm — too high (max 3 atm, nitrogen narcosis)")
        )
    else:
        checks.append(("✅", f"pN₂ = {pp_n2:.3f} atm — within safe limit (< 3 atm)"))

    # Overall atmospheric pressure vs habitable range for this O₂%
    if atm < p_min:
        checks.append(
            (
                "❌",
                f"Atm pressure {atm:.2f} atm below habitable min {p_min:.2f} atm for {o2_pct:.0f}% O₂",
            )
        )
    elif atm > p_max:
        checks.append(
            (
                "❌",
                f"Atm pressure {atm:.2f} atm above habitable max {p_max:.2f} atm for {o2_pct:.0f}% O₂",
            )
        )
    else:
        checks.append(
            (
                "✅",
                f"Atm pressure {atm:.2f} atm within habitable range [{p_min:.2f}, {p_max:.2f}] for {o2_pct:.0f}% O₂",
            )
        )

    # --- Build output ---
    all_pass = all(c[0] == "✅" for c in checks)

    lines = [
        "### Partial Pressures",
        "| Gas | Fraction | Partial Pressure |",
        "|-----|----------|-----------------|",
        f"| O₂  | {f_o2:.4f} ({f_o2*100:.1f}%) | {pp_o2:.4f} atm |",
        f"| CO₂ | {f_co2:.4f} ({f_co2*100:.2f}%) | {pp_co2:.4f} atm |",
        f"| Ar  | {f_ar:.4f} ({f_ar*100:.2f}%) | {pp_ar:.4f} atm |",
        f"| N₂  | {f_n2:.4f} ({f_n2*100:.1f}%) | {pp_n2:.4f} atm |",
        "",
        f"### Habitable Pressure Range for {o2_pct:.0f}% O₂",
        f"**{p_min:.2f} – {p_max:.2f} atm** (your planet: {atm:.2f} atm)",
        "",
        "### Validation",
    ]
    for icon, msg in checks:
        lines.append(f"{icon} {msg}")

    lines.append("")
    if all_pass:
        lines.append("**🟢 Planet atmosphere is HABITABLE for humans.**")
    else:
        n_fail = sum(1 for c in checks if c[0] == "❌")
        n_warn = sum(1 for c in checks if c[0] == "⚠️")
        lines.append(
            f"**🔴 Planet atmosphere is NOT habitable** — {n_fail} failure(s), {n_warn} warning(s)."
        )

    mo.md("\n".join(lines))
