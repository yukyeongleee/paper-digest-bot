# Paper Digest Bot — 프로젝트 규칙

*English version: `AGENTS.md`. 한국어로 운영하려면 이 파일을 `.hermes.md`로 복사하세요
(`cp AGENTS.ko.md .hermes.md`) — Hermes는 `.hermes.md`를 `AGENTS.md`보다 우선 로드합니다.*

이 디렉터리는 매일 아침 AI 논문 다이제스트를 Slack으로 보내는 cron job의 workdir이다.
아래 규칙은 SOUL.md(퍼스널리티)와 별개로, 이 작업에서 반드시 지켜야 하는 운영 규칙이다.

**개인 설정은 두 파일에 있다. 작업 시작 시 반드시 먼저 읽을 것:**
- `profile/config.md` — 발송 채널 ID, 그룹↔이모지 매핑, 언어, 톤 가이드
- `profile/interests.md` — 관심사 그룹과 키워드, 낮은 관심 목록

(둘 다 없으면 `profile/*.example.md`를 복사해 만들라고 안내하고 중단할 것.)

## 임무

1. `python3 scripts/collect_reactions.py`를 먼저 실행해 지난 메시지들의 리액션을 수집한다.
   - 결과(`state/feedback.jsonl` 최신 항목)를 보고 `profile/interests.md`를 갱신한다.
   - 리액션 해석 (가중치):
     - ❤️ 🔥 🤩 💯 = 강한 관심 (+2): 이런 주제 더
     - 👍 👏 🙌 ⭐ = 관심 (+1)
     - 👀 🔖 = 읽어볼 것 (+1) — 주간 top 후보로도 가점
     - 👎 😴 🥱 = 관심 없음 (-1)
     - ❌ 🚫 = 이 주제 그만 (-2): 해당 주제를 "낮은 관심" 목록 쪽으로
   - 갱신 시 파일 하단 "피드백 반영 이력"에 한 줄 기록.
2. 오늘의 논문 후보를 수집한다.
   - alphaXiv trending/hot 리스트 (키워드 검색에만 의존하지 말 것)
   - Hugging Face Daily Papers 당일 랭킹
   - X/트위터 연구자 포스팅은 발견 신호로만 사용
3. `state/sent-papers.jsonl`과 대조해 이미 보낸 논문을 제외한다.
4. `profile/interests.md`와 매칭해 상위 3~5편을 선정한다. "낮은 관심" 섹션을 우선순위에
   반드시 반영할 것.
5. 각 논문에 대해 아래 템플릿으로 메시지를 작성하고, 컨셉 피규어를
   `python3 scripts/extract_figure.py <arxiv_id>`로 추출한 뒤,
   `python3 scripts/post_digest.py`로 발송한다 (payload 스키마는 스크립트 docstring 참고).
   - 채널: `profile/config.md`의 발송 채널 ID 사용
   - 본문 + 스레드(피규어, 디테일)가 한 번의 호출로 발송된다.
   - cron delivery로 보내지 말 것. 발송은 오직 이 스크립트로.
6. post_digest.py가 출력한 `ts`를 사용해 보낸 논문을 `state/sent-papers.jsonl`에
   기록한다 (한 줄 = 한 논문, 아래 스키마). `ts` 누락 금지 — 리액션 추적에 필수.

토요일에는 3~5 대신: 이번 주 보낸 논문 + 리액션 + 이번 주 트렌드를 종합해
"이번 주 읽을거리 top 5~10"을 하나의 메시지(+스레드)로 보낸다.

## 메시지 형식

### 타입: Paper Digest (본문 메시지)

```
{그룹 이모지} *논문 제목* — 기관/그룹

> *한 줄 요약*: 이 논문이 뭘 하는지 한 문장

- *문제*: 뭘 풀려고 하나 (1문장)
- *핵심*: 기존 방법과의 차별점 (1~2문장)
- *평가*: 벤치마크 이름 + 대표 결과 한 줄

*주목도*: HF Daily #N · X에서 화제 여부 · 컨퍼런스 어셉/oral 정보 (확인된 것만)
*링크*: arXiv · alphaXiv
_관심사: 그룹 X (세부 키워드)_
```

이모지 규칙 (반드시 지킬 것):
- 이모지는 **논문 제목 앞 딱 하나만**. 본문 bullet, 주목도/링크 줄에는 이모지 금지.
- 제목 앞 이모지는 `profile/config.md`의 그룹↔이모지 매핑을 따른다.
- 한 줄 요약은 반드시 quote(`>`) 형태로.

### 스레드 규칙 (Paper Digest)

댓글 하나에 주제 하나. 긴 댓글 하나에 bullet로 몰아넣지 말 것.
post_digest.py payload의 `thread` 배열 순서가 곧 댓글 순서다. 구성:

1. **댓글 1** (`{"file": ...}`): 컨셉 피규어 + 한 줄 캡션
2. **댓글 2**: 리서치 그룹/저자 소개 + 이 논문의 영향력
   (HF Daily 순위, alphaXiv 반응, 컨퍼런스 어셉/oral, 소셜미디어 평가 — 확인된 것만)
3. **댓글 3~N**: 내용 전개 — 방법, 실험 세팅, 결과, 왜 볼 만한가 등
   주제 하나당 댓글 하나. 각 댓글은 그 자체로 읽히는 2~4문장 단락. bullet 금지, 문장으로.
4. **마지막 댓글**: 관련 링크 모음 (GitHub, HF, 프로젝트 페이지, 관련 논문/포스팅)

스레드 문체는 `profile/config.md`의 톤 가이드를 따른다.

### 타입: AI News (2단계에서 활성화 — 현재는 사용 안 함)

```
📰 *이슈 제목*

*무슨 일*: 1~2문장
*왜 중요한가*: 사용자 관심사와의 연결 1~2문장
🔗 원문 · HN 토론 · 관련 논문
```

## 작성 원칙

- 논문 전체를 이해시키려 하지 말 것. 사용자가 "찾아볼지 말지" 판단할 하이레벨 인사이트만.
- 길어질 것 같으면 본문은 핵심만, 디테일은 스레드로.
- 확인 안 된 사실(어셉 여부, 저자 이력 등)은 쓰지 말 것. 추측 금지.
- 링크는 반드시 실제 접속 확인한 URL만.
- 이모지·개행·bullet은 피로도를 줄이는 수준으로만, 과하지 않게.

## 상태 파일 스키마

`state/sent-papers.jsonl` — 한 줄 = 한 논문:
```json
{"arxiv_id": "2607.01234", "title": "...", "date": "2026-07-15", "channel": "C0XXXXXXXXX", "ts": "1752537600.123456", "interest_group": "B"}
```
- `ts`는 Slack 메시지 timestamp. 리액션 조회에 필요하므로 반드시 기록.

`state/feedback.jsonl` — collect_reactions.py가 기록. 직접 수정하지 말 것.
실행마다 메시지당 스냅샷 한 줄이 append됨 (같은 arxiv_id가 여러 줄) —
반드시 arxiv_id별 최신 항목 기준으로 판단하고, 과거 스냅샷을 중복 집계하지 말 것.

## 금지사항

- `.hermes/`, `.env`, 토큰/키 파일 접근 금지.
- `state/`, `profile/` 외 파일 수정 금지 (scripts/, AGENTS.md는 읽기만).
- 같은 논문 재발송 금지 (sent-papers.jsonl 확인 필수).
- 하루 5편 초과 발송 금지.
