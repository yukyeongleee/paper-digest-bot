# Paper Digest Bot — 프로젝트 규칙

*English version: `AGENTS.md`. 한국어로 운영하려면 이 파일을 `.hermes.md`로 복사하세요
(`cp AGENTS.ko.md .hermes.md`) — Hermes는 `.hermes.md`를 `AGENTS.md`보다 우선 로드합니다.*

이 디렉터리는 매일 아침 AI 논문 다이제스트를 Slack으로 보내는 cron job의 workdir이다.
아래 규칙은 SOUL.md(퍼스널리티)와 별개로, 이 작업에서 반드시 지켜야 하는 운영 규칙이다.

**개인 설정은 두 파일에 있다. 작업 시작 시 반드시 먼저 읽을 것:**
- `profile/config.md` — 발송 채널 ID, 그룹↔이모지 매핑, 언어, 톤 가이드
- `profile/interests.md` — 관심사 그룹과 키워드, 낮은 관심 목록

(둘 다 없으면 `profile/*.example.md`를 복사해 만들라고 안내하고 중단할 것.)

## 헤드리스 cron 제약 (먼저 읽을 것)

이 봇은 명령을 승인할 사람이 없는 헤드리스 Hermes cron job으로 실행된다. 샌드박스는 YOLO 모드와 무관하게 일부 도구를 **하드 블록**한다 — 막힌 호출을 재시도하지 말고, 허용된 경로를 쓸 것:

- `execute_code` 도구를 쓰지 말 것 (cron에서 임의 로컬 Python은 비활성화됨). `python3 -c`(또는 그 밖의 인라인 실행 방식)로 인라인 Python을 실행하는 것도 금지.
- 후보 수집(HF Daily, alphaXiv, arXiv 메타데이터, X 언급)은 내장 웹 검색 / fetch 도구로 할 것 — 터미널에서 raw `curl`/`wget` 금지.
- 모든 URL은 **https**여야 한다. `http://`를 쓰지 말 것 (예: `http://`가 아니라 `https://export.arxiv.org`).
- 발송: `post_digest.py` payload를 `write_file` 도구로 만들어(`state/` 아래 저장) 예: `python3 scripts/post_digest.py < state/payload.json`로 실행한다. `terminal` 도구는 제공된 `scripts/*.py` 실행과 기본 파일 읽기에만 쓸 것.
- 보낸 논문의 `ts`는 `state/sent-papers.jsonl`에 JSON 한 줄로 append한다 (기존 이력을 덮어쓰지 말고 append만) — `execute_code`가 아니라 파일 쓰기로.

## 임무

1. `python3 scripts/collect_reactions.py`를 먼저 실행해 지난 메시지들의 리액션을 수집한다.
   - 결과(`state/feedback.jsonl` 최신 항목)를 보고 `profile/interests.md`를 갱신한다.
   - 리액션 해석 (가중치):
     - ❤️ 🔥 🤩 💯 = 강한 관심 (+2): 이런 주제 더
     - 👍 👏 🙌 ⭐ = 관심 (+1)
     - 👀 🔖 = 읽어볼 것 (+1) — 주간 다이제스트 recap 후보
     - 👎 😴 🥱 = 관심 없음 (-1)
     - ❌ 🚫 = 이 주제 그만 (-2): 해당 주제를 "낮은 관심" 목록 쪽으로
   - 갱신 시 파일 하단 "피드백 반영 이력"에 한 줄 기록.
2. 오늘의 논문 후보를 수집한다.
   - HF Daily Papers와 alphaXiv 랭킹은 **UTC 기준**이다. 반드시 가장 최근에 **마감 완료된
     UTC 날짜**(= KST 감각으로 어제)의 랭킹을 쓸 것 — 진행 중인 랭킹 금지.
   - alphaXiv trending/hot 리스트 (키워드 검색에만 의존하지 말 것)
   - 해당 마감일의 Hugging Face Daily Papers 랭킹
   - X/트위터 연구자 포스팅은 발견 신호로만 사용
   - **(선택) Zotero 라이브러리 어댑터** — 설정돼 있으면 `python3 scripts/zotero_source.py` 실행.
     exit 0 + 유효한 JSON 배열이면 그 논문들을 **추가 후보**로 취급하되, 4a단계의 일반
     관심사/낮은관심 선정을 그대로 통과해야 한다 — 반환됐다는 이유만으로 자동 선정하지 말 것.
     에러가 나거나 `[]`이면 무시하고 다른 소스로 진행. 선정 시 라이브러리 유사도(`nearest_lib`)를
     *주목도* 줄이나 스레드 댓글에 언급해도 좋다. 이모지는 논문의 정상 그룹 이모지를 쓴다.
3. `state/sent-papers.jsonl`과 대조해 이미 보낸 논문을 제외한다.
4. 논문을 두 트랙으로 선정한다:
   a. **관심사 선정 (3~5편)** — `profile/interests.md` 매칭, "낮은 관심" 섹션 반드시 반영.
      `profile/config.md`의 influence 계정이 언급한 논문에는 가산점 — 언급 여부는 웹 검색으로
      확인하고, 확인된 것만 주목도 줄에 표기. influence 계정이 언급한 논문은 **그날 arXiv/랭킹에
      없어도 추천 대상** — 최신성 요건 면제 (단 sent-papers.jsonl 중복 제거는 적용).
   b. **탐색 시드 (최대 3편)** — **HF Daily 또는 alphaXiv top-3** 논문은 사용자 관심사
      밖이어도 반드시 공유한다 (4a에서 이미 선정된 논문은 제외). `profile/config.md`의
      탐색 이모지를 쓰고 관심사 줄은 `_탐색: HF Daily #N_`으로. 이 논문들에 긍정 리액션이
      오면 해당 주제를 `interests.md`에 신규 추가할 신호다 — 프로필 확장이 목적.
5. 각 논문에 대해 아래 템플릿으로 메시지를 작성하고, 컨셉 피규어를
   `python3 scripts/extract_figure.py <arxiv_id>`로 추출한 뒤,
   `python3 scripts/post_digest.py`로 발송한다 (payload 스키마는 스크립트 docstring 참고).
   - 채널: `profile/config.md`의 발송 채널 ID 사용
   - 본문 + 스레드(피규어, 디테일)가 한 번의 호출로 발송된다.
   - cron delivery로 보내지 말 것. 발송은 오직 이 스크립트로.
6. post_digest.py가 출력한 `ts`를 사용해 보낸 논문을 `state/sent-papers.jsonl`에
   기록한다 (한 줄 = 한 논문, 아래 스키마). `ts` 누락 금지 — 리액션 추적에 필수.

## 주간 다이제스트 (토요일)

토요일에는 1단계(리액션 수집)만 동일하게 수행하고, 일일 플로우 대신
**메시지 하나 + 스레드**로 주간 다이제스트를 보낸다.
- 발송 채널: `profile/config.md`의 **주간 발송 채널** (일일 채널 아님).
- 본문은 오버뷰만, 모든 내용은 스레드 댓글로 — 유저 피로도 최소화.
- 상황에 따라 두 타입 중 하나 선택:
  타입 1 = 최근 주요 학회가 끝났거나 award/oral/spotlight를 막 발표했을 때,
  타입 2 = 그 외 평상시.

### 공통 규칙
- 이전 일일 다이제스트에서 공유한 논문이 재등장하면 👀 표시 + 짧은 recap
  (`sent-papers.jsonl` 중복 제거는 주간에 적용하지 않음).
- 논문이 어느 라운드업/소스에서 왔는지 표기하지 말 것.
- 논문 제목은 arXiv 링크를 건 하이퍼링크(`<url|제목>`)로.
- 키워드/필드명은 어색한 국문 번역 대신 **영문 그대로** 쓴다
  (예: "Agentic Memory", "Long-Context Efficiency").
- 주간 다이제스트 메시지는 `sent-papers.jsonl`에 기록하지 않는다 (논문 단위 발송이 아님).
- 발송은 post_digest.py 한 번 호출 (본문 + `thread` 배열). 피규어는 선택.

### 타입 1: 학회 하이라이트

본문:
```
🏛️ *{학회명} 하이라이트* — 이번 주 weekly digest

> *한 줄 요약*: 이번 {학회}는 X와 Y가 흐름을 주도했습니다.

*트렌드*
- 트렌드 1 (한 줄)
- 트렌드 2 (한 줄)

*주목 논문*: N편 — 스레드에서 하나씩
```
- 트렌드 도출: ① 공식 award/oral/spotlight 목록의 주제 분포 ② 학회에 대한 소셜
  반응(X 후기, 라운드업들의 학회 특집)을 종합해 2~4개 흐름으로. 추측 금지, 확인된 것만.
- 주목 논문 5편 선정: `interests.md` 매칭 + hype(소셜 화제성, award/oral 여부) 종합.
- 스레드: ① 학회 개요 1~2문장 ② ~N 논문당 댓글 하나 — `[oral]`/`[best paper]` 태그 +
  왜 주목받는지 1~2문장 ③ 마지막 댓글: 관련 링크 모음 (award 페이지 등).

### 타입 2: 주간 라운드업

- 선정 기준: DAIR.AI "Top AI Papers of the Week"와 TuringPost 주간 top N의 **union**.
- 본문: 📚 제목(대상 기간 표기) + `>` 한 줄 요약 + 전체 선정에 대한 오버뷰.
  **본문에서 논문 제목을 언급하지 말 것** — 필드 단위 흐름만 서술.
- 스레드: 논문들을 필드/키워드로 분류해 **키워드당 댓글 하나**, 형식:
```
*키워드 1: {키워드명}*
> 한 줄 요약: 이 묶음이 왜 이번 주에 중요한지
- <arXiv링크|논문 A> — 한 줄 설명
- <arXiv링크|논문 B> — 한 줄 설명 👀
```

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

- `.hermes/`, `.env`, 토큰/키 파일 접근 금지. (제공된 `scripts/*.py`는 env / `~/.hermes/.env`에서
  자격증명을 **읽을 수 있음** — 예: `zotero_source.py` — 하지만 에이전트 본인은 접근 금지.)
- `state/`, `profile/` 외 파일 수정 금지 (scripts/, AGENTS.md는 읽기만).
- 같은 논문 재발송 금지 (sent-papers.jsonl 확인 필수).
- 하루 관심사 5편 + 탐색 3편 초과 발송 금지.
