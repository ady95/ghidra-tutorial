# AI 에이전트 시대의 Ghidra 따라하기 — 실습 예제

위키독스 책 [《AI 에이전트 시대의 Ghidra 따라하기》](https://wikidocs.net/book/22633)의 실습 예제 저장소입니다.

예제는 모두 저자가 직접 작성한 교육용 프로그램이며, 분석과 배포에 제한이 없습니다.

## 저장소 구성

```
ghidra-tutorial/
├── binaries/    분석용 바이너리 (장별·빌드 조건별), SHA256SUMS, COMPILER.txt
├── answers/     원본 소스코드와 검증 테스트 (정답)
├── scripts/     Ghidra Script, PyGhidra, Headless 자동화 스크립트
│   ├── ghidra/  Headless용 Ghidra Script (8장부터)
│   └── python/  실행 중인 프로그램 관찰 등 Python 도구 (10장부터)
└── build/       Makefile (WSL2 Ubuntu에서 make -C build test)
```

**정답을 먼저 보지 마세요.** 각 장의 "원본 소스코드 공개" 단계 전까지는 `binaries/`만 분석합니다. AI 에이전트에게 분석을 맡길 때도 `answers/` 폴더는 작업 범위에서 빼 주세요. 에이전트가 정답을 미리 읽으면 분석 연습이 되지 않습니다.

## 실습 예제

현재 1~4단계, 6~11단계 예제를 제공합니다(6단계 고객 정보 관리 프로그램은 10장과 18장, 7단계 파일 뷰어는 22장, 8단계 이미지 필터는 23장, 9단계 공유 라이브러리는 24장, 10단계 매출 정산 프로그램은 21장과 25장에서 사용). 나머지는 집필 진행에 맞춰 추가합니다. 예제의 고객 데이터는 모두 가상입니다.

기본 빌드는 `binaries/exNN-*/linux-x64/`에 있습니다. 2단계 계산기는 7장 실습용으로 정적 링크하고 심볼을 제거한 빌드(`linux-x64-static/`)도 함께 제공합니다. 1단계 Hello World(9장)와 4단계 할인 계산기(11장)는 같은 소스를 MinGW-w64로 빌드한 Windows PE(`windows-x64/`)도 제공합니다.

7단계 사용자 정의 파일 뷰어(22장)는 독자 포맷(.cat) 샘플 파일을 함께 제공합니다(`binaries/ex07-viewer/samples/`, `make -C build viewer`). 샘플 생성기 `answers/ex07-viewer/mkcat.py`는 포맷을 그대로 드러내므로 정답에 둡니다.

8단계 이미지 필터(23장)는 흑백 PGM 샘플 이미지를 함께 제공합니다(`binaries/ex08-filter/samples/`, `make -C build filter`). 생성기는 `answers/ex08-filter/mkpgm.py`입니다.

9단계 공유 라이브러리(24장)는 Linux용 `libpoint.so`와 Windows용 `point.dll`을 같은 소스로 빌드했습니다(`make -C build library`). 헤더 파일 `point.h`는 API의 정답이므로 `answers/ex09-library/`에 둡니다.

10단계 매출 정산 프로그램(21장)은 "소스코드가 사라진 업무 프로그램"을 흉내 내려고 심볼을 제거한 빌드만 제공합니다(`binaries/ex10-settlement/linux-x64-strip/`, `make -C build settle`).

25장에서는 업무 규칙을 바꾼 매출 정산 프로그램 2.0을 같은 방식으로 빌드해 1.0과 비교합니다(`binaries/ex10-settlement/linux-x64-strip-v2/`, `make -C build settle2`). 21장의 업무 명세서(1.0 기준)는 `binaries/ex10-settlement/spec-1.0.txt`에 있습니다. 2.0 소스 `settle_v2.c`에는 바뀐 규칙이 표시되어 있으니 25장의 "원본 소스코드 공개" 단계 전에는 열지 마세요.

11단계(12장)는 4단계 할인 계산기 소스를 빌드 조건 하나씩 바꿔 만든 비교 세트입니다(`binaries/ex11-builds/`). 소스는 `answers/ex04-discount/shop.c`를 그대로 씁니다.

| 빌드 | 폴더 | 조건 |
|---|---|---|
| A | A-O0-g | 디버그 정보 포함(-g), 최적화 없음 |
| B | B-O0 | 디버그 정보 없음, 심볼 유지 (G: Linux x64 기준) |
| C | C-O0-strip | B에서 심볼 제거(strip) |
| D | D-O2 | -O2 |
| E | E-O3 | -O3 |
| F | ex04-discount/windows-x64 | Windows x64 PE |
| H | H-arm64-O0 | ARM64 Linux |

| 단계 | 예제 | 핵심 개념 |
|---:|---|---|
| 1 | Hello World | 문자열과 함수 |
| 2 | 사칙연산 계산기 | 조건문과 함수 |
| 3 | 성적 등급 계산기 | 비교와 분기 |
| 4 | 상품 할인 계산기 | 업무 규칙과 경계값 |
| 5 | CSV 통계 프로그램 | 반복문과 배열 |
| 6 | 고객 정보 관리 프로그램 | 구조체와 포인터 |
| 7 | 사용자 정의 파일 뷰어 | 바이너리 포맷 |
| 8 | 이미지 필터 | 픽셀과 메모리 처리 |
| 9 | 자체 제작 DLL·SO | 라이브러리와 API |
| 10 | 매출 정산 프로그램 | 복합 업무 로직 |
| 11 | 같은 프로그램의 여러 빌드 | 컴파일러 최적화 |
| 12 | 레거시 업무 시스템 | 종합 분석과 현대화 |

## 실습 환경

- Windows 11 + WSL2 Ubuntu 24.04, x86-64
- Ghidra 12.2 (JDK 25), REA 7.1.0, Claude Code
