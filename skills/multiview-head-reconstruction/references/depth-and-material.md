# 깊이 및 다중 시점 투영

Apple Depth Pro 2의 모델 문서에서 광축 깊이, 영상과 초점거리 가정 및 모델 이용 조건을 확인한다. Depth Anything V1 상대 깊이와 직접 평균하기 전에 하나의 축·부호·스케일로 보정한다. 모델별 코드와 가중치의 라이선스를 확인한다. [Depth Pro 2](https://github.com/apple-aiml-research/ml-depth-pro-2) · [모델 라이선스](https://github.com/apple-aiml-research/ml-depth-pro-2/blob/main/LICENSE_MODEL) · [Depth Anything V1](https://github.com/LiheYoung/Depth-Anything)

compare_depth.py 입력은 fit/test가 공간적으로 분리된 CSV다. 각 행에 split,anchor와 후보 열을 지정한다. anchor는 가까울수록 큰 동일 좌표계 값이다. meters는 광축 거리의 역수를, near는 가까울수록 큰 상대값을 쓴다. 단조성, 유효점 수와 테스트 오차를 함께 보고한다. 프레임 독립 스케일 보정은 실제 미터 정확도를 증명하지 않는다.

project_uv.py 입력 mesh.npz에는 vertices(N,3), triangles(F,3), uvs(M,2), uv_triangles(F,3)가 필요하다. UV 원점은 왼쪽 위다. Blender UV는 v=1-v로 변환한다. manifest.json은 views 배열을 가지며 항목마다 image, mask(선택), K(3×3), R(3×3), t(3), exposure(선택)를 둔다. world→camera = R·v+t, 카메라 +Z가 앞, +Y가 아래다. 입력 PNG는 가급적 반사와 조명을 분리한 sRGB 확산색으로 준비한다. z 버퍼에는 모든 가림 기하를 포함한다. 얼굴 외 가림 물체가 있으면 입력 마스크에도 제외한다.

`python scripts/project_uv.py mesh.npz manifest.json albedo.png --size 1024 --prior prior.png`으로 색과 커버리지 PNG를 얻는다. 제공 도구는 정확한 입력과 작은/중간 메시의 확인용 구현이다. 대형 에셋은 동일한 가시성 검사를 타일 GPU 베이커로 옮긴다. 재질 맵은 비색상으로 로드하고 UV 바깥 패딩, 광택 이중 베이크, 양쪽 눈과 귓바퀴의 겹침을 별도로 검사한다.

