# Character Reconstruction Skills

캐릭터의 원본 사진에서 카메라가 실제로 관찰한 각도를 찾아, Blender의 고정 메시와 렌더를 원본과 같은 좌표에서 비교하는 스킬 모음이다. 얼굴 정체성, 신체 바인딩, 모발의 정적 형태와 동적 거동을 각각 검토한다.

| 스킬 | 입력 | 결과 |
|---|---|---|
| [identity-orbit-capture](skills/identity-orbit-capture/SKILL.md) | 원본 사진, 회전 영상, 측정 카메라 | 원본 보존 규약과 실제 정면·좌우 프레임 |
| [multiview-head-reconstruction](skills/multiview-head-reconstruction/SKILL.md) | 여러 시점, 보정 카메라, 메시·UV, 깊이 후보 | 클레이 검증, 깊이 교차검증, 가시성 기반 고정 UV |
| [body-weights-and-motion](skills/body-weights-and-motion/SKILL.md) | 베이스 메시와 리그, 같은 테이크의 영상·모캡 | 정규화된 웨이트 검사와 동작 비교 규약 |
| [reference-hair-groom](skills/reference-hair-groom/SKILL.md) | 무모발·유모발 궤도와 두피 | 프레임 매칭, 가이드 설계와 동적 충돌 검수 규약 |

## 설치

Python 3.11 이상을 사용한다. 저장소를 복제하고 원하는 프로젝트의 `.agents/skills/` 아래로 `skills/`의 네 하위 디렉터리를 복사한다. 기존 이름과 충돌하면 먼저 버전을 비교한다. Codex의 새 대화에서 `$multiview-head-reconstruction`처럼 이름으로 호출한다. 설치 버전은 Git 태그 또는 커밋으로 고정한다.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

Blender 전용 검사는 설치된 Blender에서 실행한다. 작은 합성 리그를 만들어 정상·오류 케이스를 확인할 수 있다.

```sh
blender --background --factory-startup --python-exit-code 1 --python tests/blender_weight_cases.py
```

## 결과로부터 스킬 업데이트하기

1. 프로젝트의 비공개 원장에 원본 해시, 제약, 후보 버전, 파라미터 변화, 고정 카메라와 미사용 검증 뷰, 부위별 이전/이후 결과를 기록한다. 검수자는 승인한 부위·동작·버전을 특정한다.
2. `tools/record_outcome.py`로 비공개 폴더에 결과를 기록한다. 상태는 proposed, measured, accepted다. accepted에는 명시적 사용자 인용, 승인 범위와 해당 산출물의 SHA-256이 필요하다. 기록은 건별 JSON이며 기존 항목을 덮어쓰지 않는다. 기록 도구는 작성자가 실제 승인 메시지를 확인했는지 자동 판정할 수 없다.
3. 승인된 결과에서 다른 캐릭터에도 시험할 수 있는 조건을 추출한다. 변경할 스킬의 범위, 전제, 실패 징후, 검증 방법과 회귀 사례를 적고 합성 입력으로 재현한다. 메인 세션의 진행 보고와 렌더 수치는 사용자 승인으로 취급하지 않는다.
4. 공개 변경에는 일반화한 방법과 제작자가 권리를 가진 합성 테스트만 포함한다. 원본 인물 이미지, 비공개 에셋, 계정·요청 식별자와 비밀은 프로젝트에 남긴다. CHANGELOG에 변경 범위와 검증 수준을 적고 새 Git 태그를 만든다.

## 적용 범위

0.2.0에는 실행 가능한 프레임 선별, 카메라 궤도 매칭, 깊이 비교, 고정 메시의 특징점 적합, CPU UV 투영, Blender 본 웨이트 검사가 있다. 서비스에서의 원본 영상·3D 생성과 Blender 동역학 적용은 각 스킬의 제작 지침을 따른다. 모발 그룸은 후속 제작용 절차이며 완성된 동적 캐릭터의 승인 사례는 아직 수록하지 않았다. 외부 모델·서비스·캐릭터 자산의 사용 조건은 각 배포처에 따른다. 직접 작성한 스킬 문서와 코드는 [MIT 라이선스](LICENSE)로 배포한다.

