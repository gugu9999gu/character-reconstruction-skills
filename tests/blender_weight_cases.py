"""임시 Blender 씬에서 본 그룹과 비변형 마스크의 구분을 검증한다."""
import importlib.util
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("audit_weights",root/"skills/body-weights-and-motion/scripts/audit_weights.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
bpy.ops.object.armature_add()
rig=bpy.context.object
bone=rig.data.bones[0].name
bpy.ops.mesh.primitive_plane_add()
body=bpy.context.object
mod=body.modifiers.new("Skin","ARMATURE")
mod.object=rig
weights=body.vertex_groups.new(name=bone)
ids=[v.index for v in body.data.vertices]
weights.add(ids,1.,"REPLACE")
body.vertex_groups.new(name="ClothPin").add(ids,.7,"REPLACE")
assert module.audit(body,.001,4)["ok"]
weights.remove([ids[0]])
weights.add([ids[1]],.6,"REPLACE")
out=module.audit(body,.001,4)
assert out["issues"]=={"unbound":1,"unnormalized":1,"over_limit":0}
print("Blender weight fixtures passed")

