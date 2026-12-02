"""공통 3차원 기준점으로 광축 깊이와 상대 역깊이를 검증한다."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np

def evaluate(rows, field, kind):
    if kind not in ("meters", "near"):
        raise ValueError("광축 미터 또는 가까울수록 큰 상대값을 지정하세요")
    x = np.asarray([float(r[field]) for r in rows])
    y = np.asarray([float(r["anchor"]) for r in rows])
    good = np.isfinite(x) & np.isfinite(y)
    if kind == "meters":
        good &= x > 0
        x = np.divide(1., x, out=np.zeros_like(x), where=good)
    train = good & np.asarray([r["split"] == "fit" for r in rows])
    test = good & np.asarray([r["split"] == "test" for r in rows])
    if train.sum() < 4 or test.sum() < 3 or np.ptp(x[train]) < 1e-9:
        raise ValueError("서로 다른 깊이와 독립 검증점이 필요합니다")
    design = np.c_[x[train], np.ones(train.sum())]
    weights = np.ones(train.sum())
    for _ in range(10):
        w = np.sqrt(weights)
        co = np.linalg.lstsq(design * w[:,None], y[train] * w, rcond=None)[0]
        residual = y[train] - design @ co
        sigma = max(1e-7, 1.4826 * np.median(abs(residual - np.median(residual))))
        weights = np.minimum(1, 1.5 * sigma / np.maximum(1e-9, abs(residual)))
    if co[0] <= 0:
        raise ValueError("광축 또는 깊이의 근거리 부호를 확인하세요")
    err = abs(x[test] * co[0] + co[1] - y[test])
    return {"fit": int(train.sum()), "held_out": int(test.sum()), "scale": float(co[0]), "offset": float(co[1]), "median_absolute": float(np.median(err)), "p95_absolute": float(np.percentile(err,95))}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("tracks", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--candidate", action="append", required=True, metavar="COLUMN:meters|near")
    opt = ap.parse_args()
    with opt.tracks.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    candidates = dict(spec.split(":",1) for spec in opt.candidate)
    opt.out.write_text(json.dumps({k:evaluate(rows,k,v) for k,v in candidates.items()}, indent=2), encoding="utf-8")

