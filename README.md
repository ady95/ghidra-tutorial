# AI 에이전트 시대의 Ghidra 따라하기 — 실습 예제

위키독스 책 [《AI 에이전트 시대의 Ghidra 따라하기》](https://wikidocs.net/book/22633)의 실습 예제 저장소입니다.

예제는 모두 저자가 직접 작성한 교육용 프로그램이며, 분석과 배포에 제한이 없습니다.

## 저장소 구성

```
ghidra-tutorial/
├── binaries/    분석용 바이너리 (장별·빌드 조건별), SHA256SUMS, COMPILER.txt
├── answers/     원본 소스코드와 검증 테스트 (정답)
├── scripts/     Ghidra Script, PyGhidra, Headless 자동화 스크립트, 검증 도구
│   ├── ghidra/    Headless용 Ghidra Script (8장부터)
│   ├── python/    실행 중인 프로그램 관찰 등 Python 도구 (10장부터)
│   ├── pyghidra/  PyGhidra 스크립트 (27장)
│   └── headless/  Headless 일괄 분석 도구 (28장)
├── agent-template/ 역공학 에이전트 작업 폴더 틀 (29장)
└── build/       Makefile (WSL2 Ubuntu에서 make -C build test)
```

**정답을 먼저 보지 마세요.** 각 장의 "원본 소스코드 공개" 단계 전까지는 `binaries/`만 분석합니다. AI 에이전트에게 분석을 맡길 때도 `answers/` 폴더는 작업 범위에서 빼 주세요. 에이전트가 정답을 미리 읽으면 분석 연습이 되지 않습니다.

## 실습 예제

1~12단계 예제를 모두 제공합니다(6단계 고객 정보 관리 프로그램은 10장과 18장, 7단계 파일 뷰어는 22장, 8단계 이미지 필터는 23장, 9단계 공유 라이브러리는 24장, 10단계 매출 정산 프로그램은 21장과 25장, 12단계 레거시 업무 시스템은 32장에서 사용). 5단계 CSV 통계 프로그램은 본문에서 쓰지 않고 부록C의 추가 연습으로 제공합니다(`binaries/ex05-csvstat/`, `make -C build csvstat`). 샘플 CSV 생성기는 `answers/ex05-csvstat/mkcsv.py`입니다. 예제의 고객 데이터는 모두 가상입니다.

기본 빌드는 `binaries/exNN-*/linux-x64/`에 있습니다. 2단계 계산기는 7장 실습용으로 정적 링크하고 심볼을 제거한 빌드(`linux-x64-static/`)도 함께 제공합니다. 1단계 Hello World(9장)와 4단계 할인 계산기(11장)는 같은 소스를 MinGW-w64로 빌드한 Windows PE(`windows-x64/`)도 제공합니다.

7단계 사용자 정의 파일 뷰어(22장)는 독자 포맷(.cat) 샘플 파일을 함께 제공합니다(`binaries/ex07-viewer/samples/`, `make -C build viewer`). 샘플 생성기 `answers/ex07-viewer/mkcat.py`는 포맷을 그대로 드러내므로 정답에 둡니다.

8단계 이미지 필터(23장)는 흑백 PGM 샘플 이미지를 함께 제공합니다(`binaries/ex08-filter/samples/`, `make -C build filter`). 생성기는 `answers/ex08-filter/mkpgm.py`입니다.

9단계 공유 라이브러리(24장)는 Linux용 `libpoint.so`와 Windows용 `point.dll`을 같은 소스로 빌드했습니다(`make -C build library`). 헤더 파일 `point.h`는 API의 정답이므로 `answers/ex09-library/`에 둡니다.

10단계 매출 정산 프로그램(21장)은 "소스코드가 사라진 업무 프로그램"을 흉내 내려고 심볼을 제거한 빌드만 제공합니다(`binaries/ex10-settlement/linux-x64-strip/`, `make -C build settle`).

25장에서는 업무 규칙을 바꾼 매출 정산 프로그램 2.0을 같은 방식으로 빌드해 1.0과 비교합니다(`binaries/ex10-settlement/linux-x64-strip-v2/`, `make -C build settle2`). 21장의 업무 명세서(1.0 기준)는 `binaries/ex10-settlement/spec-1.0.txt`에 있습니다. 2.0 소스 `settle_v2.c`에는 바뀐 규칙이 표시되어 있으니 25장의 "원본 소스코드 공개" 단계 전에는 열지 마세요.

11단계(12장)는 4단계 할인 계산기 소스를 빌드 조건 하나씩 바꿔 만든 비교 세트입니다(`binaries/ex11-builds/`). 소스는 `answers/ex04-discount/shop.c`를 그대로 씁니다.

30장의 매장 일 마감 프로그램(`binaries/ex30-daily/`)은 단계 예제가 아니라 AI와 Ghidra가 틀리기 쉬운 지점을 모은 장 전용 예제입니다. 같은 소스를 GCC -O0, GCC -O2, Clang -O0으로 빌드하고 심볼을 제거했습니다(`make -C build daily`). Clang -O0 빌드는 Ghidra 12.2의 점프 테이블 누락(ghidra-9996)을 일부러 재현합니다. 판매기록 샘플 `answers/ex30-daily/sales-0612.txt`는 파일 형식을 드러내므로 정답에 둡니다.

12단계 레거시 업무 시스템(32장)은 가상의 수도 요금 청구 프로그램 wbill입니다. "소스는 사라지고 프로그램과 데이터만 남은" 상황을 흉내 내려고 GCC -O2로 빌드하고 심볼을 제거했으며(`binaries/ex12-legacy/linux-x64-O2-strip/wbill`), 운영 중이던 고객 파일과 검침 파일(`binaries/ex12-legacy/data/`)을 함께 둡니다(`make -C build legacy`). 데이터는 모두 가상이고 `answers/ex12-legacy/mkdata.py`로 만들었습니다. 소스 `answers/ex12-legacy/wbill.c`는 32-5의 "원본 소스코드 공개" 단계 전에는 열지 마세요.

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

## 스크립트 (26장부터)

`scripts/ghidra/`의 Ghidra Script는 Script Manager(GUI)와 Headless 양쪽에서 실행할 수 있습니다. GUI에서 쓰려면 파일을 `~/ghidra_scripts`에 복사하거나 Script Manager의 Script Directories에 이 폴더를 추가합니다.

| 파일 | 장 | 용도 |
|---|---|---|
| ghidra/ApiTour.java | 26 | 자주 쓰는 Ghidra API를 한 번씩 불러 본다 (ex11 C-O0-strip shop 기준 주소) |
| ghidra/ch26-v1/FuncReport.java | 26 | Claude Code가 처음 작성한 함수·문자열·참조 보고서 스크립트 (검토 전) |
| ghidra/FuncReport.java | 26 | 검토 의견 세 가지를 반영한 최종본 |
| python/check_funcreport.py | 26 | FuncReport 보고서를 nm·objdump·readelf 결과와 대조 |

```bash
mkdir -p /tmp/p26
~/tools/ghidra_12.2_PUBLIC/support/analyzeHeadless /tmp/p26 p \
  -import binaries/ex11-builds/B-O0/shop -deleteProject \
  -scriptPath scripts/ghidra -postScript FuncReport.java /tmp/report.md
python3 scripts/python/check_funcreport.py /tmp/report.md binaries/ex11-builds/B-O0/shop
```

`scripts/pyghidra/`는 PyGhidra(Ghidra 12.2에 들어 있는 3.2.0)로 실행하는 Python 스크립트입니다(27장). 가상 환경에 설치 폴더의 패키지를 오프라인으로 설치해 씁니다.

| 파일 | 장 | 용도 |
|---|---|---|
| pyghidra/hello_pyghidra.py | 27 | 바이너리를 가져와 분석하고 이름 없는 함수를 출력하는 첫 예제 |
| pyghidra/count_functions.py | 27 | Script Manager와 `pyghidraRun -H`에서 쓰는 Python GhidraScript |
| pyghidra/ch27-v1/export_analysis.py | 27 | Claude Code가 처음 작성한 JSON·CSV 내보내기 스크립트 (짧은 문자열 수정 전) |
| pyghidra/export_analysis.py | 27 | 명령이 참조하는 짧은 문자열을 정의하도록 고친 최종본 |
| pyghidra/callgraph.py | 27 | 내보낸 functions.json·calls.csv로 호출 그래프(DOT·SVG·Mermaid)를 그린다 |
| python/check_export.py | 27 | 내보낸 CSV를 nm·objdump·readelf 결과와 대조 |

```bash
python3 -m venv ~/venvs/pyghidra
~/venvs/pyghidra/bin/python -m pip install --no-index \
  -f ~/tools/ghidra_12.2_PUBLIC/Ghidra/Features/PyGhidra/pypkg/dist pyghidra
export GHIDRA_INSTALL_DIR=~/tools/ghidra_12.2_PUBLIC
~/venvs/pyghidra/bin/python scripts/pyghidra/export_analysis.py \
  binaries/ex08-filter/linux-x64/imgfilter /tmp/out-img
python3 scripts/python/check_export.py /tmp/out-img binaries/ex08-filter/linux-x64/imgfilter
python3 scripts/pyghidra/callgraph.py /tmp/out-img --root main
```

28장은 Headless Analyzer로 여러 빌드를 한 번에 분석합니다. `scripts/ghidra/`의 세 스크립트는 analyzeHeadless 옵션 설명용이고, `scripts/headless/`는 Claude Code가 작성한 일괄 분석 도구입니다.

| 파일 | 장 | 용도 |
|---|---|---|
| ghidra/BuildSummary.java | 28 | 프로그램 요약 한 줄(언어, 함수 수, 시간 초과 여부)을 출력하고 CSV에 덧붙인다 (HeadlessScript) |
| ghidra/SetAnalysisOptions.java | 28 | -preScript로 "옵션 이름=값" 인수를 받아 분석 옵션을 바꾼다 |
| ghidra/DumpAnalysisOptions.java | 28 | 적용된 분석 옵션 전체와 기본값 여부를 파일로 쓴다 |
| headless/ch28-v1/ | 28 | 첫 버전: run_batch.sh, ExportBuildJson.java, compare.py (out/ 하나만 남김) |
| headless/ch28/ | 28 | 최종본: 실행마다 runs/<실행 ID>에 결과·로그·manifest.json 보관, --option, diff_runs.py |

```bash
mkdir -p ~/work/m28/proj ~/work/m28/out
~/tools/ghidra_12.2_PUBLIC/support/analyzeHeadless ~/work/m28/proj builds \
  -import binaries/ex11-builds binaries/ex04-discount/windows-x64/shop.exe -recursive \
  -scriptPath scripts/ghidra -postScript BuildSummary.java ~/work/m28/out/run.csv

# 일괄 분석 도구: bins/<빌드 이름>/ 아래에 실행 파일을 두고 실행합니다.
cp -r scripts/headless/ch28 ~/work/ex28 && mkdir -p ~/work/ex28/bins
for b in A-O0-g B-O0 C-O0-strip D-O2 E-O3 H-arm64-O0; do
  mkdir -p ~/work/ex28/bins/$b && cp binaries/ex11-builds/$b/shop ~/work/ex28/bins/$b/
done
mkdir -p ~/work/ex28/bins/F-win-x64 && cp binaries/ex04-discount/windows-x64/shop.exe ~/work/ex28/bins/F-win-x64/
cd ~/work/ex28
./run_batch.sh --run-id r1-default
./run_batch.sh --run-id r2-paramid --option "Decompiler Parameter ID=true"
./diff_runs.py runs/r1-default runs/r2-paramid
```

## 에이전트 작업 폴더 틀 (29장)

`agent-template/`은 29장에서 만든 역공학 에이전트의 설정입니다. 작업 폴더에 복사해 씁니다.

| 파일 | 내용 |
|---|---|
| `CLAUDE.md` | 분석 지침: 작업 범위, 근거 주소와 관찰·추론·미확인 표기, 세는 규칙, 보고 형식 |
| `.claude/skills/business-rules/` | 업무 규칙 복원 스킬(`/business-rules <바이너리>`)과 보고서 틀 |
| `mcp/re_lab.py` | MCP 서버 re-lab. `run_cases`(시험표 실행·비교), `check_addresses`(objdump로 근거 주소 확인) |
| `mcp/test_client.py` | MCP SDK 클라이언트로 두 도구를 호출해 보는 시험 |
| `mcp/probe.c` | 격리 확인용 프로그램(네트워크 접속·파일 쓰기·시간 끌기 시도) |
| `.mcp.json` | 작업 폴더에서 re-lab을 연결하는 프로젝트 범위 설정 |

```bash
python3 -m venv ~/venvs/mcp && ~/venvs/mcp/bin/pip install "mcp==2.3.0"
mkdir -p ~/work/ex29e/bins ~/work/ex29e/reports ~/work/ex29e/tmp
cp -r agent-template/CLAUDE.md agent-template/.claude agent-template/.mcp.json ~/work/ex29e/
cp binaries/ex10-settlement/linux-x64-strip-v2/settle ~/work/ex29e/bins/
cd ~/work/ex29e && ~/venvs/mcp/bin/python ~/ghidra-tutorial/agent-template/mcp/test_client.py
```

`run_cases`는 `unshare -rnm`으로 네트워크를 끊고 작업 폴더를 읽기 전용으로 마운트한 뒤 임시 폴더에서 대상을 실행합니다. 작업 폴더 밖(홈 폴더, /tmp)의 파일 쓰기와 CPU·메모리 사용은 막지 않으므로 악성코드 실행용 격리 환경이 아닙니다.

## 분석 보고서 검증 도구 (31장)

`scripts/verify/`는 AI가 쓴 분석 보고서를 점검하는 도구입니다. 표준 라이브러리와 binutils(objdump)만 씁니다.

| 파일 | 용도 |
|---|---|
| verify/tag_check.py | 보고서의 [관찰]/[추론]/[미확인] 주장을 세고, 주소 없는 주장·추측 어미가 들어간 관찰·태그 충돌을 표시 |
| verify/addr_check.py | 보고서의 0x 주소가 명령 시작, 문자열 시작, 데이터 영역 중 어디를 가리키는지 분류 (Ghidra 기준 주소 0x100000) |
| verify/diff_test.py | 무작위 판매기록으로 ex30-daily 바이너리와 `model.py`의 `run(text)` 결과를 비교하고, 불일치 입력을 줄여 반례로 출력 |

```bash
B=binaries/ex30-daily/linux-x64-O2-strip/daily
python3 scripts/verify/tag_check.py report.md
python3 scripts/verify/addr_check.py $B report.md
python3 scripts/verify/diff_test.py $B model.py 2000 31
```

원본 소스를 그대로 옮긴 기준 모델 `answers/ex30-daily/ref_model.py`(diff_test.py 자체 검증용)와 규칙 하나씩을 틀리게 바꾼 돌연변이 검사 `answers/ex30-daily/mutate.py`는 정답 폴더에 있습니다.

## 재구현 비교 도구 (32장)

| 파일 | 용도 |
|---|---|
| verify/diff_wbill.py | wbill 원본과 Python 재구현을 고정 경계 시험과 무작위 입력으로 실행해 종료 코드, stdout, stderr, CSV를 바이트 단위로 비교. `--edge 0.3`이면 30%를 극단 입력(부호·큰 수·긴 줄, 이상한 청구 월, 한글 이름, 깨진 머리, 잘못된 인자)으로 만듦 |
| ghidra/WbillStructs.java | AI가 복원한 고객 파일 구조체(wbill_header, wbill_customer)를 Raw Binary로 가져온 customers.dat에 적용 |

```bash
B=binaries/ex12-legacy/linux-x64-O2-strip/wbill
python3 scripts/verify/diff_wbill.py $B ~/work/ex32-py/wbill.py 2000 32
python3 scripts/verify/diff_wbill.py $B ~/work/ex32-py/wbill.py 2000 32 --edge 0.3
```

원본 소스를 그대로 옮긴 기준 구현 `answers/ex12-legacy/ref_wbill.py`(diff_wbill.py 자체 검증용)와 돌연변이 검사 `answers/ex12-legacy/mutate_wbill.py`는 정답 폴더에 있습니다.

## 부록 스크립트

| 파일 | 부록 | 용도 |
|---|---|---|
| ghidra/PcodeDump.java | A | 주소 구간의 raw P-code, 디컴파일 후 High P-code, 해당 C 의사코드 줄을 파일로 출력 (Claude Code 작성) |
| debug/summer.gdb | B | wbill의 적재 주소(PIE base)를 찾아 여름 요금 구간(0x101b45, 0x101b5e)에 dprintf를 걸고 EDX·EAX를 출력 |

```bash
mkdir -p /tmp/pa
~/tools/ghidra_12.2_PUBLIC/support/analyzeHeadless /tmp/pa p \
  -import binaries/ex12-legacy/linux-x64-O2-strip/wbill -deleteProject \
  -scriptPath scripts/ghidra -postScript PcodeDump.java 0x101b45 0x101b5e /tmp/pcode.txt

# 부록B (gdb 필요: sudo apt install gdb)
B=binaries/ex12-legacy
gdb -q -batch -x scripts/debug/summer.gdb --args $B/linux-x64-O2-strip/wbill \
  bill $B/data/customers.dat $B/data/readings-202611.txt 202607
```

## 실습 환경

- Windows 11 + WSL2 Ubuntu 24.04, x86-64
- Ghidra 12.2 (JDK 25), REA 7.1.0, Claude Code
