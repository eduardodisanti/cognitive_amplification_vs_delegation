#!/usr/bin/env python3
"""
Prototipo de simulación corregida para
"Cognitive Amplification vs Cognitive Delegation in Human-AI Systems"
(arXiv:2603.18677v4).

Corrección central frente al baseline de la v4:
  - La IA es falible: Q_A < 1 (se barre 0.7 / 0.8 / 0.9).
  - En una tarea asistida el humano puede DETECTAR Y CORREGIR errores de la IA
    con probabilidad creciente en su habilidad retenida y en el esfuerzo de
    verificación v, y también puede ESTROPEAR aciertos de la IA
    (sobre-intervención, propensión phi).
  - No hay término de sinergia libre: la salida híbrida emerge de ese proceso
    de combinación con errores y está acotada en [0, 1] por construcción.
  - CAI* > 0 es posible pero no garantizado: depende de Q_A, de la habilidad
    retenida, de v, de phi y de la correlación de errores humano-IA (rho).
  - La habilidad evoluciona según el modo de uso: práctica autónoma aprende,
    delegación ciega atrofia, verificación aprende parcialmente y atrofia menos.
  - Coste de verificación: se reporta CAI* bruto y neto de coste kappa*v*p_use.

Métricas reparadas:
  - CAI* se conserva.
  - D y HRI (redundantes: HRI = 1-D, CAI* = 1/D - 1 cuando Q_A es el máximo)
    se sustituyen por medidas con contenido independiente: tasa de uso U,
    tasa de aceptación de la salida de la IA, tasa de aceptación de errores
    de la IA, y contribuciones marginales Delta_H = Q_HA - Q_A y
    Delta_A = Q_HA - Q_H.
  - HCDR se mide como pendiente OLS de Q_H(t) sobre TODA la Fase 2
    (por 100 tareas), acompañada del cambio de nivel Delta_QH y de la
    trayectoria, en vez de pendiente en ventana final tras saturación.

Implementación: valores esperados por tarea (probabilidades), con variación
entre semillas en habilidades iniciales, techos de habilidad y secuencia de
dificultad. Semillas fijas: reproducible.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

# ----------------------------------------------------------------------------
# Parámetros
# ----------------------------------------------------------------------------

@dataclass
class Params:
    # población y horizonte
    n_agents: int = 300
    n_seeds: int = 12
    t_phase1: int = 60        # baseline autónomo (sin IA)
    t_phase2: int = 400       # interacción según régimen
    eval_window: int = 100    # ventana final de evaluación de Q_HA, Q_H, Q_A

    # habilidad inicial y límites
    s0_mean: float = 0.60
    s0_sd: float = 0.10
    ceiling_mean: float = 0.85
    ceiling_sd: float = 0.06
    floor: float = 0.25       # suelo de atrofia

    # IA
    q_a: float = 0.8          # precisión nominal de la IA (< 1)

    # mecanismo de combinación con errores
    v: float = 0.0            # esfuerzo de verificación en [0, 1]
    phi: float = 0.3          # propensión a sobre-intervenir (estropear aciertos)
    rho: float = 0.0          # correlación de errores humano-IA en [0, 1)
    kappa: float = 0.02       # coste de verificación (unidades de calidad)

    # régimen
    p_use: float = 0.0        # fracción de tareas asistidas

    # dinámica de habilidad
    a_self: float = 0.01      # aprendizaje por práctica autónoma
    eta: float = 0.5          # eficiencia de aprendizaje verificando (rel. a autónomo)
    delta: float = 0.004      # atrofia por delegación ciega

    # dificultad de tarea
    beta_h: float = 0.4       # sensibilidad humana a la dificultad
    beta_a: float = 0.3       # sensibilidad de la IA a la dificultad

    seed0: int = 20261227


REGIMES = {
    # nombre: (p_use, v)  -- comparables a la v4 + régimen de verificación
    "delegacion_total": (1.0, 0.0),   # p_AI=1, sin verificación (ciega)
    "mixto":            (0.5, 0.4),   # p_AI=0.5, verificación parcial
    "verificacion":     (0.8, 0.85),  # uso alto con verificación fuerte
    "minimal_ai":       (0.0, 0.0),   # p_AI=0
}


# ----------------------------------------------------------------------------
# Mecanismo de combinación con errores
# ----------------------------------------------------------------------------

def conditional_probs(q_h, q_a, rho):
    """P(H=1|A=0) y P(H=0|A=1) con correlación rho entre aciertos.

    Con rho=0 son q_h y 1-q_h (independencia). rho>0 = errores compartidos:
    cuando la IA falla, el humano tiende a fallar también (menos corrección
    posible), y cuando la IA acierta el humano también (menos sobre-intervención).
    """
    cov = rho * np.sqrt(np.maximum(q_h * (1 - q_h) * q_a * (1 - q_a), 0.0))
    p_h1_given_a0 = np.clip(q_h - cov / np.maximum(1 - q_a, 1e-9), 0.0, 1.0)
    p_h0_given_a1 = np.clip((1 - q_h) - cov / np.maximum(q_a, 1e-9), 0.0, 1.0)
    return p_h1_given_a0, p_h0_given_a1


def assisted_quality(q_h, q_a, v, phi, rho):
    """Calidad esperada de una tarea asistida. Acotada en [0,1], sin sinergia libre.

    Q_assist = Q_A * (1 - v*phi*P(H=0|A=1))      # aciertos no estropeados
             + (1-Q_A) * v * P(H=1|A=0)          # errores detectados y corregidos

    Ganancia sobre la IA sola: v*[(1-Q_A)*P(H=1|A=0) - Q_A*phi*P(H=0|A=1)],
    positiva solo si la corrección supera a la sobre-intervención.
    """
    p_fix, p_spoil_base = conditional_probs(q_h, q_a, rho)
    return q_a * (1 - v * phi * p_spoil_base) + (1 - q_a) * v * p_fix


# ----------------------------------------------------------------------------
# Simulación
# ----------------------------------------------------------------------------

@dataclass
class Result:
    regime: str
    q_a_nominal: float
    q_h: float
    q_a: float
    q_ha: float
    q_ha_net: float
    cai: float
    cai_net: float
    q_assist: float         # calidad en tareas asistidas (descomposición mezcla)
    delta_h: float          # contribución marginal humana: Q_HA - Q_A
    delta_a: float          # contribución marginal de la IA: Q_HA - Q_H
    use_rate: float
    acceptance_rate: float  # fracción de tareas asistidas con salida final = salida IA
    error_acceptance: float # fracción de errores de la IA que pasan a la salida final
    hcdr_slope: float       # pendiente OLS de Q_H en Fase 2, por 100 tareas
    delta_qh: float         # cambio de nivel Q_H: fin Fase 1 -> fin Fase 2
    retained: float         # Q_H final / Q_H fin Fase 1
    traj_qh: list = field(default_factory=list)  # Q_H medio en ticks clave
    cai_sd: float = 0.0     # dispersión entre semillas


def simulate(par: Params, regime: str) -> Result:
    p_use, v = REGIMES[regime]
    rng = np.random.default_rng(par.seed0)
    S, N = par.n_seeds, par.n_agents

    s = np.clip(rng.normal(par.s0_mean, par.s0_sd, (S, N)), 0.30, 0.85)
    ceiling = np.clip(rng.normal(par.ceiling_mean, par.ceiling_sd, (S, N)), 0.70, 0.97)

    def q_h_of(skill, d):
        return np.clip(skill - par.beta_h * (d - 0.5), 0.02, 0.98)

    # --- Fase 1: práctica autónoma -------------------------------------------
    for _ in range(par.t_phase1):
        s = s + par.a_self * (ceiling - s)
    q_h_phase1_end = float(q_h_of(s, 0.5).mean())

    # --- Fase 2: régimen ------------------------------------------------------
    # actualización esperada de habilidad por tarea:
    #   autónoma:      +a_self*(ceiling - s)
    #   asistida:      +v*eta*a_self*(ceiling - s) - (1-v)*delta*(s - floor)
    learn = (1 - p_use) * par.a_self + p_use * v * par.eta * par.a_self
    atrophy = p_use * (1 - v) * par.delta

    traj_ticks = [0, 50, 100, 200, 300, par.t_phase2]
    traj = []
    qh_series = []           # Q_H medio por tick (para pendiente HCDR)
    eval_qha, eval_qh, eval_qa, eval_qassist = [], [], [], []
    eval_accept, eval_err_accept = [], []
    cai_per_seed_accum = None

    for t in range(par.t_phase2 + 1):
        d = rng.beta(2.0, 2.0, (S, 1))                      # dificultad del tick
        q_h = q_h_of(s, d)
        q_a = np.clip(par.q_a - par.beta_a * (d - 0.5), 0.02, 0.98)
        q_assist = assisted_quality(q_h, q_a, v, par.phi, par.rho)
        q_ha = (1 - p_use) * q_h + p_use * q_assist

        # Q_H con dificultad neutra (d=0.5): trayectoria y pendiente sin ruido de tick
        qh_neutral = float(q_h_of(s, 0.5).mean())
        qh_series.append(qh_neutral)
        if t in traj_ticks:
            traj.append(round(qh_neutral, 4))

        if t >= par.t_phase2 - par.eval_window:
            eval_qha.append(q_ha.mean(axis=1))
            eval_qh.append(q_h.mean(axis=1))
            eval_qa.append(np.broadcast_to(q_a, (S, N)).mean(axis=1))
            eval_qassist.append(q_assist.mean(axis=1))
            if p_use > 0:
                p_fix, p_spoil_base = conditional_probs(q_h, q_a, par.rho)
                # salida final = salida IA si no hay corrección ni sobre-intervención
                accept = q_a * (1 - v * par.phi * p_spoil_base) + (1 - q_a) * (1 - v * p_fix)
                eval_accept.append(accept.mean())
                # error de la IA que sobrevive a la verificación
                eval_err_accept.append(float((1 - v * p_fix).mean()))

        if t < par.t_phase2:
            s = s + learn * (ceiling - s) - atrophy * (s - par.floor)
            s = np.clip(s, 0.05, 0.98)

    q_ha_s = np.mean(eval_qha, axis=0)   # por semilla
    q_h_s = np.mean(eval_qh, axis=0)
    q_a_s = np.mean(eval_qa, axis=0)
    best_s = np.maximum(q_h_s, q_a_s)
    cai_s = (q_ha_s - best_s) / best_s

    q_ha, q_h, q_a = float(q_ha_s.mean()), float(q_h_s.mean()), float(q_a_s.mean())
    cost = par.kappa * v * p_use
    q_ha_net = q_ha - cost
    best = max(q_h, q_a)

    # HCDR reparado: pendiente OLS de Q_H sobre toda la Fase 2 (por 100 tareas)
    x = np.arange(len(qh_series), dtype=float)
    slope = float(np.polyfit(x, np.array(qh_series), 1)[0] * 100)
    q_h_end = qh_series[-1]

    return Result(
        regime=regime,
        q_a_nominal=par.q_a,
        q_h=round(q_h, 4),
        q_a=round(q_a, 4),
        q_ha=round(q_ha, 4),
        q_ha_net=round(q_ha_net, 4),
        cai=round(float(cai_s.mean()), 4),
        cai_net=round((q_ha_net - best) / best, 4),
        q_assist=round(float(np.mean(eval_qassist)), 4),
        delta_h=round(q_ha - q_a, 4),
        delta_a=round(q_ha - q_h, 4),
        use_rate=p_use,
        acceptance_rate=round(float(np.mean(eval_accept)), 4) if eval_accept else float("nan"),
        error_acceptance=round(float(np.mean(eval_err_accept)), 4) if eval_err_accept else float("nan"),
        hcdr_slope=round(slope, 4),
        delta_qh=round(q_h_end - q_h_phase1_end, 4),
        retained=round(q_h_end / q_h_phase1_end, 4),
        traj_qh=traj,
        cai_sd=round(float(cai_s.std()), 4),
    )


# ----------------------------------------------------------------------------
# Experimentos
# ----------------------------------------------------------------------------

def fmt_row(r: Result) -> str:
    return (f"| {r.regime} | {r.q_a_nominal:.1f} | {r.q_h:.3f} | {r.q_a:.3f} | "
            f"{r.q_ha:.3f} | {r.q_assist:.3f} | {r.cai:+.3f} | {r.cai_net:+.3f} | {r.delta_h:+.3f} | "
            f"{r.acceptance_rate:.3f} | {r.error_acceptance:.3f} | "
            f"{r.hcdr_slope:+.4f} | {r.delta_qh:+.3f} | {r.retained:.3f} |")


HEADER = ("| régimen | Q_A nom. | Q_H | Q_A | Q_HA | Q_asist | CAI* | CAI* neto | Δ_H | "
          "aceptación | acept. errores | HCDR pend./100 | ΔQ_H | retenido |\n"
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")


def main() -> None:
    base = Params()
    out: dict = {}

    print("## Tabla 1. Regímenes x Q_A (phi=0.3, rho=0, delta=0.004, eta=0.5, kappa=0.02)")
    print(HEADER)
    rows = []
    for q_a in (0.7, 0.8, 0.9):
        for regime in REGIMES:
            r = simulate(replace(base, q_a=q_a), regime)
            rows.append(r)
            print(fmt_row(r))
    out["tabla1"] = [r.__dict__ for r in rows]

    print("\nTrayectorias Q_H (ticks 0/50/100/200/300/400 de Fase 2), Q_A=0.8:")
    for r in rows:
        if r.q_a_nominal == 0.8:
            print(f"  {r.regime}: {r.traj_qh}")

    print("\n## Tabla 2. Sensibilidad al esfuerzo de verificación v (uso p=0.8, Q_A=0.8)")
    print("| v | Q_H | Q_HA | CAI* | CAI* neto | ΔQ_H | retenido |")
    print("|---|---|---|---|---|---|---|")
    rows2 = []
    for v in (0.0, 0.2, 0.4, 0.6, 0.85, 1.0):
        REGIMES["_tmp"] = (0.8, v)
        r = simulate(base, "_tmp")
        rows2.append({"v": v, **r.__dict__})
        print(f"| {v:.2f} | {r.q_h:.3f} | {r.q_ha:.3f} | {r.cai:+.3f} | "
              f"{r.cai_net:+.3f} | {r.delta_qh:+.3f} | {r.retained:.3f} |")
    del REGIMES["_tmp"]
    out["tabla2_v"] = rows2

    print("\n## Tabla 3. Sensibilidad a phi (sobre-intervención) y rho (errores compartidos)")
    print("Régimen verificación, Q_A=0.8")
    print("| phi | rho | Q_HA | CAI* |")
    print("|---|---|---|---|")
    rows3 = []
    for phi in (0.0, 0.3, 0.6, 1.0):
        for rho in (0.0, 0.3, 0.6):
            r = simulate(replace(base, phi=phi, rho=rho), "verificacion")
            rows3.append({"phi": phi, "rho": rho, **r.__dict__})
            print(f"| {phi:.1f} | {rho:.1f} | {r.q_ha:.3f} | {r.cai:+.3f} |")
    out["tabla3_phi_rho"] = rows3

    print("\n## Tabla 4. Sensibilidad al ratio atrofia/aprendizaje (delta/a_self)")
    print("a_self=0.01 fijo; regímenes delegación total y mixto, Q_A=0.8")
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

    print("\n## Tabla 5. Sensibilidad a eta (aprendizaje verificando) y kappa (coste)")
    print("Régimen verificación, Q_A=0.8")
    print("| eta | kappa | Q_H | CAI* | CAI* neto | ΔQ_H |")
    print("|---|---|---|---|---|---|")
    rows5 = []
    for eta in (0.0, 0.25, 0.5, 1.0):
        for kappa in (0.0, 0.02, 0.05):
            r = simulate(replace(base, eta=eta, kappa=kappa), "verificacion")
            rows5.append({"eta": eta, "kappa": kappa, **r.__dict__})
            print(f"| {eta:.2f} | {kappa:.2f} | {r.q_h:.3f} | {r.cai:+.3f} | "
                  f"{r.cai_net:+.3f} | {r.delta_qh:+.3f} |")
    out["tabla5_eta_kappa"] = rows5

    print("\n## Tabla 6. Umbral analítico de habilidad para ganancia asistida > 0")
    print("s* = Q_A*phi / ((1-Q_A) + Q_A*phi)  [independencia, rho=0, v>0]")
    print("| Q_A | phi=0.3 | phi=0.6 | phi=1.0 |")
    print("|---|---|---|---|")
    for q_a in (0.7, 0.8, 0.9):
        cells = [f"{q_a*phi/((1-q_a)+q_a*phi):.3f}" for phi in (0.3, 0.6, 1.0)]
        print(f"| {q_a:.1f} | {' | '.join(cells)} |")

    path = Path(__file__).with_name("resultados_simulacion_corregida.json")
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nResultados guardados en {path}")


if __name__ == "__main__":
    main()
