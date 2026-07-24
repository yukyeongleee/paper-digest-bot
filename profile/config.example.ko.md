# Bot Config

이 파일을 `config.md`로 복사한 뒤 자기 환경에 맞게 수정하세요.
(`cp profile/config.example.ko.md profile/config.md`)
`config.md`는 gitignore되어 있어 개인 설정이 레포에 올라가지 않습니다.

*English version: `config.example.md`*

## Slack

- 일일 발송 채널: `daily-papers` = `C0XXXXXXXXX`  ← 자기 채널 ID로 교체
- 주간 발송 채널: `weekly-reports` = `C0XXXXXXXXX`  ← 자기 채널 ID로 교체
- 언어: 한국어

## 관심사 그룹 ↔ 이모지 매핑

메시지 제목 앞에 붙는 이모지. `interests.md`의 그룹과 1:1 대응.

- 그룹 A = 🧠
- 그룹 B = 🔬
- 그룹 C = 💻
- 탐색 (관심사 밖 top-3 시드) = 🌱

## Influence 계정 (언급 가산점)

아래 X/트위터 계정이 언급한 논문은 선정 시 가산점. 취향대로 수정하세요.

- @karpathy (Andrej Karpathy)
- @omarsar0 (elvis / DAIR.AI)
- @dair_ai (DAIR.AI)

## 톤 가이드

스레드 댓글의 문체. 자기 취향의 레퍼런스로 교체 가능.

- 연구자가 트위터/Threads에 자기 연구를 소개하는 스레드처럼 쓴다.
- "~합니다/~했습니다" 담백한 경어체. 딱딱한 보고서체("~함", "~임") 금지.
- 각 댓글은 앞 댓글에서 자연스럽게 이어지는 이야기 흐름으로. 스펙 나열이 아니라
  "왜 이렇게 했고, 그래서 뭐가 되는지"를 풀어서.
- 첫 문장이 훅: "이 팀은 ~라는 질문에서 출발합니다", "재미있는 건 ~입니다" 같이.
- 수치는 맥락과 함께: 숫자가 왜 의미 있는지 한 마디 붙인다.
- 독자에게 말 걸어도 좋다: "~하는 분들은 한번 볼 만합니다."

## Zotero 어댑터 (선택)

기본 꺼짐. `python3 scripts/zotero_setup.py`로 한 번만 연결하면(또는 Hermes에게 "Zotero 연결해줘")
**읽기 전용** 키가 `~/.hermes/.env`에 저장됩니다. 설정되면 매일 실행 때 당신 Zotero 라이브러리와
가까운 추가 후보 몇 편을 끌어옵니다(프라이버시: 제목·초록이 임베딩 위해 OpenRouter로 전송됨).
튜너블(env 변수, 전부 선택·기본값 있음):

- `ZOTERO_HALF_LIFE_DAYS` (기본 60) — 최근성 반감기; 최근 담은 논문일수록 크게 반영
- `ZOTERO_LOOKBACK_DAYS` (기본 7) — arXiv 후보의 신선도(최근 며칠)
- `ZOTERO_TOPK` (기본 5) — 실행당 공급할 라이브러리 후보 수
- `ZOTERO_COLLECTION` — 특정 컬렉션 key로 제한 (기본: 전체 라이브러리)
- `ZOTERO_ARXIV_CATEGORIES` (기본 `cs.CL,cs.LG,cs.AI,cs.CV,stat.ML`) — 이 카테고리의 최근 논문을
  넓게 가져와 라이브러리 유사도로 랭킹(필터는 임베딩이 하므로 키워드 튜닝 불필요)
- `ZOTERO_MAX_LIBRARY_ITEMS` (기본 400) / `ZOTERO_CANDIDATE_CAP` (기본 200) — 안전 상한
- `ZOTERO_MIN_SCORE` (기본 0.40) — 이 유사도 미만 후보는 제외 (관측: 관련≈0.5+, 무관≈0.3)
