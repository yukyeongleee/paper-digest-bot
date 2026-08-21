# Paper Digest Bot

*[English README](README.md)*

[Hermes Agent](https://github.com/NousResearch/hermes-agent) 기반, 내 관심사에 맞춘 일일 AI 논문 다이제스트 Slack 봇입니다. 평일 아침마다 트렌딩 논문(alphaXiv, Hugging Face Daily Papers)을 훑고 **내 연구 관심사**에 맞는 3~5편을 골라, 논문마다 컨셉 피규어와 트위터 스레드 스타일 해설을 붙여 Slack에 올립니다. 메시지에 👍 / 👎 / ❤️ 리액션을 남기면 다음 실행부터 선정 기준이 내 취향으로 조금씩 조정됩니다.

<!-- TODO: 다이제스트 메시지 + 스레드 스크린샷 -->

## 동작 방식

```mermaid
flowchart LR
    A[Hermes cron<br/>평일 08:30] --> B[지난 메시지<br/>리액션 수집]
    B --> C[interests.md<br/>갱신]
    C --> D[트렌딩 수집<br/>alphaXiv · HF Daily]
    E[sent-papers.jsonl로<br/>중복 제거]
    D --> E
    E --> F[관심사 매칭<br/>3~5편 선정]
    F --> G[Slack 발송<br/>피규어 + 스레드]
    G --> H[메시지 ts 기록]
    H -.다음날 아침.-> B
```

핵심 설계:

- **발송은 에이전트가 자체 스크립트로** (`scripts/post_digest.py`) 합니다. Hermes cron delivery를 쓰지 않는 이유: 스크립트가 메시지의 `ts`를 반환하고, 이걸 기록해둬야 나중에 리액션을 조회할 수 있습니다. 피드백 루프의 전제 조건입니다.
- **리액션은 배치 폴링** (`scripts/collect_reactions.py`) — 매 실행 시작 시 최근 메시지들의 리액션을 읽습니다. 상시 리스너가 필요 없습니다. (Hermes Slack 어댑터는 현재 리액션 이벤트를 무시하므로 폴링이 확실한 방법입니다.)
- **상태는 전부 플레인 파일** (`state/*.jsonl`, `profile/interests.md`) — 에이전트가 직접 읽고 고칩니다. 사람이 텍스트 에디터로 열어 확인·수정할 수 있습니다.
- **탐색 시드**: HF Daily 또는 alphaXiv top-3 논문은 관심사 밖이어도 항상 공유합니다(🌱 표시) — 긍정 리액션을 남기면 그 주제가 프로필에 새로 추가됩니다.
- **Influence 가산점**: `profile/config.md`에 등록한 X 계정(@karpathy, @omarsar0 등)이 언급한 논문은 선정 시 가점을 받습니다.
- 랭킹은 항상 *마감 완료된* UTC 날짜 기준으로 읽습니다 — 진행 중인 랭킹이 아닌 확정 목록.
- 토요일 주간 다이제스트는 외부 소스 기반입니다: 최근 끝난 학회의 주목 논문/트렌드 + 큐레이션 라운드업(DAIR.AI *Top AI Papers of the Week*, TuringPost 등) 선별 — 주중에 이미 본 논문도 다시 recap해줍니다.

## 리액션으로 취향 가르치기

다이제스트 메시지에 리액션을 남기면 다음 실행 시작 시 읽혀서 관심사 프로필에 반영됩니다:

| 리액션 | 의미 | 가중치 |
|---|---|---|
| ❤️ 🔥 🤩 💯 | 강한 관심 — 이런 주제 더 | +2 |
| 👍 👏 🙌 ⭐ | 관심 | +1 |
| 👀 🔖 | 읽어볼 것 — 주간 다이제스트 recap 후보 | +1 |
| 👎 😴 🥱 | 관심 없음 | −1 |
| ❌ 🚫 | 이 주제 그만 — "낮은 관심" 목록으로 | −2 |

## 준비물

- 상시 켜져 있는 Linux/macOS 머신 (Hermes gateway가 서비스로 돕니다)
- Python 3.11+ (Hermes가 설치) — 이 레포의 스크립트는 표준 라이브러리만 사용, pip 설치 없음
- [OpenRouter](https://openrouter.ai) API 키 (Hermes가 지원하는 다른 프로바이더도 가능)
- Slack 앱을 만들 수 있는 워크스페이스

## 셋업 (~15분)

### 1. Hermes Agent 설치

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash -s -- --non-interactive --skip-browser
```

`--skip-browser` 괜찮습니다: 피규어 추출은 이 레포의 스크립트가 하므로 브라우저가 필요 없습니다.

### 2. 모델 설정

```bash
hermes config set OPENROUTER_API_KEY sk-or-...
hermes config set model openai/gpt-5.5
```

폴백 모델을 쓰려면 `~/.hermes/config.yaml`에:

```yaml
fallback_providers:
  - provider: openrouter
    model: anthropic/claude-opus-4.8
```

### 3. Slack 앱 생성

```bash
hermes slack manifest --write
```

[api.slack.com/apps](https://api.slack.com/apps) → **Create New App → From an app manifest** → `~/.hermes/slack-manifest.json` 내용 붙여넣기. 그다음:

- **OAuth & Permissions → Scopes** → **`reactions:read`** 추가 (Hermes manifest에 없지만 피드백 루프에 필수)
- **Install App** → Bot Token (`xoxb-...`) 복사
- **Basic Information → App-Level Tokens** → `connections:write` 스코프로 생성 → App Token (`xapp-...`) 복사

`~/.hermes/.env`에 추가 (각각 별도 줄에):

```
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
SLACK_ALLOWED_USERS=U...        # 내 Slack 멤버 ID
```

채널(예: `#daily-papers`)을 만들고 봇을 `/invite`한 뒤, 채널 ID를 확인해 두세요 (채널 상세 → About 탭 최하단).

### 4. 레포 클론 + 개인화

```bash
git clone https://github.com/yukyeongleee/paper-digest-bot && cd paper-digest-bot
cp AGENTS.ko.md .hermes.md                               # 한국어 운영 규칙 활성화 (AGENTS.md 오버라이드)
cp profile/config.example.ko.md   profile/config.md     # 채널 ID, 그룹별 이모지, 톤
cp profile/interests.example.ko.md profile/interests.md # 내 연구 관심사로 교체
cp SOUL.example.ko.md ~/.hermes/SOUL.md                  # 에이전트 퍼스널리티 (선택이지만 추천)
```

Hermes는 `.hermes.md`가 있으면 `AGENTS.md` 대신 그걸 로드합니다 — 그래서 영어 기본 규칙(`AGENTS.md`)을
건드리지 않고 한국어 규칙으로 운영할 수 있습니다. 영어로 운영하려면 첫 줄을 생략하고 `.ko` 없는
example 파일들을 복사하세요.

개인화 파일들(`profile/config.md`, `profile/interests.md`, `.hermes.md`)은 전부 gitignore되어
있습니다 — 레포를 public으로 fork해도 내 관심사는 올라가지 않고, `git pull` 때 충돌도 없습니다.
아래 **커스터마이즈** 참고.

### 5. Gateway 기동 + cron 등록

```bash
hermes gateway install        # systemd user 서비스 설치 (macOS는 launchd)
hermes cron create "10 9 * * 1-5" \
  "오늘의 paper digest 임무를 수행하라. 절차·메시지 형식·발송 방법은 이 workdir의 AGENTS.md에 정의되어 있다. AGENTS.md의 '임무' 섹션을 1번부터 순서대로 정확히 수행할 것. 발송은 반드시 scripts/post_digest.py로만 한다." \
  --name daily-papers-digest --workdir "$(pwd)" --deliver local
hermes cron create "0 9 * * 6" \
  "주간 다이제스트 임무를 수행하라. 이 workdir의 AGENTS.md '주간 다이제스트' 절차를 정확히 따를 것. 발송은 반드시 scripts/post_digest.py로만 한다." \
  --name weekly-digest --workdir "$(pwd)" --deliver local
```

### 6. 테스트

```bash
hermes cron run daily-papers-digest
```

채널을 지켜보세요. 첫 실행은 리액션 이력이 없으므로 `interests.md`만으로 선정합니다.

## 커스터마이즈

| 파일 | 바꿀 내용 | 소요 |
|---|---|---|
| `profile/interests.md` | 관심 그룹, 키워드, **낮은 관심** 목록 (선정 품질에 큰 영향) | 필수, ~5분 |
| `profile/config.md` | Slack 채널 ID, 그룹→이모지 매핑, 언어, 스레드 톤 | 필수, ~2분 |
| `AGENTS.md` | 메시지 템플릿, 스레드 구조, 소스, 강제 규칙 | 선택 |
| `~/.hermes/SOUL.md` | 에이전트 퍼스널리티 전반 | 선택 |
| cron 스케줄 | `hermes cron edit` | 선택 |

깨면 안 되는 핵심 계약: 발송은 반드시 `scripts/post_digest.py`로 하고, 반환된 `ts`를 `state/sent-papers.jsonl`에 기록할 것 — 중복 방지와 리액션 피드백 루프가 여기에 걸려 있습니다.

## 선택: Zotero 연결

기본 꺼짐 — Zotero를 안 쓰면 통째로 건너뛰세요. 연결하면 매일 실행 때 트렌딩 소스에 더해
**당신 Zotero 라이브러리**와 가까운 추가 후보 몇 편을 임베딩으로 끌어옵니다. 셋업은 붙여넣기 한 번:

```bash
python3 scripts/zotero_setup.py     # 또는 Hermes에게 "Zotero 연결해줘"
```

키 페이지를 열고 **읽기 전용** API 키를 받아(user ID는 자동 감지), 연결을 확인한 뒤
`~/.hermes/.env`에 자격증명을 저장합니다. 프라이버시: 라이브러리의 제목·초록이 임베딩을 위해
OpenRouter로 전송됩니다. 튜너블은 `profile/config.example.ko.md`의 **Zotero 어댑터** 블록 참고.
매일 도는 에이전트는 이 키를 *읽기만* 하며, 쓰는 건 `zotero_setup.py`뿐입니다.

## 트러블슈팅

- **피규어가 댓글 1이 아니라 중간에 붙음** — `post_digest.py`가 Slack의 비동기 파일 공유가 스레드에 붙을 때까지 최대 30초 대기(best-effort)한 후 다음 댓글을 올립니다. 공유가 비정상적으로 느리면 늦게 붙을 수 있습니다. 스크립트를 수정한다면 이 대기 로직을 유지하세요.
- **`not_in_channel` 에러** — 봇을 채널에 `/invite` 하세요.
- **cron이 안 돌았음** — gateway 동작 확인 (`systemctl --user status hermes-gateway`), `hermes cron list`로 다음 실행 시각 확인. `systemctl --user` 연결이 안 되면 `XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user ...`로.
- **같은 논문이 두 번 올라옴** — `state/sent-papers.jsonl`이 지워지지 않았는지 확인. 이 파일이 중복 방지의 원본입니다.
- **리액션이 선정에 반영 안 됨** — 리액션은 *다음 실행 시작 시점*에 읽히고, `sent-papers.jsonl`에 기록된 최근 7일 메시지만 대상입니다. `collect_reactions.py`가 `missing_scope`를 출력하면 Slack 앱에 `reactions:read` 스코프를 추가하고 재설치하세요.
- **macOS: 첫 전송에서 `SSL: CERTIFICATE_VERIFY_FAILED`** — 스크립트는 표준 라이브러리 `urllib`을 사용하며, 이는 Python의 CA 번들에 의존합니다. python.org 배포판 Python에는 인증서 설치 프로그램이 포함되어 있지만 자동으로 실행되지는 않아, 실행하기 전까지는 첫 Slack/arXiv HTTPS 호출이 `unable to get local issuer certificate`로 실패합니다. 사용 중인 Python에 번들을 설치해 해결하세요: `"/Applications/Python 3.x/Install Certificates.command"` 실행(버전에 맞게 조정) 또는 `python3 -m pip install certifi`. 그런 다음 다시 실행하세요.

## 레포 구조

```
AGENTS.md                  # 에이전트 운영 규칙 (영어 기본)
AGENTS.ko.md               # 같은 규칙 한국어판 → .hermes.md로 복사하면 활성화
SOUL.example.md / .ko.md   # 퍼스널리티 → ~/.hermes/SOUL.md로 복사
profile/
  config.example.md / .ko.md     # → config.md로 복사 (채널, 이모지, 톤)
  interests.example.md / .ko.md  # → interests.md로 복사 (내 관심사)
scripts/
  post_digest.py           # 본문+피규어+스레드 발송, ts 반환
  collect_reactions.py     # 최근 메시지 리액션 폴링
  extract_figure.py        # arXiv HTML에서 컨셉 피규어 추출
  zotero_source.py         # (선택) 임베딩으로 라이브러리 연관 arXiv 후보 공급
  zotero_setup.py          # (선택) Zotero 1회 연결 헬퍼
state/                     # 런타임 상태 (gitignore): 발송 로그, 피드백 로그, 피규어
```

개인화 사본(`profile/config.md`, `profile/interests.md`, `.hermes.md`)은 gitignore됩니다.

## Coming soon

- **AI News 다이제스트** — 논문 외 트렌딩 이슈(빅테크 블로그, HN, X)용 두 번째 채널
- **컨퍼런스 신호** — 어셉/spotlight/oral 정보를 랭킹 입력으로
- **`post_digest.py --dry-run`** — Slack 워크스페이스 없이 payload 검증 (기여자용)
- **`scripts/doctor.py`** — 업그레이드 후 내 `profile/config.md`와 최신 example을 비교해 누락 설정 안내
- **검색 백엔드 확장** — Brave/Tavily 키 옵션으로 웹 검색 품질 향상

아이디어와 PR 환영합니다 — 이슈로 남겨주세요.

## 라이선스

[MIT](LICENSE)
