# Telegram GPT Bot

OpenAI API를 사용하는 텔레그램 GPT 챗봇입니다. 채팅별로 최근 대화 문맥을
기억하며 `/reset` 명령으로 새 대화를 시작할 수 있습니다.

## 준비물

- Python 3.11 이상
- [OpenAI API 키](https://platform.openai.com/api-keys)
- 텔레그램 봇 토큰

ChatGPT Plus 구독과 OpenAI API 사용료는 별개입니다. API 프로젝트에 결제
수단 또는 크레딧이 설정되어 있어야 합니다.

## 텔레그램 봇 만들기

1. 텔레그램에서 `@BotFather`를 검색합니다.
2. `/newbot`을 보내고 안내에 따라 이름과 사용자 이름을 정합니다.
3. 발급된 HTTP API 토큰을 복사합니다.

토큰이나 OpenAI API 키를 채팅, 저장소 또는 이미지에 공개하지 마세요.
노출했다면 해당 서비스에서 즉시 폐기하고 재발급해야 합니다.

## 로컬 실행

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install .
cp .env.example .env
```

`.env`에서 다음 두 값을 실제 키로 바꿉니다.

```dotenv
TELEGRAM_BOT_TOKEN=BotFather에서_받은_토큰
OPENAI_API_KEY=OpenAI에서_발급한_API_키
```

실행합니다.

```bash
telegram-gpt-bot
```

이제 텔레그램에서 봇에게 `/start` 또는 질문을 보내면 됩니다.

## 설정

| 환경 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | 필수 | BotFather가 발급한 토큰 |
| `OPENAI_API_KEY` | 필수 | OpenAI API 키 |
| `OPENAI_MODEL` | `gpt-4.1-mini` | 사용할 OpenAI 모델 |
| `SYSTEM_PROMPT` | 도움을 주는 어시스턴트 | 봇의 역할 지시문 |
| `MAX_HISTORY_TURNS` | `10` | 채팅별로 기억할 최근 대화 턴 수 |
| `TELEGRAM_ALLOWED_USER_IDS` | 비어 있음 | 허용할 숫자 사용자 ID 목록 |

개인용 봇이라면 비용 오남용을 막기 위해 `TELEGRAM_ALLOWED_USER_IDS` 설정을
권장합니다. 여러 ID는 `123456789,987654321`처럼 쉼표로 구분합니다. 자신의
숫자 ID는 텔레그램의 `@userinfobot` 같은 ID 확인 봇으로 확인할 수 있습니다.

## 명령어

- `/start` — 시작 안내
- `/help` — 사용법
- `/reset` — 저장된 대화 문맥 초기화

대화 문맥은 프로세스 메모리에만 저장되므로 봇을 재시작하면 초기화됩니다.

## Docker 실행

```bash
docker build -t telegram-gpt-bot .
docker run --rm --env-file .env telegram-gpt-bot
```

이 봇은 별도 공개 URL이 필요 없는 롱 폴링 방식입니다. 운영 환경에서는
Docker 컨테이너가 항상 실행되도록 재시작 정책을 설정하세요.

## 테스트

개발 의존성 없이 기본 단위 테스트를 실행할 수 있습니다.

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```