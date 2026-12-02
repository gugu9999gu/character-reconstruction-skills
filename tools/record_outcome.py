"""프로젝트의 비공개 원장에 버전별 증거를 추가한다."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import re

def record(folder, entry_id, state, artifact, scope, evidence, quote=None):
    if state not in ("proposed","measured","accepted") or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,80}",entry_id):
        raise ValueError("결과 ID 또는 상태가 유효하지 않습니다")
    if not scope.strip() or not evidence.strip() or (state=="accepted" and not (quote or "").strip()):
        raise ValueError("범위, 검증 근거와 실제 승인 인용을 확인하세요")
    with artifact.open("rb") as fh:
        digest=hashlib.file_digest(fh,"sha256").hexdigest()
    item={"id":entry_id,"status":state,"utc":datetime.now(timezone.utc).isoformat(),"artifact_sha256":digest,"scope":scope,"evidence":evidence}
    if quote:
        item["user_quote"]=quote
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/(entry_id+".json")).open("x",encoding="utf-8") as fh:
        json.dump(item,fh,indent=2,ensure_ascii=False)
        fh.write("\n")
    return item

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder",type=Path)
    ap.add_argument("id")
    ap.add_argument("state",choices=("proposed","measured","accepted"))
    ap.add_argument("artifact",type=Path)
    ap.add_argument("--scope",required=True)
    ap.add_argument("--evidence",required=True)
    ap.add_argument("--quote")
    o=ap.parse_args()
    record(o.folder,o.id,o.state,o.artifact,o.scope,o.evidence,o.quote)

