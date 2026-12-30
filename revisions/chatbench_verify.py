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
