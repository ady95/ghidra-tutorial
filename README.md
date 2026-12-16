# AI 에이전트 시대의 Ghidra 따라하기 — 실습 예제

위키독스 책 [《AI 에이전트 시대의 Ghidra 따라하기》](https://wikidocs.net/book/22633)의 실습 예제 저장소입니다.

예제는 모두 저자가 직접 작성한 교육용 프로그램이며, 분석과 배포에 제한이 없습니다.

## 저장소 구성

```
ghidra-tutorial/
├── binaries/    분석용 바이너리 (장별·빌드 조건별), SHA256SUMS, COMPILER.txt
├── answers/     원본 소스코드와 검증 테스트 (정답)
├── scripts/     Ghidra Script, PyGhidra, Headless 자동화 스크립트
│   └── ghidra/  Headless용 Ghidra Script (8장부터)
└── build/       Makefile (WSL2 Ubuntu에서 make -C build test)
```

**정답을 먼저 보지 마세요.** 각 장의 "원본 소스코드 공개" 단계 전까지는 `binaries/`만 분석합니다. AI 에이전트에게 분석을 맡길 때도 `answers/` 폴더는 작업 범위에서 빼 주세요. 에이전트가 정답을 미리 읽으면 분석 연습이 되지 않습니다.

## 실습 예제

현재 1~4단계 예제를 제공합니다. 나머지는 집필 진행에 맞춰 추가합니다.

기본 빌드는 `binaries/exNN-*/linux-x64/`에 있습니다. 2단계 계산기는 7장 실습용으로 정적 링크하고 심볼을 제거한 빌드(`linux-x64-static/`)도 함께 제공합니다. 1단계 Hello World는 9장 실습용으로 같은 소스를 MinGW-w64로 빌드한 Windows PE(`windows-x64/hello.exe`)도 제공합니다.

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
