"""측정된 해부학적 yaw에서 중복 없이 프레임을 고른다."""
import argparse
import csv
import json
import math
from pathlib import Path

def distance(a, b):
    return abs((a - b + 180) % 360 - 180)

def load_cameras(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as src:
        frames = []
        for row in csv.DictReader(src):
            entry = {k: float(row[k]) for k in ("yaw", "pitch", "roll")}
            entry.update(frame=int(row["frame"]), quality=float(row.get("quality") or 1))
            if entry["frame"] < 0 or not all(math.isfinite(v) for v in entry.values()) or not 0 <= entry["quality"] <= 1:
                raise ValueError("프레임의 각도 또는 품질 값이 잘못되었습니다")
            frames.append(entry)
    if len({r["frame"] for r in frames}) != len(frames):
        raise ValueError("프레임 번호 중복")
    return frames

def select(frames, step, tolerance):
    if step <= 0 or 360 % step or not 0 <= tolerance <= step / 2:
        raise ValueError("step은 360의 약수이며 허용 오차는 step의 절반 이하여야 합니다")
    used = set()
    out = []
    for target in range(0, 360, step):
        options = [r for r in frames if r["frame"] not in used and r["quality"] > 0 and distance(r["yaw"], target) <= tolerance]
        if not options:
            out.append({"target": target, "frame": None})
            continue
        best = min(options, key=lambda r: (distance(r["yaw"], target) + abs(r["pitch"]) * .2 + abs(r["roll"]) * .15 + (1-r["quality"]) * 2, r["frame"]))
        used.add(best["frame"])
        out.append({"target": target, **best, "yaw_error": distance(target, best["yaw"])})
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cameras", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--step", type=int, default=15)
    ap.add_argument("--tolerance", type=float, default=7.5)
    opt = ap.parse_args()
    opt.out.write_text(json.dumps(select(load_cameras(opt.cameras), opt.step, opt.tolerance), ensure_ascii=False, indent=2), encoding="utf-8")

