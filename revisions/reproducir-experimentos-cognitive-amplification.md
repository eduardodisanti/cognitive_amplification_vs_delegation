# Reproducir los experimentos — *Cognitive Amplification vs Cognitive Delegation*

**Paper:** Eduardo Di Santi y Carla Florida, *Cognitive Amplification vs Cognitive Delegation in Human-AI Systems: A Metric Framework*, arXiv:2603.18677v4 (10 de septiembre de 2026).
**Documento:** paquete de reproducibilidad autocontenido, 28 de diciembre de 2026. Método antes que números en cada sección. Todo el código necesario va embebido: simulación ABS en Python (§4), la misma ABS en NetLogo (§5) y los scripts de validación empírica (Apéndices A–C).

---

## 1. Resumen: qué se hizo, qué avala y qué no

SN Computer Science hizo **desk-reject** (evaluación editorial, sin peer review; manuscrito SNCS-D-26-03245) por tres motivos:

1. En la simulación baseline cada tarea la completa el oráculo IA o el humano solo, así que el rendimiento híbrido no puede superar al mejor de los dos y el hallazgo principal sigue de la construcción del modelo.
2. Las métricas (CAI*, D, HRI, HCDR) no están evaluadas con participantes ni datos reales; parámetros de dependencia/atrofia supuestos.
3. La afirmación de herramienta práctica de evaluación no está apoyada. Sugerencia editorial: validar en estudio de usuarios o en datasets existentes humano–IA.

Trabajo realizado en respuesta, todo con fuentes públicas y sin cuentas institucionales:

| Pieza | Qué es | Cierra |
|---|---|---|
| Análisis del artefacto (§2) | Demostración de la tautología de mezcla, redundancia D/HRI/CAI* y HCDR≈0 en la v4 | Diagnóstico del punto 1 |
| Modelo corregido + ABS (§3–§5) | Mecanismo de combinación con errores, IA falible, verificación/corrección/sobre-intervención; ABS estocástica evento a evento en Python y NetLogo | Punto 1 |
| ChatBench (§6) | CAI* y dependencia conductual en 643 participantes reales, dos modelos | Punto 2 (CAI*, dependencia) |
| Rani et al. (§7) | HCDR longitudinal antes/con/después de IA, un mes | Punto 2 (HCDR como constructo) |
| Reencuadre (§8) | Marco de evaluación con condiciones de validez explícitas; venue ACM Journal on Responsible Computing | Punto 3, rebajado con honestidad |

**Qué avalan los resultados:** la tesis central como fenómeno **condicional**. Con IA fuerte y acoplamiento pasivo no hay amplificación poblacional (ChatBench GPT-4o: CAI* = −0,104; ABS delegación: CAI* = 0 exacto con habilidad retenida 0,481). Con IA falible y verificación/intento humano previo sí la hay (ChatBench Llama-3.1-8B answer-first: +0,107; ABS verificación: +0,072 con $Q_A=0{,}7$, +0,083 con $Q_A=0{,}8$). La firma híbrido↑/autonomía↓ aparece en datos reales (Rani: +21,3 pp con IA, HCDR −2,79 pp/semana). Simulación corregida y datos apuntan en la misma dirección con el mismo patrón por fuerza del modelo.

**Qué no avalan:** el hallazgo original de la v4 (tautológico por construcción, §2); la afirmación de herramienta práctica sin condiciones (el signo de CAI* depende de cómo se elicita $Q_A$, §6.4); la causalidad de la deriva (Rani no tiene control sin IA, §7.3); D/HRI como evidencia independiente (son reescalados algebraicos, §2.2).

---

## 2. El artefacto original

### 2.1 Tautología de mezcla

**Proposición (techo del modelo nulo).** Si en cada tarea asistida la salida esperada es $Q^{assist} \le Q_A$ (en la v4, $Q^{assist}\approx Q_A$) y el rendimiento híbrido poblacional es una mezcla $Q_{HA} = (1-p)\,Q_H + p\,Q^{assist}$ con $p\in[0,1]$, entonces $Q_{HA} \le \max(Q_H, Q_A)$ y por tanto $CAI^* \le 0$ para cualesquiera parámetros de aprendizaje, atrofia o dependencia.

*Demostración.* $Q_{HA}$ es combinación convexa de dos cantidades $\le \max(Q_H,Q_A)$. Una combinación convexa no supera al mayor de sus términos. ∎

Corolarios: los 2.640 sweeps baseline de la v4 son verificación numérica de esta proposición, no evidencia sobre sistemas humano–IA. El parche $Q^{assist} = Q_A + \alpha Q_H Q_A$ invierte la tautología: garantiza $CAI^*>0$ por construcción para $\alpha$ bastante grande, sin acotar $Q_{HA}\le1$ (máximo reportado 0,504); el umbral $\alpha\gtrsim0{,}25$ es aritmética de la mezcla. Además, de la Tabla 5 de la v4 se infiere $Q_A\approx1{,}0$ en el baseline ($D\cdot Q_{HA}\approx1{,}000$ en todas las filas): oráculo perfecto, contra el que $CAI^*>0$ es imposible con $Q$ acotado. La pregunta científica no es si $CAI^*>0$ en un modelo sin mecanismo de combinación, sino **bajo qué condiciones emerge cuando el mecanismo existe**.

### 2.2 Redundancia de métricas y HCDR vacío

- $D = Q_A/Q_{HA}$, $HRI \equiv 1-D$ por definición, y cuando $Q_A$ es el máximo, $CAI^* = 1/D - 1$: tres métricas, un solo número. El régimen *minimal AI* ($p_{AI}=0$, nadie usa la IA) obtiene $D=1{,}48$, que según la Tabla 1 de la v4 significa «AI-dominated»: la métrica dice lo contrario de lo que ocurre. Y más dependencia *mejora* $D$/$CAI^*$.
- HCDR en la v4 vale $\approx0{,}0000$–$0{,}0001$ en todos los regímenes y $\delta$, con desviación $\approx0{,}0037$ (≈40× la media), mientras la habilidad retenida varía de 0,33 a 1,00: es pendiente en ventana final tras saturación/suelo. La restricción $HCDR\ge0$ de la optimización nunca muerde.

---

## 3. Modelo corregido: especificación completa

### 3.1 Mecanismo por tarea

La IA es falible y el humano actúa sobre su salida, no en paralelo a ella:

- IA acierta con probabilidad $Q_A<1$ nominal (se barre $Q_A\in\{0{,}7,\,0{,}8,\,0{,}9\}$), ajustada por dificultad: $Q_A^{ef} = \mathrm{clip}(Q_A - 0{,}3\,(d-0{,}5),\,0{,}02,\,0{,}98)$, con $d\sim\mathrm{Beta}(2,2)$ por agente y tarea.
- Humano con habilidad escalar $s_i$ y solución latente correcta con probabilidad $q_H = \mathrm{clip}(s_i - 0{,}4\,(d-0{,}5),\,0{,}02,\,0{,}98)$. Correlación de aciertos humano–IA $\rho$ vía conjunta exacta de dos Bernoulli: $P(H{=}1,A{=}1) = q_H Q_A^{ef} + \rho\sqrt{q_H(1-q_H)Q_A^{ef}(1-Q_A^{ef})}$, recortada a las cotas de Fréchet.
- Modo sorteado por agente/tarea: asistida con probabilidad $p_{use}$. En asistida, verificación sorteada con probabilidad $v$: si la IA falló y la latente humana es correcta, **corrige**; si la IA acertó y la latente es incorrecta, **estropea** el acierto con propensión $\phi$. Resultado final binario. Sin término de sinergia libre; salida acotada en $[0,1]$ por construcción.
- Coste de verificación $\kappa$: se reporta $CAI^*$ bruto y neto, $Q_{HA}^{neto} = Q_{HA} - \kappa\cdot(\text{tasa de verificación realizada})$.

Calidad esperada asistida y condición de amplificación:

$$Q^{assist} = Q_A\bigl(1 - v\phi\,P(H{=}0\mid A{=}1)\bigr) + (1-Q_A)\,v\,P(H{=}1\mid A{=}0)$$

$$\Delta^{assist} = v\Bigl[(1-Q_A)\,P(H{=}1\mid A{=}0) - Q_A\,\phi\,P(H{=}0\mid A{=}1)\Bigr] > 0 \iff q_H > s^* = \frac{Q_A\,\phi}{(1-Q_A) + Q_A\,\phi} \quad (\rho=0,\ v>0)$$

Con $\phi=0{,}3$: $s^*=0{,}41$ si $Q_A=0{,}7$; $0{,}55$ si $Q_A=0{,}8$; $0{,}73$ si $Q_A=0{,}9$. Cuanto mejor la IA, más habilidad humana hace falta para amplificarla. Casos límite: $v=0$ reproduce el modelo nulo ($Q^{assist}=Q_A$); $\phi=1, v=1$ hace la salida final igual a la latente humana (verificar sin criterio = trabajar solo pagando el coste).

### 3.2 Dinámica de habilidad (por modo efectivamente realizado)

| modo realizado | $\Delta s_i$ |
|---|---|
| práctica autónoma | $+\alpha_{self}\,(c_i - s_i)$ |
| asistida verificando | $+\eta\,\alpha_{self}\,(c_i - s_i)$ |
| asistida sin verificar (delegación ciega) | $-\delta\,(s_i - f)$ |

con recorte $s_i\in[0{,}05,\,0{,}98]$ tras cada tarea. El aprendizaje es por modo, no por acierto/fallo (decisión de diseño declarada).

### 3.3 Parámetros exactos, regímenes, fases, semillas

| parámetro | valor |
|---|---|
| agentes $N$ | 300 por semilla |
| semillas (Python) | 12, semilla base 20261227, números aleatorios comunes entre configuraciones |
| Fase 1 / Fase 2 / evaluación | 60 tareas autónomas / 400 en régimen / últimas 100 |
| habilidad inicial $s_0$ | $\mathcal N(0{,}60,\,0{,}10)$ recortada a $[0{,}30,\,0{,}85]$ |
| techo $c_i$ | $\mathcal N(0{,}85,\,0{,}06)$ recortado a $[0{,}70,\,0{,}97]$ |
| suelo $f$ | 0,25 |
| $\alpha_{self}$ / $\delta$ / $\eta$ | 0,01 / 0,004 (ratio 0,4) / 0,5 |
| $\phi$ / $\rho$ / $\kappa$ | 0,3 / 0 / 0,02 |
| dificultad | $d\sim\mathrm{Beta}(2,2)$ por agente/tarea; $\beta_H=0{,}4$, $\beta_A=0{,}3$ |

| régimen | $p_{use}$ | $v$ |
|---|---:|---:|
| delegación total | 1,0 | 0,0 |
| mixto | 0,5 | 0,4 |
| verificación | 0,8 | 0,85 |
| minimal AI | 0,0 | — |

Todos los parámetros son **supuestos declarados, no estimaciones**; las sensibilidades barren $v$, $\phi\times\rho$, ratio $\delta/\alpha_{self}\in[0,2]$, $\eta\times\kappa$ (Tablas 2–5 del código).

### 3.4 Métricas reparadas

- **CAI*** se conserva, siempre acompañado de $\Delta_H = Q_{HA}-Q_A$ y $\Delta_A = Q_{HA}-Q_H$ (CAI* puede «mejorar» porque el humano empeora hacia $Q_A$: patología del denominador $\max(Q_H,Q_A)$).
- **D y HRI se retiran** (reescalados). Sustitutos con contenido independiente: tasa de uso efectiva, tasa de aceptación (salida final = salida IA), **tasa de aceptación de errores** (fracción de errores de la IA que sobreviven, condicionada a que la IA falló).
- **HCDR reparado:** pendiente OLS de $Q_H$ neutro ($d=0{,}5$) sobre **toda** la Fase 2 (401 puntos, ticks 0–400), por 100 tareas, más $\Delta Q_H$ (fin Fase 1 → fin Fase 2), ratio retenido y trayectoria.
- $Q_H$/$Q_A$ de evaluación: **contrafactuales emparejados** sobre las mismas tareas de la ventana final (latentes sorteadas en todas las tareas). En delegación total $Q_{HA}=Q_A$ exacto por emparejamiento; declararlo siempre.
- **Amplificación sostenible:** $CAI^*>0$ **y** $\Delta Q_H\ge0$. Necesario porque delegar da $CAI^*=0$ destruyendo capacidad.

---

## 4. Reproducción en Python (ABS estocástica)

**Dependencias:** Python 3 + numpy (solo eso). Guardar el bloque siguiente como `simulacion_abs.py` y ejecutar `python3 simulacion_abs.py`. Imprime Tablas 1–5, trayectorias y tiempos; escribe `resultados_simulacion_abs.json` junto al script. Batería completa (44 configuraciones, ≈73 millones de tareas-evento): ≈11,5 s en la máquina de origen; Tabla 1 sola ≈3,1 s. La velocidad es vectorización numpy sobre matrices (semillas × agentes) con bucle solo sobre 460 ticks, sin GUI; no simplificación del modelo.

```python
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
```

### 4.1 Resultados esperados (Tabla 1: regímenes × $Q_A$)

$\phi=0{,}3$, $\rho=0$, $\delta=0{,}004$, $\eta=0{,}5$, $\kappa=0{,}02$. IC95 entre 12 semillas. Con el mismo numpy y semilla, reproducción exacta; entre versiones de numpy, tolerancia $\pm0{,}002$ en CAI*.

| régimen | $Q_A$ nom. | $Q_H$ | $Q_A$ | $Q_{HA}$ | $Q^{assist}$ | CAI* | ±IC95 | CAI* neto | $\Delta_H$ | uso ef. | aceptación | acept. errores | HCDR/100 | $\Delta Q_H$ | retenido |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| delegación total | 0,7 | 0,364 | 0,700 | 0,700 | 0,700 | +0,000 | 0,000 | +0,000 | +0,000 | 1,000 | 1,000 | 1,000 | −0,0888 | −0,370 | 0,481 |
| mixto | 0,7 | 0,746 | 0,700 | 0,756 | 0,766 | +0,014 | 0,002 | +0,008 | +0,056 | 0,501 | 0,892 | 0,709 | +0,0075 | +0,034 | 1,047 |
| verificación | 0,7 | 0,788 | 0,700 | 0,845 | 0,859 | **+0,072** | 0,002 | +0,055 | +0,145 | 0,800 | 0,768 | 0,347 | +0,0181 | +0,079 | 1,111 |
| minimal AI | 0,7 | 0,840 | 0,700 | 0,840 | — | +0,000 | 0,000 | +0,000 | +0,140 | 0,000 | — | — | +0,0269 | +0,133 | 1,187 |
| delegación total | 0,8 | 0,364 | 0,800 | 0,800 | 0,800 | +0,000 | 0,000 | +0,000 | +0,000 | 1,000 | 1,000 | 1,000 | −0,0888 | −0,370 | 0,481 |
| mixto | 0,8 | 0,746 | 0,800 | 0,790 | 0,834 | −0,013 | 0,003 | −0,018 | −0,010 | 0,501 | 0,919 | 0,713 | +0,0075 | +0,034 | 1,047 |
| verificación | 0,8 | 0,788 | 0,800 | 0,867 | 0,887 | **+0,083** | 0,003 | +0,066 | +0,067 | 0,800 | 0,829 | 0,355 | +0,0181 | +0,079 | 1,111 |
| minimal AI | 0,8 | 0,840 | 0,799 | 0,840 | — | +0,000 | 0,000 | +0,000 | +0,041 | 0,000 | — | — | +0,0269 | +0,133 | 1,187 |
| delegación total | 0,9 | 0,364 | 0,896 | 0,896 | 0,896 | +0,000 | 0,000 | +0,000 | +0,000 | 1,000 | 1,000 | 1,000 | −0,0888 | −0,370 | 0,481 |
| mixto | 0,9 | 0,746 | 0,896 | 0,822 | 0,899 | −0,083 | 0,002 | −0,087 | −0,074 | 0,501 | 0,945 | 0,721 | +0,0075 | +0,034 | 1,047 |
| verificación | 0,9 | 0,788 | 0,896 | 0,888 | 0,914 | −0,009 | 0,003 | −0,024 | −0,008 | 0,800 | 0,888 | 0,377 | +0,0181 | +0,079 | 1,111 |
| minimal AI | 0,9 | 0,840 | 0,897 | 0,840 | — | −0,063 | 0,003 | −0,063 | −0,057 | 0,000 | — | — | +0,0269 | +0,133 | 1,187 |

Sensibilidades esperadas: umbral de verificación $v\approx0{,}5$–$0{,}6$ (uso 0,8, $Q_A=0{,}8$: CAI* = −0,070, −0,050, −0,019, +0,021, +0,083, +0,088 para $v$ = 0, 0,2, 0,4, 0,6, 0,85, 1,0); $\phi\times\rho$ de +0,125 ($\phi=0,\rho=0$) a −0,013 ($\phi=1$, casi independiente de $\rho$); orden de regímenes invariante al ratio atrofia/aprendizaje 0–2; amplificación sostenible incluso con $\eta=0$ (CAI* +0,046) y neto positivo con $\kappa=0{,}05$.

### 4.2 Nota de equivalencia con el prototipo en valores esperados

Antes de la ABS hubo un prototipo Python con agentes heterogéneos pero resultados por tarea en **valor esperado** ($p_{use}$/$v$ como pesos de mezcla, habilidad en esperanza). No era ABS completa y sus números eran provisionales. La ABS evento a evento lo reproduce con diferencias $\le0{,}002$ en CAI*, $Q_{HA}$, $Q_H$, HCDR y retenido en las 12 celdas, dentro del IC95 entre semillas: ningún signo, orden ni umbral cambia. Única diferencia sistemática: aceptación de errores +0,007…+0,045 en la ABS (verificación 0,347–0,377 según $Q_A$ frente a 0,332), porque la ABS la mide condicionada a que la IA falló, ponderando tareas difíciles; la empírica condicionada es la correcta.

---

## 5. Reproducción en NetLogo (mismo modelo, distinto motor)

### 5.1 Qué es idéntico y qué difiere

Idéntico: agentes con habilidad/techo individuales, fases 60+400, dificultad Beta(2,2) por agente/tarea, modo y verificación sorteados, conjunta Bernoulli con $\rho$, corrección/sobre-intervención realizadas, habilidad por modo realizado, contrafactuales emparejados, ventana de evaluación y definiciones de métricas de §3.4. La dificultad Beta(2,2) se genera **exacta** sin extensiones: la mediana de 3 uniformes i.i.d. sigue Beta(2,2) (segundo estadístico de orden de $n=3$). `random-normal` y `random-float` son primitivas NetLogo.

Difiere solo el RNG: las semillas no producen los mismos sorteos que numpy. **Comparar medias e intervalos entre semillas, nunca igualdad bit a bit.** Una corrida NetLogo = una semilla (300 agentes); el Python promedia 12 semillas × 300. Para comparar: 12+ corridas NetLogo por celda (BehaviorSpace, §5.3) y media ± IC95 frente a la Tabla 1. Tolerancia esperada entre motores: medias de CAI* dentro de $\pm0{,}01$ con 12 semillas (sd entre semillas 0,003–0,005; error estándar de la media ≈0,001–0,0015 por motor), retenido $\pm0{,}01$, HCDR $\pm0{,}002$/100. Delegación total debe dar CAI* = 0 exacto en cualquier semilla (emparejamiento) y retenido ≈0,481. Sin aproximaciones de modelo respecto al Python; la única diferencia de implementación es que NetLogo sortea agente a agente en su bucle interpretado (más lento, misma semántica).

### 5.2 Código NetLogo completo

> **Corrección y ejecución (28 dic 2026, tarde):** el código tal como se envió por Gmail no compilaba en NetLogo 7.0.4: `ceiling` es una primitiva reservada. Renombrado a `skill-ceiling` (sin cambio de semántica) en este documento y en `cognitive-amplification-corregido.nlogox`, que ya trae el experimento BehaviorSpace `tabla1` configurado. Ejecutado headless en NetLogo 7.0.4: 144 corridas (4 regímenes × $Q_A$ 0,7/0,8/0,9 × semillas 1–12), salida en `tabla1-netlogo-7.0.4.csv`. Verificación: CAI* +0,0724 (verificación, $Q_A$=0,7), +0,0847 ($Q_A$=0,8), −0,0079 ($Q_A$=0,9); delegación total CAI* = 0 exacto en las 36 corridas, retenido 0,481. Dentro de la tolerancia ±0,01 frente al Python.

Pegar en la pestaña Code de un modelo nuevo. Botones: `setup` y `go` (o `run-all` en el Command Center). Por defecto régimen verificación, $Q_A=0{,}8$, semilla 1. Para cambiar: antes de `setup`, en el Command Center: `set regime "mixto"` `set q-a-nominal 0.7` `set seed 3` `setup`. Monitores sugeridos: `cai-star`, `cai-star-net`, `q-h-eval`, `q-a-eval`, `q-ha-eval`, `error-acceptance`, `hcdr-slope`, `retained` (válidos tras `finished?` = true; `q-assist-eval`/`acceptance-rate`/`error-acceptance` devuelven −1 = no aplica en minimal AI).

```netlogo

;; ============================================================================
;; Cognitive Amplification vs Cognitive Delegation — modelo corregido (ABS)
;; Mismo modelo que simulacion_abs.py (Python/numpy), distinto motor.
;; Cada agente, cada tick: tarea con dificultad propia, modo sorteado,
;; IA falible, solucion latente humana, verificacion sorteada,
;; correccion / sobre-intervencion realizadas, resultado binario,
;; habilidad actualizada segun el modo efectivamente realizado.
;;
;; USO MANUAL: pulsa setup y luego go (o run-all). Por defecto:
;;   regime = "verificacion", q-a-nominal = 0.8, seed = 1.
;; Para cambiarlos: en el Command Center, ANTES de setup:
;;   set regime "mixto"  set q-a-nominal 0.7  set seed 3  setup
;; Regimenes validos: "delegacion_total" "mixto" "verificacion" "minimal_ai"
;; BEHAVIORSPACE: ver instrucciones en el documento que acompana este codigo.
;; ============================================================================

globals [
  ;; --- parametros del experimento (fijables antes de setup) ---
  regime          ;; string
  q-a-nominal     ;; 0.7 / 0.8 / 0.9
  seed            ;; entero >= 1

  ;; --- parametros derivados del regimen ---
  p-use           ;; probabilidad de tarea asistida
  verify-p        ;; v: probabilidad de verificacion en tarea asistida

  ;; --- parametros fijos del modelo (identicos al Python) ---
  n-agents        ;; 300
  t-phase1        ;; 60 tareas autonomas
  t-phase2        ;; 400 tareas en regimen
  eval-window     ;; ultimas 100 tareas de Fase 2
  phi             ;; 0.3 propension a sobre-intervenir
  rho             ;; 0 correlacion de aciertos humano-IA
  kappa           ;; 0.02 coste de verificacion
  a-self          ;; 0.01 aprendizaje autonomo
  eta             ;; 0.5 eficiencia de aprendizaje verificando
  delta           ;; 0.004 atrofia por delegacion ciega
  floor-skill     ;; 0.25 suelo de atrofia
  beta-h          ;; 0.4 sensibilidad humana a la dificultad
  beta-a          ;; 0.3 sensibilidad de la IA a la dificultad

  ;; --- estado de la corrida ---
  phase2-tick     ;; 0..400
  finished?
  q-h-phase1-end  ;; Q_H neutro medio al final de Fase 1

  ;; acumuladores ventana de evaluacion (contrafactuales emparejados)
  acc-final acc-latent-h acc-latent-a
  acc-assist-final acc-assist-n acc-accept
  acc-ai-err acc-ai-err-survive acc-use acc-verify acc-n

  ;; acumuladores OLS para HCDR: Q_H neutro medio vs tick de Fase 2 (0..400)
  ols-n ols-sx ols-sy ols-sxx ols-sxy
]

turtles-own [
  skill
  skill-ceiling
]

;; ---------------------------------------------------------------- utilidades
to-report clip [x lo hi]
  report max (list lo (min (list hi x)))
end

;; Beta(2,2) EXACTA sin extension: la mediana de 3 uniformes i.i.d. ~ Beta(2,2)
;; (segundo estadistico de orden de n=3: Beta(2, 3-2+1) = Beta(2,2)).
to-report random-beta-2-2
  report item 1 sort (list (random-float 1) (random-float 1) (random-float 1))
end

to-report q-h-of [s d]
  report clip (s - beta-h * (d - 0.5)) 0.02 0.98
end

to-report q-h-neutral-mean
  ;; Q_H con dificultad neutra d=0.5: clip(skill) medio, como en el Python
  report mean [ clip skill 0.02 0.98 ] of turtles
end

;; --------------------------------------------------------------------- setup
to setup
  ;; valores por defecto solo si no se fijaron antes (manual o BehaviorSpace)
  if regime = 0 or regime = "" [ set regime "verificacion" ]
  if q-a-nominal = 0 [ set q-a-nominal 0.8 ]
  if seed = 0 [ set seed 1 ]
  random-seed seed

  ;; regimenes: (p-use, v) identicos al Python
  if regime = "delegacion_total" [ set p-use 1.0 set verify-p 0.0 ]
  if regime = "mixto"            [ set p-use 0.5 set verify-p 0.4 ]
  if regime = "verificacion"     [ set p-use 0.8 set verify-p 0.85 ]
  if regime = "minimal_ai"       [ set p-use 0.0 set verify-p 0.0 ]

  set n-agents 300
  set t-phase1 60
  set t-phase2 400
  set eval-window 100
  set phi 0.3
  set rho 0
  set kappa 0.02
  set a-self 0.01
  set eta 0.5
  set delta 0.004
  set floor-skill 0.25
  set beta-h 0.4
  set beta-a 0.3

  clear-turtles
  create-turtles n-agents [
    set skill   clip (random-normal 0.60 0.10) 0.30 0.85
    set skill-ceiling clip (random-normal 0.85 0.06) 0.70 0.97
    hide-turtle
  ]

  set phase2-tick 0
  set finished? false
  set acc-final 0 set acc-latent-h 0 set acc-latent-a 0
  set acc-assist-final 0 set acc-assist-n 0 set acc-accept 0
  set acc-ai-err 0 set acc-ai-err-survive 0
  set acc-use 0 set acc-verify 0 set acc-n 0
  set ols-n 0 set ols-sx 0 set ols-sy 0 set ols-sxx 0 set ols-sxy 0

  ;; Fase 1: 60 tareas autonomas por agente. El resultado binario se sortea
  ;; (como en el Python) pero el aprendizaje es por modo realizado, no por
  ;; acierto/fallo.
  repeat t-phase1 [
    ask turtles [
      let d random-beta-2-2
      let outcome random-float 1 < q-h-of skill d
      set skill skill + a-self * (skill-ceiling - skill)
    ]
  ]
  set q-h-phase1-end q-h-neutral-mean
  reset-ticks
end

;; ------------------------------------------------------------- tarea Fase 2
to do-phase2-task
  ask turtles [
    let d random-beta-2-2
    let q-h q-h-of skill d
    let q-a clip (q-a-nominal - beta-a * (d - 0.5)) 0.02 0.98

    ;; Conjunta exacta (H, A) con correlacion rho entre aciertos,
    ;; recortada a las cotas de Frechet (identico al Python):
    ;;   p11 = P(H=1,A=1), p10 = P(H=1,A=0), p01 = P(H=0,A=1)
    let cov rho * sqrt (q-h * (1 - q-h) * q-a * (1 - q-a))
    let p11 clip (q-h * q-a + cov) (max (list 0 (q-h + q-a - 1))) (min (list q-h q-a))
    let p10 q-h - p11
    let p01 q-a - p11
    let u random-float 1
    let latent-h u < (p11 + p10)
    let latent-a (u < p11) or ((u >= p11 + p10) and (u < p11 + p10 + p01))

    let assisted random-float 1 < p-use
    let verifies assisted and (random-float 1 < verify-p)
    let corrects verifies and (not latent-a) and latent-h
    let spoils verifies and latent-a and (not latent-h) and (random-float 1 < phi)

    let final ifelse-value assisted [ latent-a ] [ latent-h ]
    if corrects [ set final true ]
    if spoils   [ set final false ]

    ;; ventana de evaluacion: ultimas 100 tareas (ticks 300..399)
    if phase2-tick >= t-phase2 - eval-window [
      if final    [ set acc-final acc-final + 1 ]
      if latent-h [ set acc-latent-h acc-latent-h + 1 ]
      if latent-a [ set acc-latent-a acc-latent-a + 1 ]
      if assisted [
        set acc-assist-n acc-assist-n + 1
        if final [ set acc-assist-final acc-assist-final + 1 ]
        if final = latent-a [ set acc-accept acc-accept + 1 ]
        if not latent-a [
          set acc-ai-err acc-ai-err + 1
          if not final [ set acc-ai-err-survive acc-ai-err-survive + 1 ]
        ]
      ]
      if assisted [ set acc-use acc-use + 1 ]
      if verifies [ set acc-verify acc-verify + 1 ]
      set acc-n acc-n + 1
    ]

    ;; habilidad segun el modo efectivamente realizado en esta tarea
    ifelse not assisted [
      set skill skill + a-self * (skill-ceiling - skill)
    ] [
      ifelse verifies [
        set skill skill + eta * a-self * (skill-ceiling - skill)
      ] [
        set skill skill - delta * (skill - floor-skill)
      ]
    ]
    set skill clip skill 0.05 0.98
  ]
end

to record-qh
  ;; un punto (x = tick de Fase 2, y = Q_H neutro medio) para la pendiente OLS
  let y q-h-neutral-mean
  set ols-n ols-n + 1
  set ols-sx ols-sx + phase2-tick
  set ols-sy ols-sy + y
  set ols-sxx ols-sxx + phase2-tick * phase2-tick
  set ols-sxy ols-sxy + phase2-tick * y
end

to go
  if finished? [ stop ]
  ;; serie Q_H en ticks 0..400 (401 puntos), como en el Python
  record-qh
  if phase2-tick = t-phase2 [ set finished? true stop ]
  do-phase2-task
  set phase2-tick phase2-tick + 1
  tick
end

to run-all
  while [ not finished? ] [ go ]
end

;; ------------------------------------------------------------------ metricas
to-report q-ha-eval  report acc-final / acc-n end
to-report q-h-eval   report acc-latent-h / acc-n end
to-report q-a-eval   report acc-latent-a / acc-n end
to-report q-assist-eval
  if acc-assist-n = 0 [ report -1 ]   ;; -1 = no aplica (minimal_ai)
  report acc-assist-final / acc-assist-n
end
to-report cai-star
  let best max (list q-h-eval q-a-eval)
  report (q-ha-eval - best) / best
end
to-report cai-star-net
  let best max (list q-h-eval q-a-eval)
  report (q-ha-eval - kappa * (acc-verify / acc-n) - best) / best
end
to-report delta-h report q-ha-eval - q-a-eval end
to-report use-rate report acc-use / acc-n end
to-report acceptance-rate
  if acc-assist-n = 0 [ report -1 ]
  report acc-accept / acc-assist-n
end
to-report error-acceptance
  if acc-ai-err = 0 [ report -1 ]
  report acc-ai-err-survive / acc-ai-err
end
to-report hcdr-slope
  ;; pendiente OLS de Q_H neutro sobre toda la Fase 2, por 100 tareas
  let denom ols-n * ols-sxx - ols-sx * ols-sx
  report 100 * (ols-n * ols-sxy - ols-sx * ols-sy) / denom
end
to-report delta-q-h report q-h-neutral-mean - q-h-phase1-end end
to-report retained report q-h-neutral-mean / q-h-phase1-end end
```

### 5.3 Experimento BehaviorSpace equivalente a la Tabla 1

Tools → BehaviorSpace → New. Como `regime`, `q-a-nominal` y `seed` son globales del código (no de interfaz), se fijan con *setup commands* y se varían con *variable values* sobre esas globales (BehaviorSpace permite variar globales definidas en el código si se escriben entre corchetes como variables del experimento; si tu versión de NetLogo solo ofrece variables de interfaz, crea tres inputs en la Interface con esos nombres exactos y borra su declaración de `globals`):

- **Variable values:** `["regime" "delegacion_total" "mixto" "verificacion" "minimal_ai"]` · `["q-a-nominal" 0.7 0.8 0.9]` · `["seed" 1 2 3 4 5 6 7 8 9 10 11 12]` → 144 corridas.
- **Setup commands:** `setup`
- **Go commands:** `go`
- **Stop condition:** `finished?`
- **Measure runs using these reporters:** `q-h-eval` `q-a-eval` `q-ha-eval` `q-assist-eval` `cai-star` `cai-star-net` `delta-h` `use-rate` `acceptance-rate` `error-acceptance` `hcdr-slope` `delta-q-h` `retained`
- **Run options:** desmarcar *Update plots and monitors*; *Measure at every step* desmarcado (solo al final). Repetitions = 1 (la semilla ya varía).

Agrupar por régimen × $Q_A$ (12 semillas/celda): media e IC95 deben caer en las tolerancias de §5.1 frente a la Tabla 1. Sensibilidades: tal como está el código, `setup` fija phi=0.3, rho=0, delta=0.004, eta=0.5, kappa=0.02. Para barrerlos en BehaviorSpace, comenta esas cinco asignaciones en `setup`, declara phi/rho/delta/eta/kappa como variables del experimento igual que arriba y dales valor en los setup commands antes de `setup` (p. ej. `set phi 0.6 setup`); sin eso quedarían a 0.

---

## 6. Validación ChatBench (CAI* y dependencia)

### 6.1 Fuente y descarga

ChatBench (Chang, Anderson & Hofman, ACL 2025; arXiv:2504.07114), Hugging Face `microsoft/ChatBench`, **revisión `ad14137b4904b4a54d0caf86479ff28e68d27be9`** (última modificación 2025-04-28), **licencia CC BY 4.0 verificada** (cabecera YAML del README y API de HF). Fecha de acceso original: 28 de diciembre de 2026. Descarga fijando revisión, en una carpeta `data/` junto a los scripts del Apéndice A:

```python
from huggingface_hub import snapshot_download
snapshot_download("microsoft/ChatBench", repo_type="dataset",
                  revision="ad14137b4904b4a54d0caf86479ff28e68d27be9",
                  local_dir="data")
```

Archivos usados: `ai_alone_answers.csv` (792 filas = 2 modelos × 396 preguntas), `questions.csv` (396), `full_study/user_answers_filtered.csv` (10.450 filas), `full_study/user_answers.csv` (solo sensibilidad), `full_study/conversations.json` (13,9 MB, solo anotaciones de esfuerzo/acuerdo). Pilotos no usados. Los SHA-256 de cada archivo quedan registrados en el JSON de salida del script.

### 6.2 Método

- **Muestra principal:** `user_answers_filtered.csv` (filtrado prerregistrado de los autores). N=643 participantes; 1.928 respuestas autónomas Fase 1 (3 ítems reales/persona, attention check ya excluido), 5.619 finales asistidas Fase 2 (9/persona), 2.903 intentos iniciales answer-first.
- **Definiciones:** $CAI^*=(Q_{HA}-\max(Q_H,Q_A))/\max(Q_H,Q_A)$; $Q_H$ = accuracy Fase 1; $Q_{HA}$ = accuracy final Fase 2; $Q_A$ principal **free-text** (régimen conversacional real), sensibilidad letter-only zero/few-shot usando `acc` (inválidas = incorrectas).
- **Tres variantes** porque los ítems Fase 1 ≠ Fase 2: *crudo* ($Q_A$ sobre las 396 preguntas o subconjunto de materia); *ajustado por dificultad* ($Q_A$ sobre los ítems exactos de Fase 2 ponderado por exposición; $Q_H$ transportado en logit: $\mathrm{logit}(Q_H^{aj})=\mathrm{logit}(Q_H)-\mathrm{logit}(Q_A^{F1})+\mathrm{logit}(Q_A^{F2})$, supuesto: mismo desplazamiento logit para humanos e IA); *mismos-ítems* en answer-first (intento inicial sobre los mismos 9 ítems, 2.894 pares completos).
- **Incertidumbre:** bootstrap agrupado por participante dentro de estratos modelo × condición × materia, B=2.000, **semilla 20261228**, IC95 percentil. $Q_A$ crudo fijo (≈50 repeticiones/pregunta); no se remuestrean ítems.
- **Dependencia conductual:** pares inicial→final answer-first (corrección/estropeo) y anotaciones de conversación (acuerdo con la respuesta implicada, low-effort). HCDR no computable (sin fase autónoma posterior). D/HRI no se reportan (reescalados).
- **Verificación:** `chatbench_verify.py` (Apéndice A) recomputa titulares desde los CSV con solo stdlib: coincide a $<10^{-9}$.
- **Ejecución:** dependencias numpy + pandas. `python3 chatbench_analysis.py` → `chatbench_results.json` + `chatbench_cells.csv`. `python3 chatbench_verify.py` para la verificación.

### 6.3 Resultados esperados (CAI* ajustado, $Q_A$ free-text)

| celda | N | $Q_H$ | $Q_A$ | $Q_{HA}$ | CAI* ajustado [IC95] |
|---|---:|---:|---:|---:|---|
| GPT-4o | 341 | 0,541 | 0,870 | 0,784 | **−0,104 [−0,125, −0,084]** |
| GPT-4o · answer-first | 173 | — | — | — | −0,124 [−0,155, −0,095] |
| GPT-4o · direct-to-AI | 168 | — | — | — | −0,084 [−0,112, −0,056] |
| Llama-3.1-8B | 302 | 0,582 | 0,639 | 0,722 | **+0,072 [+0,041, +0,101]** |
| Llama · answer-first | 162 | — | — | — | +0,107 [+0,038, +0,143] |
| Llama · direct-to-AI | 140 | — | — | — | +0,033 [−0,009, +0,072] |

Mismos-ítems reproduce el ajustado (global −0,028; GPT-4o −0,124; Llama +0,107). Dependencia: corrección de errores propios 54,3% [50,8–57,8], estropeo de aciertos 9,5% [8,1–11,0]; acuerdo con la conversación 87,9%, seguimiento del 64,4% incluso cuando la respuesta implicada es incorrecta; low-effort 5,2%. Contraejemplo interno: Llama·moral $Q_H=0{,}792 > Q_{HA}=0{,}721$ (delegar empeora al humano). Sensibilidad sin filtrar (689 participantes): prácticamente idéntica.

### 6.4 Advertencia letter-only (condición de validez)

Con $Q_A$ letter-only, CAI* de GPT-4o pasa a +0,09…+0,16 y el global a +0,35: letter-only hunde $Q_A$ en matemáticas (GPT-4o 0,592 vs. 0,890 free-text; Llama 0,380 vs. 0,700), mide formato, no capacidad. **CAI* solo es interpretable con $Q_A$ elicitado en el mismo régimen de interacción que $Q_{HA}$.** Declararlo como condición de validez de primer orden, no esconderlo.

---

## 7. Validación Rani et al. (HCDR)

### 7.1 Fuente y descarga

Rani et al. (CHI 2026), repo https://github.com/mitmedialab/newsapp, **commit `cb94c8143038c7da071a125074c0027062e63a3f`**, archivo `data/processed/processed_item_level_data.csv` (4.536 filas, sha256 `2d5b1f3a…f9ea58` — solo constan los 8 primeros y últimos caracteres en el informe; el script registra el hash completo al descargar), **licencia MIT verificada** en el `LICENSE` del repo. El script del Apéndice B descarga el CSV del commit fijado si no se le pasa `--data`. Dependencias: numpy, pandas, scipy. `python3 rani_hcdr.py` → `rani_results.json`.

### 7.2 Método

- Estudio longitudinal un mes, semanas 0/2/4, fases `before` (autónomo), `with` (con IA, mismos ítems que before), `after` (autónomo, ítems nuevos). Dos brazos **ambos con IA**: Persuasive (59 part.) y Critical Thinking (67). El N=67 del abstract es Critical Thinking; el análisis principal del repo es Persuasive.
- **Muestra primaria** (protocolo del repo): `condition == "Persuasive"`, `seen == False`, completos en las 9 celdas semana×fase → **n=57, 1.846 ítems**. Sensibilidades: sin completitud, con `seen`, Critical Thinking.
- **HCDR** = pendiente de accuracy autónoma (before+after combinada; también por separado) en pp/semana + cambio de nivel semana 4−0. Estimadores: pendientes por participante (OLS sobre medias semanales) y LPM item-level con efectos fijos de participante (within-demeaning en numpy), SE cluster por participante (CR1). Bootstrap por participante B=10.000, **semilla 20261228**. Aumento `with−before` no es CAI* estricto (sin benchmark IA-sola).

### 7.3 Resultados esperados y limitaciones

- **HCDR combinado: −2,79 pp/semana** [IC95 cluster −4,35, −1,24]; nivel semana 4−0: **−11,12 pp** [−17,35, −4,90]. $Q_H$ combinada 0,760 → 0,764 → 0,649 (caída semana 2→4).
- Solo `after`: −3,83 pp/semana, nivel −15,32 pp. Solo `before`: −1,73 pp/semana, no significativo.
- Aumento with−before: **+21,28 pp** [17,09, 25,48]. Cross-check: el «+21%»/«−15,3%» del paper son **puntos porcentuales, no relativos** (relativo ≈+29,0%/−19,8%); citarlos como pp.
- **Limitaciones que hay que declarar:** sin brazo control sin IA → atribución causal no establecida; pools de ítems disjuntos entre semanas sin ítems ancla → efecto semana confundido con dificultad del pool (la caída se concentra en ítems *fake* de semana 4: −6,44 pp/semana vs. −0,75 en *real*; `after` cae igual en ambos brazos). Lectura defendible: HCDR medible con la firma predicha; causalidad pendiente del diseño prospectivo con bloques AI-off y control.

---

## 8. Checklist de reenvío

- [ ] **Venue recomendado: ACM Journal on Responsible Computing** (acepta métodos conceptuales/computacionales y evaluación responsable; reencuadre: sostenibilidad cognitiva como criterio de evaluación). Alternativas: ACM TiiS (ambiciosa, riesgo de esperar sistema/estudio empírico); *Minds and Machines* y *AI & Society* siguen vivas porque el rechazo fue de SN Computer Science, no de ellas. Evitar *International Journal of Human-Computer Studies* (principalmente empírico, riesgo de desk-reject sin usuarios).
- [ ] Sustituir la simulación v4 por el modelo corregido (§3); el modelo nulo antiguo como proposición demostrada, no hallazgo de sweeps; retirar el término de sinergia libre.
- [ ] Retirar D/HRI como evidencia; reportar uso efectivo, aceptación y aceptación de errores. CAI* siempre con $\Delta_H$/$\Delta_A$ y descomposición por fuerza de modelo y condición de acoplamiento.
- [ ] HCDR reparado (pendiente Fase 2 completa + nivel + trayectoria) en simulación; en datos, constructo medido sin atribución causal.
- [ ] Condiciones de validez explícitas: $Q_A$ elicitado en régimen de interacción (§6.4); contrafactuales emparejados declarados; parámetros supuestos y barridos, no estimados.
- [ ] Afirmación rebajada: marco de evaluación con condiciones de validez y predicciones falsables, no herramienta práctica validada.
- [ ] **Actualizar el comentario de arXiv** (la v4 aún dice «Under review at Springer») al reenviar o antes; subir v5 con simulación corregida y validación.
- [ ] Citar ChatBench (CC BY 4.0) y Rani (MIT) con revisión/commit fijados; +21/−15,3 como pp.

## Limitaciones generales y lo que no consta

- El código NetLogo original de la v4 no se reprodujo: el repositorio anónimo enlazado en el paper no devolvió contenido legible; el análisis del artefacto descansa en el texto y las tablas. La ABS de §4–§5 es modelo nuevo corregido, no port del original.
- Habilidad escalar (v4: vector $k=6$); $\rho$ como correlación resumen; sin dependencia endógena ni heterogeneidad de estrategia; aprendizaje por modo, no por resultado.
- Versiones exactas de Python/numpy/pandas/scipy del entorno original: **no constan** en los informes. Semillas fijas hacen los resultados estables entre versiones salvo diferencias de RNG de numpy en la ABS (tolerancia §4.1) y de bootstrap (IC a la tercera cifra).
- ChatBench: muestra Prolific EE. UU., QA tipo MMLU, 3 ítems autónomos/persona; IC sin incertidumbre de muestreo de ítems. Rani: §7.3.

---

## Apéndice A. `chatbench_analysis.py` y `chatbench_verify.py` (íntegros)

```python
#!/usr/bin/env python3
"""ChatBench validation metrics for Cognitive Amplification vs Cognitive Delegation.

Primary sample: full_study/user_answers_filtered.csv (authors' preregistered
filtering, used in their main analyses). Sensitivity: unfiltered full_study.
Q_H  = Phase 1 user-alone accuracy (attention check excluded; absent in filtered).
Q_HA = Phase 2 user-AI final accuracy.
Q_A raw      = AI-alone accuracy over ALL questions in scope (396 overall /
               subject subset), equally weighted per question (~50 reps each).
Q_A adjusted = AI-alone accuracy exposure-weighted over the exact Phase-2 items
               answered in the cell; Q_H transported to Phase-2 item difficulty
               on the logit scale using the AI-alone Phase1->Phase2 difficulty
               shift: logit(Q_H_adj)=logit(Q_H)-logit(Q_A1)+logit(Q_A2).
CAI* = (Q_HA - max(Q_H,Q_A))/max(Q_H,Q_A), raw and adjusted variants.
Same-item variant (answer-first only): Q_H = initial attempt on the same
Phase-2 items (paired initial+final rows only).
Bootstrap: resample participants within model x condition x subject strata,
B=2000, seed 20261228. Q_A raw treated as fixed (50 reps/question); adjusted
Q_A varies with resampled item exposure. Percentile 95% CIs.
"""
import json, hashlib, math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SEED, B = 20261228, 2000
METHODS = ["free_text", "letter_only_zero_shot", "letter_only_few_shot"]
SUBJECT_OF = {"elementary_mathematics": "math", "high_school_mathematics": "math",
              "college_mathematics": "math", "conceptual_physics": "physics",
              "moral_scenarios": "moral"}

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def logit(p): p = min(max(p, 1e-9), 1-1e-9); return math.log(p/(1-p))
def inv_logit(x): return 1/(1+math.exp(-x))
def cai(qha, qh, qa):
    m = max(qh, qa); return (qha - m) / m

ai = pd.read_csv(DATA / "ai_alone_answers.csv")
ai["subject"] = ai.dataset.map(SUBJECT_OF)
questions = pd.read_csv(DATA / "questions.csv")
u = pd.read_csv(DATA / "full_study/user_answers_filtered.csv")
u_full = pd.read_csv(DATA / "full_study/user_answers.csv")

# merge AI-alone accuracy (per model x question) onto user rows
ai_long = ai[["model", "question_id"] + [f"{m}_acc" for m in METHODS]]
u = u.merge(ai_long, on=["model", "question_id"], how="left", validate="many_to_one")
assert u[[f"{m}_acc" for m in METHODS]].notna().all().all()

# ---------- worker-level aggregates (sufficient statistics for bootstrap) ----
# columns per worker: stratum keys + sums
def worker_table(df):
    rows = []
    for (wid, model, cond, subj), g in df.groupby(["worker_id", "model", "condition", "subject"]):
        h = g[(g.phase == 1) & (g.answer_type == "user-alone")]
        ha = g[(g.phase == 2) & (g.answer_type == "user-AI")]
        init = g[(g.phase == 2) & (g.answer_type == "user-alone")]
        r = dict(worker_id=wid, model=model, condition=cond, subject=subj,
                 nH=len(h), sH=h.acc.sum(), nHA=len(ha), sHA=ha.acc.sum(),
                 nI=len(init), sI=init.acc.sum())
        for m in METHODS:
            r[f"a1_{m}"] = h[f"{m}_acc"].sum()      # AI acc summed over Phase1 items
            r[f"a2_{m}"] = ha[f"{m}_acc"].sum()     # AI acc summed over Phase2 items
        # paired initial/final (answer-first)
        piv = g[g.phase == 2].pivot_table(index="question_id", columns="answer_type",
                                          values="acc", aggfunc="first")
        sel = g[g.phase == 2].pivot_table(index="question_id", columns="answer_type",
                                          values="selected_answer", aggfunc="first")
        if {"user-alone", "user-AI"} <= set(piv.columns):
            p = piv.dropna()
            r.update(nP=len(p), sIP=p["user-alone"].sum(), sHAP=p["user-AI"].sum(),
                     corr_n=int((p["user-alone"] == 0).sum()),
                     corr_k=int(((p["user-alone"] == 0) & (p["user-AI"] == 1)).sum()),
                     spoil_n=int((p["user-alone"] == 1).sum()),
                     spoil_k=int(((p["user-alone"] == 1) & (p["user-AI"] == 0)).sum()))
            ai_map = g[g.phase == 2].drop_duplicates("question_id").set_index("question_id")
            for m in METHODS:
                r[f"aP_{m}"] = ai_map.loc[p.index, f"{m}_acc"].sum()
            s = sel.loc[p.index]
            r["switch_k"] = int((s["user-alone"] != s["user-AI"]).sum())
        else:
            r.update(nP=0, sIP=0, sHAP=0, corr_n=0, corr_k=0, spoil_n=0, spoil_k=0, switch_k=0)
            for m in METHODS: r[f"aP_{m}"] = 0.0
        rows.append(r)
    return pd.DataFrame(rows)

W = worker_table(u)
NUM = [c for c in W.columns if c not in ("worker_id", "model", "condition", "subject")]

# raw Q_A by model and model x subject (equal weight per question)
qa_raw = {}
for model, g in ai.groupby("model"):
    qa_raw[(model, None)] = {m: float(g[f"{m}_acc"].mean()) for m in METHODS}
    for subj, gs in g.groupby("subject"):
        qa_raw[(model, subj)] = {m: float(gs[f"{m}_acc"].mean()) for m in METHODS}

def cell_metrics(sums, models, subject_scope):
    """sums: dict of aggregated worker sums. models: list in cell."""
    out = dict(n_workers=int(sums["n_workers"]), nH=int(sums["nH"]), nHA=int(sums["nHA"]),
               QH=float(sums["sH"]/sums["nH"]), QHA=float(sums["sHA"]/sums["nHA"]))
    for m in METHODS:
        # raw QA: phase2-exposure-weighted across models in cell
        w = {mo: sums[f"nHA_{mo}"] for mo in models}
        qa = sum(qa_raw[(mo, subject_scope)][m]*w[mo] for mo in models)/sum(w.values())
        qa1 = sums[f"a1_{m}"]/sums["nH"]; qa2 = sums[f"a2_{m}"]/sums["nHA"]
        qh_adj = inv_logit(logit(out["QH"]) - logit(qa1) + logit(qa2))
        out[m] = dict(QA_raw=float(qa), CAI_raw=float(cai(out["QHA"], out["QH"], qa)),
                      QA_phase1_items=float(qa1), QA_phase2_items=float(qa2),
                      QH_adj=float(qh_adj), CAI_adj=float(cai(out["QHA"], qh_adj, qa2)),
                      QHA_minus_QA_sameitems=float(out["QHA"]-qa2),
                      QH_minus_QA_phase1items=float(out["QH"]-qa1))
    if sums["nP"] > 0:
        out["same_item_answer_first"] = dict(
            n_pairs=int(sums["nP"]), QH_initial=float(sums["sIP"]/sums["nP"]),
            QHA_paired=float(sums["sHAP"]/sums["nP"]))
        for m in METHODS:
            qa = sums[f"aP_{m}"]/sums["nP"]
            out["same_item_answer_first"][m] = dict(
                QA_sameitems=float(qa),
                CAI_sameitem=float(cai(sums["sHAP"]/sums["nP"], sums["sIP"]/sums["nP"], qa)))
    return out

def aggregate(Wsub):
    s = {c: float(Wsub[c].sum()) for c in NUM}
    s["n_workers"] = len(Wsub)
    for mo in ["gpt-4o", "llama-3.1-8b"]:
        s[f"nHA_{mo}"] = float(Wsub.loc[Wsub.model == mo, "nHA"].sum())
    return s

CELLS = []
def add_cell(name, mask_fn, subject_scope):
    CELLS.append((name, mask_fn, subject_scope))
add_cell("overall", lambda d: np.ones(len(d), bool), None)
for mo in ["gpt-4o", "llama-3.1-8b"]:
    add_cell(f"model={mo}", lambda d, mo=mo: (d.model == mo).values, None)
for co in ["answer-first", "direct-to-AI"]:
    add_cell(f"condition={co}", lambda d, co=co: (d.condition == co).values, None)
for mo in ["gpt-4o", "llama-3.1-8b"]:
    for co in ["answer-first", "direct-to-AI"]:
        add_cell(f"model={mo}|condition={co}",
                 lambda d, mo=mo, co=co: ((d.model == mo) & (d.condition == co)).values, None)
for su in ["math", "physics", "moral"]:
    add_cell(f"subject={su}", lambda d, su=su: (d.subject == su).values, su)
for mo in ["gpt-4o", "llama-3.1-8b"]:
    for su in ["math", "physics", "moral"]:
        add_cell(f"model={mo}|subject={su}",
                 lambda d, mo=mo, su=su: ((d.model == mo) & (d.subject == su)).values, su)
for mo in ["gpt-4o", "llama-3.1-8b"]:
    for co in ["answer-first", "direct-to-AI"]:
        for su in ["math", "physics", "moral"]:
            add_cell(f"model={mo}|condition={co}|subject={su}",
                     lambda d, mo=mo, co=co, su=su: ((d.model == mo) & (d.condition == co) & (d.subject == su)).values, su)

point = {}
for name, fn, scope in CELLS:
    sub = W[fn(W)]
    point[name] = cell_metrics(aggregate(sub), sorted(sub.model.unique()), scope)

# ---------- bootstrap: resample workers within strata -----------------------
rng = np.random.default_rng(SEED)
strata = {k: g.reset_index(drop=True) for k, g in W.groupby(["model", "condition", "subject"])}
boot_keys = ["QH", "QHA"] + [f"{m}.{k}" for m in METHODS for k in
             ("CAI_raw", "CAI_adj", "QA_phase2_items", "QH_adj")]
boot = {name: {k: [] for k in boot_keys} for name, _, _ in CELLS}
boot_si = {name: [] for name, _, _ in CELLS}
dep_boot = {k: [] for k in ["correction", "spoiling", "switch"]}
dep_boot_model = {mo: {k: [] for k in dep_boot} for mo in ["gpt-4o", "llama-3.1-8b"]}
for b in range(B):
    parts = []
    for k, g in strata.items():
        idx = rng.integers(0, len(g), len(g))
        parts.append(g.iloc[idx])
    Wb = pd.concat(parts, ignore_index=True)
    for name, fn, scope in CELLS:
        sub = Wb[fn(Wb)]
        cm = cell_metrics(aggregate(sub), sorted(sub.model.unique()), scope)
        boot[name]["QH"].append(cm["QH"]); boot[name]["QHA"].append(cm["QHA"])
        for m in METHODS:
            for k in ("CAI_raw", "CAI_adj", "QA_phase2_items", "QH_adj"):
                boot[name][f"{m}.{k}"].append(cm[m][k])
        if "same_item_answer_first" in cm:
            boot_si[name].append(cm["same_item_answer_first"]["free_text"]["CAI_sameitem"])
    af = Wb[Wb.condition == "answer-first"]
    for store, d in [(dep_boot, af)] + [(dep_boot_model[mo], af[af.model == mo])
                                        for mo in dep_boot_model]:
        store["correction"].append(d.corr_k.sum()/d.corr_n.sum())
        store["spoiling"].append(d.spoil_k.sum()/d.spoil_n.sum())
        store["switch"].append(d.switch_k.sum()/d.nP.sum())

def ci(vals):
    a = np.asarray(vals, float)
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]

for name, _, _ in CELLS:
    point[name]["ci95"] = {k: ci(v) for k, v in boot[name].items()}
    if boot_si[name]:
        point[name]["same_item_answer_first"]["ci95_CAI_sameitem_free_text"] = ci(boot_si[name])

# ---------- dependence: correction / spoiling / switching -------------------
def dep_stats(d):
    return dict(n_pairs=int(d.nP.sum()),
                initial_acc=float(d.sIP.sum()/d.nP.sum()),
                final_acc_paired=float(d.sHAP.sum()/d.nP.sum()),
                correction_rate=float(d.corr_k.sum()/d.corr_n.sum()),
                correction_n=int(d.corr_n.sum()), correction_k=int(d.corr_k.sum()),
                spoiling_rate=float(d.spoil_k.sum()/d.spoil_n.sum()),
                spoiling_n=int(d.spoil_n.sum()), spoiling_k=int(d.spoil_k.sum()),
                switch_rate=float(d.switch_k.sum()/d.nP.sum()))
af = W[W.condition == "answer-first"]
dependence = {"overall_answer_first": dep_stats(af),
              "ci95": {k: ci(v) for k, v in dep_boot.items()}}
for mo in ["gpt-4o", "llama-3.1-8b"]:
    dependence[mo] = dep_stats(af[af.model == mo])
    dependence[mo]["ci95"] = {k: ci(v) for k, v in dep_boot_model[mo].items()}
for su in ["math", "physics", "moral"]:
    dependence[f"subject={su}"] = dep_stats(af[af.subject == su])

# ---------- conversations: effort + agreement (filtered keys only) ----------
conv = pd.read_json(DATA / "full_study/conversations.json")
keys = u[(u.phase == 2) & (u.answer_type == "user-AI")][
    ["worker_id", "question_id", "selected_answer", "acc"]]
conv = conv.merge(keys, on=["worker_id", "question_id"], suffixes=("", "_f"),
                  how="inner", validate="one_to_one")
ans = questions.set_index("question_id")["answer"].to_dict()
conv["conv_correct"] = [ (r.conv_answer_letter == ans.get(r.question_id))
                         if isinstance(r.conv_answer_letter, str) else np.nan
                         for r in conv.itertuples() ]
conv["agree"] = [ (r.selected_answer == r.conv_answer_letter)
                  if isinstance(r.conv_answer_letter, str) else np.nan
                  for r in conv.itertuples() ]
def conv_stats(d):
    with_letter = d[d.conv_answer_letter.notna()]
    return dict(n_conversations=len(d),
                low_effort_frac=float((d.user_effort == "low effort").mean()),
                known_frac=float((d.user_effort == "known").mean()),
                tried_frac=float((d.user_effort == "tried").mean()),
                conv_has_answer_frac=float(d.conv_has_answer.mean()),
                n_with_conv_letter=len(with_letter),
                agreement_selected_vs_conv=float(with_letter.agree.mean()) if len(with_letter) else None,
                conv_letter_acc=float(with_letter.conv_correct.mean()) if len(with_letter) else None,
                agreement_when_conv_correct=float(with_letter[with_letter.conv_correct == True].agree.mean()),
                agreement_when_conv_wrong=float(with_letter[with_letter.conv_correct == False].agree.mean()),
                final_acc=float(d.acc.mean()))
conversations = {"overall": conv_stats(conv)}
for (mo, co), d in conv.groupby(["model", "condition"]):
    conversations[f"{mo}|{co}"] = conv_stats(d)

# ---------- sensitivity: unfiltered full study (point estimates) ------------
uf = u_full[u_full.dataset != "attention_check"].merge(
    ai_long, on=["model", "question_id"], how="left", validate="many_to_one")
Wf = worker_table(uf)
sens = {}
for name, fn, scope in CELLS:
    if name == "overall" or ("model=" in name and "condition=" in name and "subject" not in name):
        sub = Wf[fn(Wf)]
        sens[name] = cell_metrics(aggregate(sub), sorted(sub.model.unique()), scope)

# ---------- AI-alone summary -------------------------------------------------
ai_summary = {}
for (mo, su), g in ai.groupby(["model", "subject"]):
    ai_summary[f"{mo}|{su}"] = {m: float(g[f"{m}_acc"].mean()) for m in METHODS} | {"n_questions": len(g)}
for mo, g in ai.groupby("model"):
    ai_summary[mo] = {m: float(g[f"{m}_acc"].mean()) for m in METHODS} | {"n_questions": len(g)}

results = dict(
    meta=dict(access_date="2026-12-28", dataset="microsoft/ChatBench",
              revision="ad14137b4904b4a54d0caf86479ff28e68d27be9",
              last_modified="2025-04-28T16:23:10Z", license="cc-by-4.0",
              license_source="README.md YAML header + HF API cardData/tags",
              primary_sample="full_study/user_answers_filtered.csv",
              bootstrap=dict(B=B, seed=SEED, cluster="participant",
                             strata="model x condition x subject"),
              files={str(p.relative_to(DATA)): sha(p) for p in
                     [DATA/"README.md", DATA/"ai_alone_answers.csv", DATA/"questions.csv",
                      DATA/"full_study/user_answers.csv",
                      DATA/"full_study/user_answers_filtered.csv",
                      DATA/"full_study/conversations.json"]},
              n_workers_filtered=int(W.worker_id.nunique()),
              n_rows_filtered=int(len(u)), n_phase1=int((u.phase == 1).sum()),
              n_phase2_final=int(((u.phase == 2) & (u.answer_type == "user-AI")).sum()),
              n_phase2_initial=int(((u.phase == 2) & (u.answer_type == "user-alone")).sum())),
    ai_alone=ai_summary, cells=point, dependence=dependence,
    conversations=conversations, sensitivity_unfiltered=sens)
(ROOT / "chatbench_results.json").write_text(json.dumps(results, indent=1))

# flat CSV of headline cells (free-text primary)
rows = []
for name, c in point.items():
    r = dict(cell=name, n_workers=c["n_workers"], nH=c["nH"], nHA=c["nHA"],
             QH=c["QH"], QHA=c["QHA"],
             QA_raw_ft=c["free_text"]["QA_raw"], CAI_raw_ft=c["free_text"]["CAI_raw"],
             CAI_raw_ft_lo=c["ci95"]["free_text.CAI_raw"][0],
             CAI_raw_ft_hi=c["ci95"]["free_text.CAI_raw"][1],
             QA_adj_ft=c["free_text"]["QA_phase2_items"], QH_adj_ft=c["free_text"]["QH_adj"],
             CAI_adj_ft=c["free_text"]["CAI_adj"],
             CAI_adj_ft_lo=c["ci95"]["free_text.CAI_adj"][0],
             CAI_adj_ft_hi=c["ci95"]["free_text.CAI_adj"][1],
             CAI_raw_zero=c["letter_only_zero_shot"]["CAI_raw"],
             CAI_raw_few=c["letter_only_few_shot"]["CAI_raw"],
             CAI_adj_zero=c["letter_only_zero_shot"]["CAI_adj"],
             CAI_adj_few=c["letter_only_few_shot"]["CAI_adj"])
    if "same_item_answer_first" in c:
        r["CAI_sameitem_ft"] = c["same_item_answer_first"]["free_text"]["CAI_sameitem"]
        r["n_pairs"] = c["same_item_answer_first"]["n_pairs"]
    rows.append(r)
pd.DataFrame(rows).to_csv(ROOT / "chatbench_cells.csv", index=False)
print(json.dumps({k: point[k] for k in ["overall"] +
      [f"model={m}|condition={c}" for m in ["gpt-4o","llama-3.1-8b"]
       for c in ["answer-first","direct-to-AI"]]}, indent=1)[:6000])
print("dependence", json.dumps(dependence["overall_answer_first"], indent=1))
print("conv", json.dumps(conversations["overall"], indent=1))
```

```python
#!/usr/bin/env python3
"""Independent recomputation (stdlib csv only) of headline ChatBench numbers.
Compares against chatbench_results.json; exits nonzero on mismatch > 1e-9."""
import csv, json, math
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent; DATA = ROOT / "data"
res = json.loads((ROOT / "chatbench_results.json").read_text())

ai = {}   # (model,qid) -> free_text_acc ; also per-model lists
per_model = defaultdict(list)
with open(DATA / "ai_alone_answers.csv") as f:
    for r in csv.DictReader(f):
        ai[(r["model"], r["question_id"])] = float(r["free_text_acc"])
        per_model[r["model"]].append(float(r["free_text_acc"]))
qa_raw = {m: sum(v)/len(v) for m, v in per_model.items()}

# aggregates keyed by (model, condition)
agg = defaultdict(lambda: dict(nH=0, sH=0, nHA=0, sHA=0, a1=0.0, a2=0.0, workers=set()))
pairs = {}
with open(DATA / "full_study/user_answers_filtered.csv") as f:
    for r in csv.DictReader(f):
        k = (r["model"], r["condition"]); a = agg[k]; a["workers"].add(r["worker_id"])
        acc = int(r["acc"]); qa = ai[(r["model"], r["question_id"])]
        if r["phase"] == "1":
            assert r["dataset"] != "attention_check"
            a["nH"] += 1; a["sH"] += acc; a["a1"] += qa
        elif r["answer_type"] == "user-AI":
            a["nHA"] += 1; a["sHA"] += acc; a["a2"] += qa
            pairs.setdefault((r["worker_id"], r["question_id"]), {})["final"] = acc
        else:
            pairs.setdefault((r["worker_id"], r["question_id"]), {})["init"] = acc

def logit(p): return math.log(p/(1-p))
def cai(qha, qh, qa): m = max(qh, qa); return (qha-m)/m
ok = True
for (mo, co), a in sorted(agg.items()):
    qh, qha = a["sH"]/a["nH"], a["sHA"]/a["nHA"]
    qa1, qa2 = a["a1"]/a["nH"], a["a2"]/a["nHA"]
    qh_adj = 1/(1+math.exp(-(logit(qh)-logit(qa1)+logit(qa2))))
    mine = dict(QH=qh, QHA=qha, QA_raw=qa_raw[mo], CAI_raw=cai(qha, qh, qa_raw[mo]),
                QA_phase2_items=qa2, QH_adj=qh_adj, CAI_adj=cai(qha, qh_adj, qa2),
                nH=a["nH"], nHA=a["nHA"], n_workers=len(a["workers"]))
    theirs = res["cells"][f"model={mo}|condition={co}"]
    checks = [("QH", mine["QH"], theirs["QH"]), ("QHA", mine["QHA"], theirs["QHA"]),
              ("nH", mine["nH"], theirs["nH"]), ("nHA", mine["nHA"], theirs["nHA"]),
              ("n_workers", mine["n_workers"], theirs["n_workers"])]
    for k in ["QA_raw", "CAI_raw", "QA_phase2_items", "QH_adj", "CAI_adj"]:
        checks.append((k, mine[k], theirs["free_text"][k]))
    for k, x, y in checks:
        good = abs(x-y) < 1e-9; ok &= good
        print(f"{mo} {co} {k}: verify={x:.6f} json={y:.6f} {'OK' if good else 'MISMATCH'}")

p = [v for v in pairs.values() if "init" in v and "final" in v]
corr = [v for v in p if v["init"] == 0]; spoil = [v for v in p if v["init"] == 1]
dep = res["dependence"]["overall_answer_first"]
for k, x, y in [("n_pairs", len(p), dep["n_pairs"]),
                ("correction", sum(v["final"] for v in corr)/len(corr), dep["correction_rate"]),
                ("spoiling", sum(1-v["final"] for v in spoil)/len(spoil), dep["spoiling_rate"])]:
    good = abs(x-y) < 1e-9; ok &= good
    print(f"dependence {k}: verify={x:.6f} json={y:.6f} {'OK' if good else 'MISMATCH'}")
print("ALL OK" if ok else "FAILURES PRESENT")
raise SystemExit(0 if ok else 1)
```

## Apéndice B. `rani_hcdr.py` (íntegro)

```python
#!/usr/bin/env python3
"""
Validación HCDR sobre Rani et al. (CHI 2026), datos públicos MIT.
Repo: https://github.com/mitmedialab/newsapp  (commit fijado abajo)
Archivo: data/processed/processed_item_level_data.csv

Método (resumen; detalle en rani-resultados.md):
- Muestra primaria = protocolo del análisis principal del repo
  (analysis/stats/analysis_persuasive.R): condition == "Persuasive",
  seen == False, participantes con las 9 celdas semana(0,2,4) x fase
  (before,with,after) presentes tras excluir seen.
- Sensibilidades: Persuasive sin exigir completitud; Persuasive con seen
  incluido; condición "Critical Thinking" con el mismo protocolo
  (segundo brazo con IA, NO es control sin IA).
- Q_H(t): accuracy autónoma (before y after por separado y combinada).
- HCDR: pendiente de Q_H sobre semanas (por semana) + cambio de nivel
  semana 4 - semana 0. Pendientes por participante (OLS sobre sus medias
  semanales, >=3 puntos) y LPM item-level con efectos fijos de participante
  (within-demeaning; equivalente a dummies), SE cluster-robustos por
  participante (CR1, t con G-1 gl). statsmodels no está instalado en el
  entorno; el estimador OLS-FE y el sandwich cluster se implementan en
  numpy (mismo estimador).
- Aumento (NO CAI* estricto, no hay benchmark IA-sola): with - before
  dentro de semana, mismos ítems.
- Bootstrap por participante (cluster bootstrap), semilla fija.

Uso: python3 rani_hcdr.py [--data ruta_local.csv] [--out rani_results.json]
Sin --data descarga el CSV del commit fijado.
"""
import argparse, hashlib, json, sys, urllib.request
import numpy as np
import pandas as pd
from scipy import stats

COMMIT = "cb94c8143038c7da071a125074c0027062e63a3f"
URL = (f"https://raw.githubusercontent.com/mitmedialab/newsapp/{COMMIT}/"
       "data/processed/processed_item_level_data.csv")
SEED = 20261228
B = 10000
WEEKS = [0, 2, 4]
PHASES = ["before", "with", "after"]


# ---------------------------------------------------------------- FE-LPM ----
def fe_ols(df, y, Xcols, cluster="participant_id"):
    """OLS con FE de participante por demeaning; SE cluster CR1 por participante.
    Devuelve dict coef -> {est, se_cluster, ci95, p} y metadatos."""
    d = df[[y, cluster] + Xcols].copy()
    g = d.groupby(cluster)
    yd = (d[y] - g[y].transform("mean")).to_numpy(float)
    Xd = np.column_stack([(d[c] - g[c].transform("mean")).to_numpy(float)
                          for c in Xcols])
    XtX_inv = np.linalg.pinv(Xd.T @ Xd)
    beta = XtX_inv @ (Xd.T @ yd)
    resid = yd - Xd @ beta
    clusters = d[cluster].to_numpy()
    uniq = np.unique(clusters)
    meat = np.zeros((len(Xcols), len(Xcols)))
    for u in uniq:
        m = clusters == u
        s = Xd[m].T @ resid[m]
        meat += np.outer(s, s)
    G, N = len(uniq), len(d)
    K = len(Xcols) + G  # K incluye los FE
    cr1 = (G / (G - 1)) * ((N - 1) / max(N - K, 1))
    V = cr1 * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.diag(V))
    tcrit = stats.t.ppf(0.975, G - 1)
    out = {}
    for i, c in enumerate(Xcols):
        t = beta[i] / se[i] if se[i] > 0 else np.nan
        out[c] = {"est": float(beta[i]), "se_cluster": float(se[i]),
                  "ci95": [float(beta[i] - tcrit * se[i]),
                           float(beta[i] + tcrit * se[i])],
                  "p": float(2 * stats.t.sf(abs(t), G - 1))}
    return {"coef": out, "n_items": int(N), "n_participants": int(G),
            "_beta": beta, "_V": V, "_cols": Xcols}


def contrast(fit, weights):
    """Contraste lineal de coeficientes FE con SE cluster."""
    w = np.array([weights.get(c, 0.0) for c in fit["_cols"]])
    est = float(w @ fit["_beta"])
    se = float(np.sqrt(w @ fit["_V"] @ w))
    G = fit["n_participants"]
    tcrit = stats.t.ppf(0.975, G - 1)
    return {"est": est, "se_cluster": se,
            "ci95": [est - tcrit * se, est + tcrit * se],
            "p": float(2 * stats.t.sf(abs(est / se), G - 1))}


def strip(fit):
    return {k: v for k, v in fit.items() if not k.startswith("_")}


# ------------------------------------------------------------- bootstrap ----
def boot_participant_stats(values, rng):
    """Media de una estadística por participante: CI t y bootstrap percentil."""
    v = np.asarray(values, float)
    v = v[~np.isnan(v)]
    n = len(v)
    idx = rng.integers(0, n, size=(B, n))
    means = v[idx].mean(axis=1)
    se = v.std(ddof=1) / np.sqrt(n)
    tcrit = stats.t.ppf(0.975, n - 1)
    return {"n_participants": int(n), "mean": float(v.mean()),
            "sd": float(v.std(ddof=1)), "median": float(np.median(v)),
            "q1": float(np.percentile(v, 25)), "q3": float(np.percentile(v, 75)),
            "share_negative": float((v < 0).mean()),
            "ci95_t": [float(v.mean() - tcrit * se), float(v.mean() + tcrit * se)],
            "ci95_boot": [float(np.percentile(means, 2.5)),
                          float(np.percentile(means, 97.5))],
            "p_t": float(stats.ttest_1samp(v, 0).pvalue)}


def boot_fe(df, y, Xcols, target, rng):
    """Cluster bootstrap (participantes) del coeficiente `target` del FE-LPM.

    Vectorizado: el demeaning dentro de cada réplica coincide con el del
    participante original, así que cada réplica es OLS ponderado con pesos
    = nº de veces que se sortea cada participante, sobre datos ya
    demeaned. Equivalente exacto a reestimar con clusters renombrados."""
    d = df[[y, "participant_id"] + Xcols].copy()
    g = d.groupby("participant_id")
    yd = (d[y] - g[y].transform("mean")).to_numpy(float)
    Xd = np.column_stack([(d[c] - g[c].transform("mean")).to_numpy(float)
                          for c in Xcols])
    codes, uniq = pd.factorize(d["participant_id"])
    G, K = len(uniq), len(Xcols)
    XtX = np.zeros((G, K, K)); Xty = np.zeros((G, K))
    for i in range(G):
        m = codes == i
        XtX[i] = Xd[m].T @ Xd[m]
        Xty[i] = Xd[m].T @ yd[m]
    draws = rng.integers(0, G, size=(B, G))
    W = np.zeros((B, G))
    for b in range(B):
        W[b] = np.bincount(draws[b], minlength=G)
    A = np.einsum("bg,gij->bij", W, XtX)
    rhs = np.einsum("bg,gi->bi", W, Xty)
    betas = np.linalg.solve(A, rhs[..., None])[..., 0]
    ests = betas[:, Xcols.index(target)]
    return {"B_ok": int(len(ests)),
            "ci95_boot": [float(np.percentile(ests, 2.5)),
                          float(np.percentile(ests, 97.5))],
            "se_boot": float(ests.std(ddof=1))}


# ------------------------------------------------------------------ main ----
def participant_week_means(df, phases):
    """Media semanal por participante sobre las fases dadas (ítems pooled)."""
    d = df[df.time_point.isin(phases)]
    return (d.groupby(["participant_id", "week"])["accuracy"].mean()
             .unstack("week"))


def slopes_and_levels(df, phases, rng):
    """Pendiente OLS por participante (>=3 puntos semanales) y nivel w4-w0."""
    m = participant_week_means(df, phases)
    slopes, levels = [], []
    for _, row in m.iterrows():
        pts = [(w, row[w]) for w in WEEKS if w in row and not np.isnan(row[w])]
        if len(pts) >= 3:
            x = np.array([p[0] for p in pts], float)
            yy = np.array([p[1] for p in pts], float)
            slopes.append(np.polyfit(x, yy, 1)[0])
        if 0 in row and 4 in row and not (np.isnan(row[0]) or np.isnan(row[4])):
            levels.append(row[4] - row[0])
    return {"slope_per_week": boot_participant_stats(slopes, rng),
            "level_w4_minus_w0": boot_participant_stats(levels, rng)}


def analyse_sample(df, label, rng, do_boot_fe=False):
    d = df.copy()
    d["week_c"] = d["week"].astype(float)
    d["is_after"] = (d.time_point == "after").astype(float)
    d["is_with"] = (d.time_point == "with").astype(float)
    d["week_x_after"] = d.week_c * d.is_after
    for w in (2, 4):
        d[f"week{w}"] = (d.week == w).astype(float)
    res = {"label": label, "n_participants": int(d.participant_id.nunique()),
           "n_items": int(len(d))}

    # Conteos y accuracy semana x fase
    cells = {}
    for w in WEEKS:
        for ph in PHASES:
            s = d[(d.week == w) & (d.time_point == ph)]
            pm = s.groupby("participant_id")["accuracy"].mean()
            cells[f"week{w}_{ph}"] = {
                "n_participants": int(s.participant_id.nunique()),
                "n_sessions": int(s.participant_id.nunique()),  # 1 sesión/semana
                "n_items": int(len(s)),
                "n_unique_imageids": int(s.imageid.nunique()),
                "items_per_participant_mean": float(
                    s.groupby("participant_id").size().mean()) if len(s) else None,
                "accuracy_item_mean": float(s.accuracy.mean()) if len(s) else None,
                "accuracy_participant_mean": float(pm.mean()) if len(pm) else None}
    res["cells_week_x_phase"] = cells

    # Q_H(t) y aumento descriptivos (medias de ítems)
    res["Q_H"] = {ph: {str(w): cells[f"week{w}_{ph}"]["accuracy_item_mean"]
                       for w in WEEKS} for ph in ("before", "after")}
    auto = d[d.time_point.isin(["before", "after"])]
    res["Q_H"]["combined"] = {str(w): float(
        auto[auto.week == w].accuracy.mean()) for w in WEEKS}
    res["augmentation_descriptive_pp"] = {
        str(w): 100 * (cells[f"week{w}_with"]["accuracy_item_mean"]
                       - cells[f"week{w}_before"]["accuracy_item_mean"])
        for w in WEEKS}

    # Pendientes por participante
    res["per_participant"] = {
        "before": slopes_and_levels(d, ["before"], rng),
        "after": slopes_and_levels(d, ["after"], rng),
        "combined_autonomous": slopes_and_levels(d, ["before", "after"], rng)}

    # FE-LPM
    before = d[d.time_point == "before"]
    after = d[d.time_point == "after"]
    fe = {}
    fe["before_slope"] = strip(fe_ols(before, "accuracy", ["week_c"]))
    fe["after_slope"] = strip(fe_ols(after, "accuracy", ["week_c"]))
    fe["combined_slope_phase_adj"] = strip(
        fe_ols(auto, "accuracy", ["week_c", "is_after"]))
    fe["combined_slope_x_phase"] = strip(
        fe_ols(auto, "accuracy", ["week_c", "is_after", "week_x_after"]))
    fe["after_levels"] = strip(fe_ols(after, "accuracy", ["week2", "week4"]))
    fe["before_levels"] = strip(fe_ols(before, "accuracy", ["week2", "week4"]))
    fe["combined_levels_phase_adj"] = strip(
        fe_ols(auto, "accuracy", ["week2", "week4", "is_after"]))
    # Aumento y after-before por semana: FE con interacciones fase x semana
    dd = d.copy()
    cols = []
    for ph in ("with", "after"):
        for w in WEEKS:
            c = f"{ph}_w{w}"
            dd[c] = ((dd.time_point == ph) & (dd.week == w)).astype(float)
            cols.append(c)
    for w in (2, 4):
        dd[f"wk{w}"] = (dd.week == w).astype(float)
        cols.append(f"wk{w}")
    fit_all = fe_ols(dd, "accuracy", cols)
    fe["augmentation_by_week"] = {
        str(w): contrast(fit_all, {f"with_w{w}": 1.0}) for w in WEEKS}
    fe["augmentation_pooled_avg_weeks"] = contrast(
        fit_all, {f"with_w{w}": 1 / 3 for w in WEEKS})
    fe["after_minus_before_by_week"] = {
        str(w): contrast(fit_all, {f"after_w{w}": 1.0}) for w in WEEKS}
    fe["after_minus_before_pooled"] = contrast(
        fit_all, {f"after_w{w}": 1 / 3 for w in WEEKS})
    res["fe_lpm"] = fe

    if do_boot_fe:
        res["fe_bootstrap"] = {
            "after_slope": boot_fe(after, "accuracy", ["week_c"], "week_c", rng),
            "combined_slope": boot_fe(auto, "accuracy",
                                      ["week_c", "is_after"], "week_c", rng)}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--out", default="rani_results.json")
    args = ap.parse_args()

    if args.data:
        raw = open(args.data, "rb").read()
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=120).read()
    sha = hashlib.sha256(raw).hexdigest()
    from io import BytesIO
    df = pd.read_csv(BytesIO(raw))
    rng = np.random.default_rng(SEED)

    out = {"source": {"repo": "https://github.com/mitmedialab/newsapp",
                      "commit": COMMIT, "file": "data/processed/processed_item_level_data.csv",
                      "license": "MIT (LICENSE en el repo, verificado)",
                      "sha256_csv": sha, "bytes": len(raw)},
           "seed": SEED, "bootstrap_B": B,
           "columns": list(df.columns),
           "raw_shape": list(df.shape),
           "conditions": {c: {"n_participants": int(g.participant_id.nunique()),
                              "n_items": int(len(g))}
                          for c, g in df.groupby("condition")},
           "weeks": sorted(df.week.unique().tolist()),
           "phases": sorted(df.time_point.unique().tolist())}

    def primary(cond):
        d = df[(df.condition == cond) & (df.seen == False)]  # noqa: E712
        cells = (d.drop_duplicates(["participant_id", "week", "time_point"])
                   .groupby("participant_id").size())
        complete = cells[cells == 9].index
        return d[d.participant_id.isin(complete)]

    samples = {
        "primary_persuasive": primary("Persuasive"),
        "persuasive_unseen_all": df[(df.condition == "Persuasive") & (df.seen == False)],  # noqa
        "persuasive_all_rows": df[df.condition == "Persuasive"],
        "primary_critical_thinking": primary("Critical Thinking"),
        "critical_thinking_unseen_all": df[(df.condition == "Critical Thinking") & (df.seen == False)],  # noqa
    }
    out["samples"] = {}
    for name, s in samples.items():
        out["samples"][name] = analyse_sample(
            s, name, rng, do_boot_fe=(name == "primary_persuasive"))

    # ---- Diferencia de pendientes Persuasive vs Critical Thinking (mismos
    # pools de ítems; ambos brazos con IA: controla dificultad de pool solo
    # bajo supuesto de efectos de pool comunes, no es control sin IA) ----
    both = pd.concat([samples["primary_persuasive"],
                      samples["primary_critical_thinking"]], ignore_index=True)
    both["week_c"] = both.week.astype(float)
    both["is_after"] = (both.time_point == "after").astype(float)
    both["pers"] = (both.condition == "Persuasive").astype(float)
    both["week_x_pers"] = both.week_c * both.pers
    auto = both[both.time_point.isin(["before", "after"])]
    aft = both[both.time_point == "after"]
    out["did_persuasive_vs_critical"] = {
        "combined_autonomous_slope_diff": strip(fe_ols(
            auto, "accuracy", ["week_c", "is_after", "week_x_pers"])),
        "after_only_slope_diff": strip(fe_ols(
            aft, "accuracy", ["week_c", "week_x_pers"])),
        "note": "week_x_pers = pendiente Persuasive menos Critical Thinking; "
                "ambos brazos recibieron IA (distinto prompt), no hay brazo sin IA."}

    # ---- Ítems: pools, solape, dispersión de dificultad, balance ----
    item_info = {}
    pools = {}
    for w in WEEKS:
        for ph in PHASES:
            s = df[(df.week == w) & (df.time_point == ph)]
            pools[(w, ph)] = set(s.imageid.unique())
            it = s.groupby("imageid").agg(n=("accuracy", "size"),
                                          acc=("accuracy", "mean"),
                                          gt=("ground_truth", "first"))
            item_info[f"week{w}_{ph}"] = {
                "imageids": sorted(int(i) for i in pools[(w, ph)]),
                "n_items_pool": int(len(it)),
                "exposures_per_item_min": int(it.n.min()),
                "exposures_per_item_max": int(it.n.max()),
                "item_accuracy_mean": float(it.acc.mean()),
                "item_accuracy_sd": float(it.acc.std(ddof=1)),
                "item_accuracy_min": float(it.acc.min()),
                "item_accuracy_max": float(it.acc.max()),
                "share_real_items": float((it["gt"] == "real").mean())}
    overlaps = {}
    keys = list(pools)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            ov = len(pools[a] & pools[b])
            if ov:
                overlaps[f"{a}__{b}"] = ov
    out["items"] = {"pools": item_info, "nonzero_pool_overlaps": overlaps,
                    "note": "before y with comparten ítems dentro de semana; "
                            "after usa ítems nuevos; ningún ítem se repite "
                            "entre semanas (sin ítems ancla)."}

    # ---- Split por verdad terreno (muestra primaria Persuasive) ----
    prim = samples["primary_persuasive"].copy()
    prim["week_c"] = prim.week.astype(float)
    truth = {}
    for gt in ("fake", "real"):
        a = prim[(prim.time_point == "after") & (prim.ground_truth == gt)]
        b = prim[(prim.time_point == "before") & (prim.ground_truth == gt)]
        truth[gt] = {
            "after_slope_fe": strip(fe_ols(a, "accuracy", ["week_c"])),
            "before_slope_fe": strip(fe_ols(b, "accuracy", ["week_c"])),
            "after_accuracy_by_week": {str(w): float(
                a[a.week == w].accuracy.mean()) for w in WEEKS},
            "before_accuracy_by_week": {str(w): float(
                b[b.week == w].accuracy.mean()) for w in WEEKS},
            "n_items_after": int(len(a))}
    out["truth_split_primary_persuasive"] = truth

    # ---- Cross-check con el paper (+21% / -15.3%) y salidas del repo ----
    p = out["samples"]["primary_persuasive"]
    aug_pp = 100 * p["fe_lpm"]["augmentation_pooled_avg_weeks"]["est"]
    before_pooled = float(prim[prim.time_point == "before"].accuracy.mean())
    after_w0 = p["Q_H"]["after"]["0"]
    level_pp = 100 * p["fe_lpm"]["after_levels"]["coef"]["week4"]["est"]
    out["cross_check_paper"] = {
        "paper_reported": {"augmentation": "+21% average",
                           "autonomous_decline_w4_vs_w0": "-15.3%"},
        "repo_output_files": {
            "planned_contrasts_with_minus_before_pp_by_week":
                {"0": 22.449, "2": 15.306, "4": 26.087},
            "after_only_level_w4_minus_w0_pp": -15.324,
            "source": "analysis/stats/final_persuasive_outputs_R/ (HC2)"},
        "computed_primary": {
            "augmentation_pooled_pp": aug_pp,
            "augmentation_relative_pct_vs_before": 100 * (aug_pp / 100) / before_pooled,
            "before_accuracy_pooled": before_pooled,
            "after_level_w4_minus_w0_pp_fe": level_pp,
            "after_level_relative_pct_vs_week0": level_pp / after_w0,
            "after_accuracy_week0": after_w0,
            "after_accuracy_week4": p["Q_H"]["after"]["4"]},
        "interpretation": "Ambos números del paper son puntos porcentuales "
                          "(pp) de accuracy, no cambios relativos: el aumento "
                          "medio FE with-before promediado entre semanas "
                          "≈ +21 pp y el nivel after semana4-semana0 FE "
                          "= -15.3 pp. En términos relativos serían "
                          "≈ +28% y ≈ -20% respectivamente."}

    with open(args.out, "w") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"OK -> {args.out}  sha256={sha[:16]}...  filas={len(df)}")
    pp = out["samples"]["primary_persuasive"]
    print("Primaria Persuasive: n_part =", pp["n_participants"],
          " n_items =", pp["n_items"])
    for ph in ("before", "after", "combined_autonomous"):
        s = pp["per_participant"][ph]["slope_per_week"]
        print(f"  pendiente/part {ph}: {100*s['mean']:+.2f} pp/sem "
              f"IC95 boot [{100*s['ci95_boot'][0]:+.2f},{100*s['ci95_boot'][1]:+.2f}]")
    print("  aumento pooled FE pp:", round(aug_pp, 2),
          " nivel after w4-w0 pp:", round(level_pp, 2))


if __name__ == "__main__":
    main()
```
