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
