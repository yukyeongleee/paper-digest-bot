# 사용자 관심 프로필 (예시)

이 파일을 `interests.md`로 복사한 뒤 자기 관심사로 교체하세요.
(`cp profile/interests.example.ko.md profile/interests.md`)
`interests.md`는 gitignore되어 있어 개인 관심사가 레포에 올라가지 않습니다.

*English version: `interests.example.md`*

작성 요령:
- 그룹은 2~4개가 적당합니다. 그룹마다 키워드 3~6개.
- 키워드는 논문 제목/초록에 실제로 등장할 법한 용어로 씁니다.
- "낮은 관심" 섹션이 선정 품질에 큰 영향을 줍니다 — 안 보고 싶은 주제를 명시하세요.
- 봇이 리액션 피드백을 보고 이 파일을 직접 갱신합니다. 하단 이력 섹션은 지우지 마세요.

## 그룹 A. LLM Reasoning

- chain-of-thought / test-time compute
- process reward models
- self-verification
- math/code reasoning benchmarks

## 그룹 B. Multimodal Models

- vision-language models
- video understanding
- unified multimodal architectures

## 그룹 C. ML Systems

- inference optimization / serving
- quantization, distillation
- long context efficiency

## 낮은 관심 (우선순위 낮춤)

- 특정 도메인 응용 사례 연구 (예: 의료 차트 분류에 BERT 적용)
  - 예외: 위 관심 그룹의 방법론적 기여가 있으면 OK
  - 판단 기준: "이 논문의 핵심 기여가 방법인가 응용인가?" → 응용이면 하위

## 피드백 반영 이력

- YYYY-MM-DD: 초기 프로필 생성
