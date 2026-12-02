"""여러 시점에서 같은 해부학적 점을 관측해 하나의 고정 변위장을 추정한다."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.distance import cdist

def projection(view):
    k = np.asarray(view["K"], float)
    r = np.asarray(view["R"], float)
    t = np.asarray(view["t"], float).reshape(3)
    if k.shape != (3, 3) or not np.allclose(k[2], [0, 0, 1]) or min(k[0,0], k[1,1]) <= 0:
        raise ValueError("카메라 내부 변수를 확인하세요")
    if r.shape != (3, 3) or not np.allclose(r @ r.T, np.eye(3), atol=1e-4) or np.linalg.det(r) < 0:
        raise ValueError("월드 좌표에서 카메라로의 회전을 확인하세요")
    return k @ np.column_stack((r, t))

def residual(point, cameras, xy):
    q = cameras @ np.r_[point, 1.]
    if (q[:, 2] <= 0).any():
        raise ValueError("기준점이 카메라 뒤에 있습니다")
    return q[:, :2] / q[:, 2, None] - xy

def kernel(x, centers, radius):
    d = np.minimum(cdist(x, centers) / radius, 1.)
    return (1. - d)**4 * (4*d + 1.)

def fit(vertices, views, landmarks, radius, limit, pins=()):
    vertices = np.asarray(vertices, float)
    if vertices.ndim != 2 or vertices.shape[1] != 3 or not np.isfinite(vertices).all():
        raise ValueError("N×3 정점 배열이 필요합니다")
    if not np.isfinite([limit, radius]).all() or not 0 < limit < radius:
        raise ValueError("양의 최대 변위는 영향 반경보다 작아야 합니다")
    cameras = np.stack([projection(view) for view in views])
    if not np.isfinite(cameras).all():
        raise ValueError("유효한 카메라를 지정하세요")
    samples = []
    for point in landmarks:
        idx = int(point["vertex"])
        if not 0 <= idx < len(vertices):
            raise IndexError(idx)
        ids = np.asarray([int(x["view"]) for x in point["observations"]], int)
        if len(ids) != len(set(ids)) or np.any((ids < 0) | (ids >= len(views))):
            raise ValueError("관측 카메라 인덱스를 확인하세요")
        xy = np.asarray([x["xy"] for x in point["observations"]], float)
        if xy.shape != (len(ids),2) or not np.isfinite(xy).all():
            raise ValueError("원본 픽셀 좌표가 필요합니다")
        train = np.array([not views[i].get("held_out", False) for i in ids], bool)
        if train.sum() < 2:
            raise ValueError("서로 다른 두 학습 카메라가 필요합니다")
        original = vertices[idx]
        def loss(delta):
            return residual(original+delta, cameras[ids[train]], xy[train]).ravel()
        solve = least_squares(loss, np.zeros(3), bounds=(-limit,limit), loss="soft_l1", f_scale=2.)
        if not solve.success or np.linalg.cond(solve.jac) > 200:
            raise ValueError("안정적인 삼각측량에 필요한 시차가 부족합니다")
        samples.append((idx, solve.x, ids, xy, train))
    if not samples or len(samples)+len(pins) > 512:
        raise ValueError("지지점과 고정점을 합쳐 512개 이하로 지정하세요")
    ids = [r[0] for r in samples] + [int(i) for i in pins]
    if min(ids) < 0 or max(ids) >= len(vertices):
        raise IndexError("고정점 인덱스")
    centers = vertices[ids]
    if len(np.unique(centers,axis=0)) != len(ids):
        raise ValueError("같은 위치의 중복 제약을 통합하세요")
    targets = np.zeros_like(centers)
    targets[:len(samples)] = [r[1] for r in samples]
    gram = kernel(centers,centers,radius)
    gram[np.arange(len(samples)),np.arange(len(samples))] += .003
    coef = np.linalg.solve(gram, targets)
    final = vertices.copy()
    for start in range(0, len(final), 4096):
        chunk = final[start:start+4096]
        move = kernel(chunk, centers, radius) @ coef
        move *= np.minimum(1,limit/np.maximum(np.linalg.norm(move,axis=1,keepdims=True),1e-15))
        chunk += move
    records = []
    for idx, _, ids, xy, train in samples:
        before = np.linalg.norm(residual(vertices[idx], cameras[ids], xy),axis=1)
        after = np.linalg.norm(residual(final[idx], cameras[ids], xy),axis=1)
        for camera, training, e0, e1 in zip(ids,train,before,after):
            records.append({"vertex":idx, "view":int(camera), "held_out":not training,
                            "before_px":float(e0), "after_px":float(e1)})
    return final, records

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mesh", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--radius", type=float, required=True)
    parser.add_argument("--limit", type=float, required=True)
    opt = parser.parse_args()
    if opt.output.resolve()==opt.mesh.resolve() or opt.output.suffix!=".npz":
        raise ValueError("새 NPZ 경로를 지정하세요")
    inputs = json.loads(opt.manifest.read_text(encoding="utf-8-sig"))
    with np.load(opt.mesh,allow_pickle=False) as archive:
        data = {key:archive[key] for key in archive.files}
    data["vertices"], report = fit(data["vertices"], inputs["views"], inputs["landmarks"],
                                  opt.radius,opt.limit,inputs.get("pins",[]))
    np.savez_compressed(opt.output, **data)
    opt.output.with_suffix(".residuals.json").write_text(json.dumps(report, indent=2),encoding="utf-8")

