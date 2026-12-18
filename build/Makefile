# 실습 예제 빌드 (WSL2 Ubuntu 24.04, GCC)
# 사용: make -C build test   (저장소 루트에서, 커밋된 바이너리로 테스트만 실행)
#       make -C build all    (소스에서 다시 빌드 — 컴파일러 버전이 다르면 해시가 달라질 수 있음)
#
# 기본 빌드(linux-x64): 최적화 없음(-O0), 디버그 정보 없음, 심볼 유지.
# static: 07장 실습용. calc를 정적 링크하고 심볼을 제거한 빌드(linux-x64-static).
# windows: 09장·11장 실습용. hello와 shop을 MinGW-w64로 빌드한 PE(windows-x64). 빌드 시각을 넣지 않아 해시가 재현된다.
# viewer: 22장 실습용. 상품 카탈로그 뷰어(ex07-viewer)와 샘플 파일(samples/*.cat, answers/ex07-viewer/mkcat.py로 생성).
# filter: 23장 실습용. 흑백 이미지 필터(ex08-filter)와 샘플 PGM(samples/*.pgm, answers/ex08-filter/mkpgm.py로 생성).
# library: 24장 실습용. 회원 포인트 라이브러리(ex09-library)를 공유 라이브러리로 빌드. 내부 함수는 숨기고 strip.
#          linux-x64/libpoint.so(-fvisibility=hidden, SONAME libpoint.so.2), windows-x64/point.dll(MinGW-w64).
# settle: 21장 실습용. 매출 정산 프로그램(ex10-settlement)을 심볼을 제거해 빌드(linux-x64-strip).
# settle2: 25장 실습용. 업무 규칙을 바꾼 매출 정산 프로그램 2.0(settle_v2.c)을 같은 방식으로 빌드(linux-x64-strip-v2).
# daily: 30장 실습용. 매장 일 마감 프로그램(ex30-daily)을 GCC -O0, GCC -O2, Clang -O0으로 빌드하고 심볼 제거.
#        Clang -O0 빌드는 Ghidra 12.2의 점프 테이블 누락(ghidra-9996)을 일부러 재현한다.
# csvstat: 부록C 추가 연습용. 5단계 CSV 통계 프로그램(ex05-csvstat)과 샘플 CSV(samples/*.csv, answers/ex05-csvstat/mkcsv.py로 생성).
# legacy: 32장 실습용. 수도 요금 청구 프로그램(ex12-legacy)을 GCC -O2로 빌드하고 심볼 제거. 샘플 데이터는 mkdata.py로 생성(data/).
# builds: 12장 실습용. 할인 계산기(ex04 shop.c)를 조건 하나씩 바꿔 빌드한 비교 세트(ex11-builds).
#         F(Windows x64)는 ex04-discount/windows-x64/shop.exe, G(Linux x64)는 B와 같다.

CC      := gcc
CFLAGS  := -O0 -fno-stack-protector -Wall
WINCC   := x86_64-w64-mingw32-gcc
ROOT    := ..
OUT     := $(ROOT)/binaries

EXAMPLES := ex01-hello/hello ex02-calculator/calc ex03-grade/grade ex04-discount/shop ex05-csvstat/csvstat ex06-customer/customer ex07-viewer/catview ex08-filter/imgfilter

all: $(foreach e,$(EXAMPLES),$(OUT)/$(dir $(e))linux-x64/$(notdir $(e)))
	@cd $(OUT) && sha256sum */linux-x64*/* */windows-x64/* ex11-builds/*/* > SHA256SUMS
	@$(CC) --version | head -1 > $(OUT)/COMPILER.txt
	@echo "CFLAGS: $(CFLAGS)" >> $(OUT)/COMPILER.txt
	@cat $(OUT)/SHA256SUMS

$(OUT)/%/linux-x64/hello: $(ROOT)/answers/%/hello.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/calc:  $(ROOT)/answers/%/calc.c  ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/grade: $(ROOT)/answers/%/grade.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/shop:  $(ROOT)/answers/%/shop.c  ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/csvstat: $(ROOT)/answers/%/csvstat.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/customer: $(ROOT)/answers/%/customer.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/catview: $(ROOT)/answers/%/catview.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/imgfilter: $(ROOT)/answers/%/imgfilter.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<

csvstat: $(OUT)/ex05-csvstat/linux-x64/csvstat
	python3 $(ROOT)/answers/ex05-csvstat/mkcsv.py $(OUT)/ex05-csvstat/samples
	@cd $(OUT) && sha256sum ex05-csvstat/linux-x64/csvstat ex05-csvstat/samples/*

viewer: $(OUT)/ex07-viewer/linux-x64/catview
	python3 $(ROOT)/answers/ex07-viewer/mkcat.py $(OUT)/ex07-viewer/samples
	@cd $(OUT) && sha256sum ex07-viewer/linux-x64/catview ex07-viewer/samples/*

filter: $(OUT)/ex08-filter/linux-x64/imgfilter
	python3 $(ROOT)/answers/ex08-filter/mkpgm.py $(OUT)/ex08-filter/samples
	@cd $(OUT) && sha256sum ex08-filter/linux-x64/imgfilter ex08-filter/samples/*

LIBSRC := $(ROOT)/answers/ex09-library/point.c

library: $(OUT)/ex09-library/linux-x64/libpoint.so $(OUT)/ex09-library/windows-x64/point.dll
	@cd $(OUT) && sha256sum ex09-library/*/*

$(OUT)/ex09-library/linux-x64/libpoint.so: $(LIBSRC) $(ROOT)/answers/ex09-library/point.h
	@mkdir -p $(@D) && $(CC) $(CFLAGS) -fPIC -shared -fvisibility=hidden -Wl,-soname,libpoint.so.2 -o $@ $(LIBSRC) && strip --strip-unneeded $@

$(OUT)/ex09-library/windows-x64/point.dll: $(LIBSRC) $(ROOT)/answers/ex09-library/point.h
	@mkdir -p $(@D) && $(WINCC) $(CFLAGS) -shared -Wl,--no-insert-timestamp -s -o $@ $(LIBSRC)

static: $(OUT)/ex02-calculator/linux-x64-static/calc
	@cd $(OUT) && sha256sum ex02-calculator/linux-x64-static/calc

$(OUT)/ex02-calculator/linux-x64-static/calc: $(ROOT)/answers/ex02-calculator/calc.c
	@mkdir -p $(@D) && $(CC) $(CFLAGS) -static -o $@ $< && strip $@

settle: $(OUT)/ex10-settlement/linux-x64-strip/settle
	@cd $(OUT) && sha256sum ex10-settlement/linux-x64-strip/settle

settle2: $(OUT)/ex10-settlement/linux-x64-strip-v2/settle
	@cd $(OUT) && sha256sum ex10-settlement/linux-x64-strip-v2/settle

$(OUT)/ex10-settlement/linux-x64-strip-v2/settle: $(ROOT)/answers/ex10-settlement/settle_v2.c
	@mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $< && strip $@

$(OUT)/ex10-settlement/linux-x64-strip/settle: $(ROOT)/answers/ex10-settlement/settle.c
	@mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $< && strip $@

windows: $(OUT)/ex01-hello/windows-x64/hello.exe $(OUT)/ex04-discount/windows-x64/shop.exe
	@cd $(OUT) && sha256sum */windows-x64/*

$(OUT)/ex01-hello/windows-x64/hello.exe: $(ROOT)/answers/ex01-hello/hello.c
	@mkdir -p $(@D) && $(WINCC) $(CFLAGS) -Wl,--no-insert-timestamp -o $@ $<

$(OUT)/ex04-discount/windows-x64/shop.exe: $(ROOT)/answers/ex04-discount/shop.c
	@mkdir -p $(@D) && $(WINCC) $(CFLAGS) -Wl,--no-insert-timestamp -o $@ $<

DAILY := $(ROOT)/answers/ex30-daily/daily.c
D30   := $(OUT)/ex30-daily

daily: $(DAILY)
	@mkdir -p $(D30)/linux-x64-O0-strip $(D30)/linux-x64-O2-strip $(D30)/linux-x64-clang-O0-strip
	$(CC) $(CFLAGS) -o $(D30)/linux-x64-O0-strip/daily $(DAILY) && strip $(D30)/linux-x64-O0-strip/daily
	$(CC) $(filter-out -O0,$(CFLAGS)) -O2 -o $(D30)/linux-x64-O2-strip/daily $(DAILY) && strip $(D30)/linux-x64-O2-strip/daily
	clang $(CFLAGS) -o $(D30)/linux-x64-clang-O0-strip/daily $(DAILY) && strip $(D30)/linux-x64-clang-O0-strip/daily
	@cd $(OUT) && sha256sum ex30-daily/*/daily

LEGACY := $(ROOT)/answers/ex12-legacy
L12    := $(OUT)/ex12-legacy

legacy: $(LEGACY)/wbill.c $(LEGACY)/mkdata.py
	@mkdir -p $(L12)/linux-x64-O2-strip
	$(CC) $(filter-out -O0,$(CFLAGS)) -O2 -o $(L12)/linux-x64-O2-strip/wbill $(LEGACY)/wbill.c && strip $(L12)/linux-x64-O2-strip/wbill
	python3 $(LEGACY)/mkdata.py $(L12)/data
	@cd $(OUT) && sha256sum ex12-legacy/linux-x64-O2-strip/wbill ex12-legacy/data/*

SHOP := $(ROOT)/answers/ex04-discount/shop.c
B11  := $(OUT)/ex11-builds
ARMCC := aarch64-linux-gnu-gcc

builds: $(SHOP)
	@mkdir -p $(B11)/A-O0-g $(B11)/B-O0 $(B11)/C-O0-strip $(B11)/D-O2 $(B11)/E-O3 $(B11)/H-arm64-O0
	$(CC) $(CFLAGS) -g -o $(B11)/A-O0-g/shop $(SHOP)
	$(CC) $(CFLAGS) -o $(B11)/B-O0/shop $(SHOP)
	cp $(B11)/B-O0/shop $(B11)/C-O0-strip/shop && strip $(B11)/C-O0-strip/shop
	$(CC) $(filter-out -O0,$(CFLAGS)) -O2 -o $(B11)/D-O2/shop $(SHOP)
	$(CC) $(filter-out -O0,$(CFLAGS)) -O3 -o $(B11)/E-O3/shop $(SHOP)
	$(ARMCC) $(CFLAGS) -o $(B11)/H-arm64-O0/shop $(SHOP)
	@cd $(OUT) && sha256sum ex11-builds/*/*

test:
	@sh $(ROOT)/answers/run_tests.sh

clean:
	rm -rf $(OUT)/ex*

.PHONY: all static csvstat viewer filter library settle settle2 daily legacy windows builds test clean
