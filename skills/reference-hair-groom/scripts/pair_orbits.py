"""독립 측정한 두 카메라 궤도에서 허용 범위 내 일대일 대응을 구한다."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment

def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as fh:
        return [(int(row["frame"]), *(float(row[k]) for k in ("yaw","pitch","roll"))) for row in csv.DictReader(fh)]

def pair(first, second, yaw=7.5, pitch=5.0, roll=4.0):
    limits = np.asarray([yaw, pitch, roll], dtype=float)
    if not np.isfinite(limits).all() or np.any(limits <= 0):
        raise ValueError("양의 각도 허용치를 입력하세요")
    for track in (first, second):
        if len({r[0] for r in track}) != len(track) or not np.isfinite(track).all():
            raise ValueError("중복 프레임 또는 유효하지 않은 카메라")
    if not first or not second:
        return [{"base_frame": row[0], "hair_frame": None} for row in first]
    a, b = np.asarray(first)[:, 1:], np.asarray(second)[:, 1:]
    d = abs((a[:, None] - b + 180) % 360 - 180)
    allowed = (d <= limits).all(axis=2)
    # Dummy columns represent unmatched frames. Maximize cardinality before minimizing angular residual.
    penalty = 4 * (len(first) + 1)
    cost = np.where(allowed, (d / limits).sum(axis=2), 2 * penalty)
    cost = np.c_[cost, np.full((len(first), len(first)), penalty)]
    idx, targets = linear_sum_assignment(cost)
    result = []
    for i, j in zip(idx, targets):
        item = {"base_frame": first[i][0], "hair_frame": None}
        if j < len(second):
            item.update(hair_frame=second[j][0], angular_error=d[i, j].tolist())
        result.append(item)
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("bald", "hair", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--yaw", type=float, default=7.5)
    parser.add_argument("--pitch", type=float, default=5)
    parser.add_argument("--roll", type=float, default=4)
    opt = parser.parse_args()
    opt.out.write_text(json.dumps(pair(read(opt.bald), read(opt.hair), opt.yaw, opt.pitch, opt.roll), indent=2), encoding="utf-8")

