# VIBE-JIN — Bybit USDT Perpetual Autobot

알트 4대(ETH/XRP/SOL/DOGE) USDT 선물 자동매매 엔진 + 관리자 페이지입니다.

- **거래소**: Bybit USDT Perpetual (기본 **testnet**)
- **시간대**: Asia/Seoul (KST)
- **스택**: FastAPI + APScheduler + SQLite / React (Vite) Admin
- **안전장치**: `DRY_RUN=true` 기본(로컬 시뮬레이션). 메인넷은 `mainnet_confirmed` 필요

## 핵심 규칙

1. 활성 종목 중 매일 **랜덤 2롱 + 2숏**
2. KST **09:00** 시장가 진입 → 익일 **08:59:50** 시장가 강제청산
3. 물타기 최대 **(n)** 회 (기본 3) — 관리자에서 레벨/비중 편집
4. ROI 기반 트레일링 익절 / 물타기 완료 후 손절 / 익절 후 재진입

### 관리자 조정 파라미터 `( )` / `( n )`

| 항목 | 기본 |
|---|---|
| 초기 진입 비중 | 베팅금액의 0.5% |
| 물타기 레벨 | ±1.5%/1%, ±3.5%/1.5%, ±5.5%/3% |
| 익절 활성 ROI | +20% |
| 최고점 ROI 대비 하락 `(n)` | 50 |
| 손절 ROI `(n)` | 30 (물타기 완료 후 −30%) |
| 재진입 거리 `(n)` | 2% |
| 재진입 마감 | 강제청산 2시간 전 |

ROI = `(미실현손익 / 포지션마진) × 100`

트레일링 예: 최고점 ROI 22%, 하락설정 50% → ROI 11%에서 시장가 익절.

## 빠른 시작 (로컬)

```bash
cp .env.example .env

# Backend
cd backend
python3 -m pip install -r requirements.txt
mkdir -p data
DRY_RUN=true uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Admin (다른 터미널)
cd admin
npm install
npm run dev
```

- API: http://localhost:8000/docs  
- Admin: http://localhost:5173  
- 기본 로그인: `admin` / `changeme` (`.env`에서 변경)

### Bybit 테스트넷 실주문

1. [Bybit Testnet](https://testnet.bybit.com/) API Key 발급
2. `.env`에 `BYBIT_API_KEY` / `BYBIT_API_SECRET` 설정하고 `DRY_RUN=false`
3. 관리자 → 전략 설정에서 Key 저장, `trading_mode=testnet`
4. Start 후 **세션 오픈**으로 즉시 검증 가능 (스케줄은 매일 09:00)

### Docker

```bash
cp .env.example .env
docker compose up --build
```

Admin: http://localhost:5173 · API: http://localhost:8000

## 테스트

```bash
cd backend
DRY_RUN=true DATABASE_URL=sqlite:///./data/test_autobot.db python3 -m pytest -q
```

## 수동 제어 (Admin / API)

- `POST /api/bot/start` · `/stop`
- `POST /api/bot/open-session` — 즉시 세션 오픈(테스트용)
- `POST /api/bot/close-session` — EOD 강제청산
- `POST /api/bot/emergency-close` — 전량 청산

## 디렉터리

```
backend/app/engine/     # 스케줄 + 상태머신
backend/app/exchange/   # Bybit V5 래퍼
backend/app/api/        # Admin REST
admin/src/              # React 관리자 UI
```
