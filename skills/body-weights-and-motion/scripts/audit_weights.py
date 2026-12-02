"""Blender에서 실제 Armature modifier의 변형 본 스킨 웨이트만 검사한다."""
import argparse
import json
import sys
from pathlib import Path
import bpy

def audit(ob, tolerance, max_influences):
    if ob.type != "MESH":
        raise ValueError("메시 오브젝트를 지정하세요")
    mods = [m for m in ob.modifiers if m.type == "ARMATURE" and m.object and m.show_viewport]
    if len(mods) != 1 or not mods[0].use_vertex_groups:
        raise ValueError("검사할 활성 버텍스 그룹 아마추어가 하나여야 합니다")
    bones = {b.name for b in mods[0].object.data.bones if b.use_deform}
    groups = {g.index for g in ob.vertex_groups if g.name in bones}
    counts = {"unbound":0, "unnormalized":0, "over_limit":0}
    examples = []
    for vert in ob.data.vertices:
        w = [g.weight for g in vert.groups if g.group in groups and g.weight > 1e-7]
        defects = []
        if not w:
            defects.append("unbound")
        elif abs(sum(w)-1) > tolerance:
            defects.append("unnormalized")
        if max_influences is not None and len(w) > max_influences:
            defects.append("over_limit")
        for label in defects:
            counts[label] += 1
        if defects and len(examples) < 30:
            examples.append({"vertex":vert.index, "sum":sum(w), "issues":defects})
    return {"vertices":len(ob.data.vertices), "deform_groups":len(groups), "issues":counts, "examples":examples, "ok":not any(counts.values())}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--object", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--tolerance", type=float, default=.001)
    ap.add_argument("--max-influences", type=int)
    opt = ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    if opt.tolerance < 0 or (opt.max_influences is not None and opt.max_influences < 1):
        raise ValueError("허용치 범위를 확인하세요")
    result = audit(bpy.data.objects[opt.object], opt.tolerance, opt.max_influences)
    opt.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if not result["ok"]:
        raise RuntimeError("변형 웨이트 결함이 발견되었습니다")

