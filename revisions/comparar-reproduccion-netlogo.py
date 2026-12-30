#!/usr/bin/env python3
"""Compara dos CSV de BehaviorSpace (experimento tabla1) celda a celda.

Uso:
    python3 comparar-reproduccion-netlogo.py referencia.csv tu-corrida.csv [--tol 0.01]

Agrupa por (regime, q-a-nominal), promedia las metricas numericas sobre las
semillas y marca PASS/FAIL segun la tolerancia. Sin dependencias externas.
"""
import argparse
import csv
import collections
import sys

METRICS = ["q-h-eval", "q-a-eval", "q-ha-eval", "cai-star", "cai-star-net",
           "delta-h", "use-rate", "acceptance-rate", "error-acceptance",
           "hcdr-slope", "delta-q-h", "retained"]


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    header_at = next((i for i, r in enumerate(rows)
                      if r and r[0].strip() == "[run number]"), None)
    if header_at is None:
        sys.exit(f"{path}: no encontre la cabecera de BehaviorSpace ([run number])")
    header = rows[header_at]
    data = [dict(zip(header, r)) for r in rows[header_at + 1:] if r]
    groups = collections.defaultdict(list)
    for d in data:
        groups[(d["regime"], d["q-a-nominal"])].append(d)
    means = {}
    for key, ds in groups.items():
        means[key] = {m: sum(float(d[m]) for d in ds) / len(ds) for m in METRICS}
        means[key]["_n"] = len(ds)
    return means


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("referencia")
    ap.add_argument("corrida")
    ap.add_argument("--tol", type=float, default=0.01)
    args = ap.parse_args()

    ref, run = load(args.referencia), load(args.corrida)
    failures = 0
    print(f"{'regime':<18} {'Q_A':<5} {'n':<4} {'max|dif|':<10} veredicto")
    for key in sorted(set(ref) | set(run)):
        if key not in ref or key not in run:
            print(f"{key[0]:<18} {key[1]:<5} celda ausente en un archivo  FAIL")
            failures += 1
            continue
        diffs = {m: abs(ref[key][m] - run[key][m]) for m in METRICS}
        worst = max(diffs, key=diffs.get)
        ok = diffs[worst] <= args.tol
        failures += 0 if ok else 1
        print(f"{key[0]:<18} {key[1]:<5} {run[key]['_n']:<4} "
              f"{diffs[worst]:<10.4f} {'PASS' if ok else 'FAIL'}"
              + ("" if ok else f"  (peor metrica: {worst}, "
                 f"ref {ref[key][worst]:+.4f} vs corrida {run[key][worst]:+.4f})"))
    print(f"\n{'REPRODUCE' if failures == 0 else 'NO REPRODUCE'} "
          f"dentro de +-{args.tol} ({failures} celdas fuera)")
    sys.exit(0 if failures == 0 else 1)


if __name__ == "__main__":
    main()
