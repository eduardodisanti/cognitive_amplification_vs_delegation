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
