# TOCK

심플한 메트로놈 앱 — Feel the beat. Keep it honest.

## 웹으로 실행

```bash
npm install
npm run dev
```

## 안드로이드 APK

### 메일 첨부용 (Gmail APK 차단 우회)

Gmail은 `.apk` 첨부를 막습니다. 아래 ZIP을 첨부하세요.

**`release/TOCK-metronome-mail.zip`**

1. ZIP을 받아 압축을 풉니다.
2. 안의 `TOCK-metronome.bin` 이름을 `TOCK-metronome.apk`로 바꿉니다.
3. APK를 눌러 설치합니다. (“알 수 없는 앱” 허용 필요)

비밀번호 ZIP: `TOCK-metronome-mail-pw.zip` / 비밀번호 `tock2026`

원본 APK: `release/TOCK-metronome.apk` (USB·Drive용)

### APK 다시 빌드

Android SDK가 있는 환경에서:

```bash
npm install
npm run android:apk
npm run android:copy-apk
```

## 기능

- Web Audio 기반 정확한 클릭
- 펜듈럼 비주얼
- BPM 40–240, 탭 템포
- 박자: 2/4, 3/4, 4/4, 6/8
- 키보드: Space / ↑↓ / T
