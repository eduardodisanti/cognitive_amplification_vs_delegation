#!/usr/bin/env python3
"""
Versión ABS estocástica completa (evento a evento) del modelo corregido para
"Cognitive Amplification vs Cognitive Delegation in Human-AI Systems"
(arXiv:2603.18677v4).

Diferencia con simulacion_corregida.py (prototipo en valores esperados):
  - Cada agente, cada tick, recibe una tarea con dificultad propia.
  - El modo (autónomo/asistido) se sortea individualmente con p_use.
  - En tarea asistida: la IA acierta/falla (Bernoulli), el humano genera una
    solución latente (Bernoulli) con correlación rho entre aciertos humano e
    IA, verifica con probabilidad v, corrige errores si su latente es correcta
    y estropea aciertos con propensión phi si no lo es. Resultado final binario.
  - La habilidad se actualiza según el modo efectivamente realizado en esa
    tarea (autónoma / asistida verificando / asistida sin verificar), no en
    esperanza sobre p_use y v.
  - Q_H y Q_A de evaluación son contrafactuales emparejados sobre las mismas
    tareas de la ventana final: solución latente humana e IA latente se sortean
    en todas las tareas, también en las autónomas.

Correlación rho: se implementa con la distribución conjunta exacta de dos
Bernoulli con marginales q_h, q_a y correlación de Pearson rho entre los
indicadores de acierto:
    P(H=1,A=1) = q_h*q_a + rho*sqrt(q_h(1-q_h) q_a(1-q_a))
recortada a las cotas de Fréchet cuando rho no es alcanzable con esas
marginales. Es exactamente la misma estructura probabilística que usa el
prototipo en sus probabilidades condicionales P(H=1|A=0), P(H=0|A=1), así que
la comparación prototipo vs ABS aísla el efecto de la estocasticidad evento a
evento, no un cambio de modelo.

Vectorización: matrices (semillas x agentes) con numpy; el bucle es sobre
ticks (460), no sobre agentes. Semillas fijas y números aleatorios comunes
entre configuraciones (misma semilla inicial => misma población inicial).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

# Parámetros idénticos al prototipo en valores esperados
@dataclass
class Params:
    n_agents: int = 300
    n_seeds: int = 12
    t_phase1: int = 60
    t_phase2: int = 400
    eval_window: int = 100
    s0_mean: float = 0.60
    s0_sd: float = 0.10
    ceiling_mean: float = 0.85
    ceiling_sd: float = 0.06
    floor: float = 0.25
    q_a: float = 0.8
    v: float = 0.0
    phi: float = 0.3
    rho: float = 0.0
    kappa: float = 0.02
    p_use: float = 0.0
    a_self: float = 0.01
    eta: float = 0.5
    delta: float = 0.004
    beta_h: float = 0.4
    beta_a: float = 0.3
    seed0: int = 20261227


REGIMES = {
    "delegacion_total": (1.0, 0.0),
    "mixto":            (0.5, 0.4),
    "verificacion":     (0.8, 0.85),
    "minimal_ai":       (0.0, 0.0),
}


@dataclass
class Result:
    regime: str
    q_a_nominal: float
    q_h: float; q_h_sd: float
    q_a: float
    q_ha: float; q_ha_sd: float
    cai: float; cai_sd: float; cai_ci95: float
    cai_net: float
    q_assist: float
    delta_h: float
    use_rate: float
    verify_rate: float          # fracción de todas las tareas con verificación
    acceptance_rate: float
    error_acceptance: float
    hcdr_slope: float; hcdr_sd: float
    delta_qh: float
    retained: float; retained_sd: float
    traj_qh: list = field(default_factory=list)


def simulate(par: Params, regime: str) -> Result:
    p_use, v = REGIMES[regime]
    rng = np.random.default_rng(par.seed0)
    S, N = par.n_seeds, par.n_agents

    # Misma población inicial que el prototipo (mismos sorteos iniciales)
    s = np.clip(rng.normal(par.s0_mean, par.s0_sd, (S, N)), 0.30, 0.85)
    ceiling = np.clip(rng.normal(par.ceiling_mean, par.ceiling_sd, (S, N)), 0.70, 0.97)

    def q_h_of(skill, d):
        return np.clip(skill - par.beta_h * (d - 0.5), 0.02, 0.98)

    # --- Fase 1: 60 tareas autónomas por agente ------------------------------
    # Resultado binario realizado (no alimenta la habilidad: el aprendizaje es
    # por modo realizado, no por acierto/fallo, igual que en el diseño).
    for _ in range(par.t_phase1):
        d = rng.beta(2.0, 2.0, (S, N))
        _outcome = rng.random((S, N)) < q_h_of(s, d)
        s = s + par.a_self * (ceiling - s)
    q_h_phase1_end = np.clip(s, 0.02, 0.98).mean(axis=1)   # por semilla, d neutra

    # --- Fase 2: régimen, evento a evento ------------------------------------
    traj_ticks = [0, 50, 100, 200, 300, par.t_phase2]
    traj = []
    qh_series = []          # Q_H neutro medio por tick (todas las semillas)
    qh_series_seed = []     # por semilla, para pendiente HCDR con dispersión

    # Acumuladores de la ventana de evaluación, por semilla
    acc = {k: np.zeros(S) for k in
           ("final", "latent_h", "latent_a", "assist_final", "assist_n",
            "accept", "ai_err", "ai_err_survive", "use_n", "verify_n", "n")}

    for t in range(par.t_phase2 + 1):
        qh_neutral_seed = np.clip(s, 0.02, 0.98).mean(axis=1)
        qh_series.append(float(qh_neutral_seed.mean()))
        qh_series_seed.append(qh_neutral_seed)
        if t in traj_ticks:
            traj.append(round(float(qh_neutral_seed.mean()), 4))
        if t == par.t_phase2:
            break

        d = rng.beta(2.0, 2.0, (S, N))                       # dificultad propia
        q_h = q_h_of(s, d)
        q_a = np.clip(par.q_a - par.beta_a * (d - 0.5), 0.02, 0.98)

        # Conjunta exacta (H, A) con correlación rho entre aciertos
        cov = par.rho * np.sqrt(q_h * (1 - q_h) * q_a * (1 - q_a))
        p11 = np.clip(q_h * q_a + cov,
                      np.maximum(0.0, q_h + q_a - 1.0), np.minimum(q_h, q_a))
        p10 = q_h - p11        # humano acierta, IA falla
        p01 = q_a - p11        # humano falla, IA acierta
        u = rng.random((S, N))
        latent_h = u < (p11 + p10)
        latent_a = (u < p11) | ((u >= p11 + p10) & (u < p11 + p10 + p01))

        assisted = rng.random((S, N)) < p_use                # modo realizado
        verifies = assisted & (rng.random((S, N)) < v)       # verificación realizada
        spoils = verifies & latent_a & ~latent_h & (rng.random((S, N)) < par.phi)
        corrects = verifies & ~latent_a & latent_h

        final = np.where(assisted, latent_a, latent_h)
        final = np.where(corrects, True, final)
        final = np.where(spoils, False, final)

        if t >= par.t_phase2 - par.eval_window:
            acc["final"] += final.sum(axis=1)
            acc["latent_h"] += latent_h.sum(axis=1)
            acc["latent_a"] += latent_a.sum(axis=1)
            acc["assist_final"] += (final & assisted).sum(axis=1)
            acc["assist_n"] += assisted.sum(axis=1)
            acc["accept"] += (assisted & (final == latent_a)).sum(axis=1)
            ai_err = assisted & ~latent_a
            acc["ai_err"] += ai_err.sum(axis=1)
            acc["ai_err_survive"] += (ai_err & ~final).sum(axis=1)
            acc["use_n"] += assisted.sum(axis=1)
            acc["verify_n"] += verifies.sum(axis=1)
            acc["n"] += N

        # Habilidad según modo efectivamente realizado en esta tarea
        autonomous = ~assisted
        blind = assisted & ~verifies
        s = np.where(autonomous, s + par.a_self * (ceiling - s), s)
        s = np.where(verifies, s + par.eta * par.a_self * (ceiling - s), s)
        s = np.where(blind, s - par.delta * (s - par.floor), s)
        s = np.clip(s, 0.05, 0.98)

    n = acc["n"]
    q_ha_s = acc["final"] / n
    q_h_s = acc["latent_h"] / n
    q_a_s = acc["latent_a"] / n
    best_s = np.maximum(q_h_s, q_a_s)
    cai_s = (q_ha_s - best_s) / best_s
    verify_rate_s = acc["verify_n"] / n
    cai_net_s = (q_ha_s - par.kappa * verify_rate_s - best_s) / best_s

    with np.errstate(invalid="ignore", divide="ignore"):
        q_assist_s = np.where(acc["assist_n"] > 0, acc["assist_final"] / acc["assist_n"], np.nan)
        accept_s = np.where(acc["assist_n"] > 0, acc["accept"] / acc["assist_n"], np.nan)
        err_acc_s = np.where(acc["ai_err"] > 0, acc["ai_err_survive"] / acc["ai_err"], np.nan)

    x = np.arange(len(qh_series), dtype=float)
    slopes = np.array([np.polyfit(x, np.array(qh_series_seed)[:, i], 1)[0] * 100
                       for i in range(S)])
    q_h_end_s = np.array(qh_series_seed)[-1]
    delta_qh_s = q_h_end_s - q_h_phase1_end
    retained_s = q_h_end_s / q_h_phase1_end

    def m(a):
        return round(float(np.nanmean(a)), 4) if np.isfinite(a).any() else float("nan")
    def sd(a):
        return round(float(np.nanstd(a)), 4) if np.isfinite(a).any() else float("nan")

    return Result(
        regime=regime, q_a_nominal=par.q_a,
        q_h=m(q_h_s), q_h_sd=sd(q_h_s), q_a=m(q_a_s),
        q_ha=m(q_ha_s), q_ha_sd=sd(q_ha_s),
        cai=m(cai_s), cai_sd=sd(cai_s),
        cai_ci95=round(float(1.96 * np.std(cai_s) / np.sqrt(S)), 4),
        cai_net=m(cai_net_s), q_assist=m(q_assist_s),
        delta_h=round(float(q_ha_s.mean() - q_a_s.mean()), 4),
        use_rate=m(acc["use_n"] / n), verify_rate=m(verify_rate_s),
        acceptance_rate=m(accept_s), error_acceptance=m(err_acc_s),
        hcdr_slope=m(slopes), hcdr_sd=sd(slopes),
        delta_qh=m(delta_qh_s), retained=m(retained_s), retained_sd=sd(retained_s),
        traj_qh=traj,
    )


HEADER = ("| régimen | Q_A nom. | Q_H | Q_A | Q_HA | Q_asist | CAI* | ±IC95 | CAI* neto | Δ_H | "
          "uso ef. | aceptación | acept. errores | HCDR pend./100 | ΔQ_H | retenido |\n"
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")


def fmt_row(r: Result) -> str:
    return (f"| {r.regime} | {r.q_a_nominal:.1f} | {r.q_h:.3f} | {r.q_a:.3f} | "
            f"{r.q_ha:.3f} | {r.q_assist:.3f} | {r.cai:+.3f} | {r.cai_ci95:.3f} | "
            f"{r.cai_net:+.3f} | {r.delta_h:+.3f} | {r.use_rate:.3f} | "
            f"{r.acceptance_rate:.3f} | {r.error_acceptance:.3f} | "
            f"{r.hcdr_slope:+.4f} | {r.delta_qh:+.3f} | {r.retained:.3f} |")


def main() -> None:
    t0 = time.perf_counter()
    base = Params()
    out: dict = {}

    print("## Tabla 1 ABS. Regímenes x Q_A (phi=0.3, rho=0, delta=0.004, eta=0.5, kappa=0.02)")
    print(HEADER)
    rows = []
    for q_a in (0.7, 0.8, 0.9):
        for regime in REGIMES:
            r = simulate(replace(base, q_a=q_a), regime)
            rows.append(r)
            print(fmt_row(r))
    out["tabla1"] = [r.__dict__ for r in rows]
    t_tabla1 = time.perf_counter() - t0
    print(f"\n[Tiempo Tabla 1: {t_tabla1:.2f} s]")

    print("\nTrayectorias Q_H neutro (ticks 0/50/100/200/300/400), Q_A=0.8:")
    for r in rows:
        if r.q_a_nominal == 0.8:
            print(f"  {r.regime}: {r.traj_qh}")

    print("\n## Tabla 2 ABS. Esfuerzo de verificación v (uso p=0.8, Q_A=0.8)")
    print("| v | Q_H | Q_HA | CAI* | ±IC95 | CAI* neto | ΔQ_H | retenido |")
    print("|---|---|---|---|---|---|---|---|")
    rows2 = []
    for v in (0.0, 0.2, 0.4, 0.6, 0.85, 1.0):
        REGIMES["_tmp"] = (0.8, v)
        r = simulate(base, "_tmp")
        rows2.append({"v": v, **r.__dict__})
        print(f"| {v:.2f} | {r.q_h:.3f} | {r.q_ha:.3f} | {r.cai:+.3f} | {r.cai_ci95:.3f} | "
              f"{r.cai_net:+.3f} | {r.delta_qh:+.3f} | {r.retained:.3f} |")
    del REGIMES["_tmp"]
    out["tabla2_v"] = rows2

    print("\n## Tabla 3 ABS. phi x rho (verificación, Q_A=0.8): CAI*")
    print("| phi | rho=0 | rho=0.3 | rho=0.6 |")
    print("|---|---|---|---|")
    rows3 = []
    for phi in (0.0, 0.3, 0.6, 1.0):
        cells = []
        for rho in (0.0, 0.3, 0.6):
            r = simulate(replace(base, phi=phi, rho=rho), "verificacion")
            rows3.append({"phi": phi, "rho": rho, **r.__dict__})
            cells.append(f"{r.cai:+.3f}±{r.cai_ci95:.3f}")
        print(f"| {phi:.1f} | {' | '.join(cells)} |")
    out["tabla3_phi_rho"] = rows3

    print("\n## Tabla 4 ABS. Ratio atrofia/aprendizaje (Q_A=0.8)")
    print("| delta | ratio | régimen | Q_H | Q_HA | CAI* | ΔQ_H | retenido |")
    print("|---|---|---|---|---|---|---|---|")
    rows4 = []
    for delta in (0.0, 0.001, 0.004, 0.01, 0.02):
        for regime in ("delegacion_total", "mixto"):
            r = simulate(replace(base, delta=delta), regime)
            rows4.append({"delta": delta, **r.__dict__})
            print(f"| {delta:.3f} | {delta/base.a_self:.2f} | {regime} | {r.q_h:.3f} | "
                  f"{r.q_ha:.3f} | {r.cai:+.3f} | {r.delta_qh:+.3f} | {r.retained:.3f} |")
    out["tabla4_delta"] = rows4

    print("\n## Tabla 5 ABS. eta x kappa (verificación, Q_A=0.8)")
    print("| eta | Q_H | CAI* | CAI* neto (k=0.02) | CAI* neto (k=0.05) | ΔQ_H |")
    print("|---|---|---|---|---|---|")
    rows5 = []
    for eta in (0.0, 0.25, 0.5, 1.0):
        r = simulate(replace(base, eta=eta), "verificacion")
        # neto con otro kappa: coste realizado = kappa * verify_rate
        best = max(r.q_h, r.q_a)
        net05 = (r.q_ha - 0.05 * r.verify_rate - best) / best
        rows5.append({"eta": eta, "cai_net_k005": round(net05, 4), **r.__dict__})
        print(f"| {eta:.2f} | {r.q_h:.3f} | {r.cai:+.3f} | {r.cai_net:+.3f} | "
              f"{net05:+.3f} | {r.delta_qh:+.3f} |")
    out["tabla5_eta_kappa"] = rows5

    total = time.perf_counter() - t0
    out["timing_s"] = {"tabla1": round(t_tabla1, 2), "total": round(total, 2)}
    path = Path(__file__).with_name("resultados_simulacion_abs.json")
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[Tiempo total: {total:.2f} s] Resultados en {path}")

    # --- Comparación con el prototipo en valores esperados -------------------
    proto_path = Path(__file__).with_name("resultados_simulacion_corregida.json")
    if proto_path.exists():
        proto = json.loads(proto_path.read_text(encoding="utf-8"))
        print("\n## Diferencias ABS - prototipo (Tabla 1)")
        print("| régimen | Q_A nom. | ΔCAI* | ΔQ_HA | ΔQ_H | ΔHCDR | Δretenido | Δacept. errores |")
        print("|---|---|---|---|---|---|---|---|")
        pmap = {(r["regime"], r["q_a_nominal"]): r for r in proto["tabla1"]}
        for r in rows:
            p = pmap[(r.regime, r.q_a_nominal)]
            d_err = (r.error_acceptance - p["error_acceptance"]
                     if r.error_acceptance == r.error_acceptance else float("nan"))
            print(f"| {r.regime} | {r.q_a_nominal:.1f} | {r.cai - p['cai']:+.3f} | "
                  f"{r.q_ha - p['q_ha']:+.3f} | {r.q_h - p['q_h']:+.3f} | "
                  f"{r.hcdr_slope - p['hcdr_slope']:+.4f} | {r.retained - p['retained']:+.3f} | "
                  f"{d_err:+.3f} |")


if __name__ == "__main__":
    main()
