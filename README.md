# TOCK

심플한 메트로놈 앱 — Feel the beat. Keep it honest.

## 웹으로 실행

```bash
npm install
npm run dev
```

## 안드로이드 APK

메일 첨부·휴대폰 설치용 APK:

**`release/TOCK-metronome.apk`**

### 휴대폰에 설치하는 방법

1. APK 파일을 휴대폰으로 보냅니다 (메일 첨부, USB, Drive 등).
2. 메일 앱에서 첨부파일 `TOCK-metronome.apk`를 열어 다운로드합니다.
3. 파일 앱에서 APK를 탭해 설치합니다.
4. “알 수 없는 앱 설치” 허용이 뜨면 해당 앱(파일/메일)에 대해 허용합니다.
5. 홈 화면에 **TOCK** 아이콘이 생깁니다.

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
