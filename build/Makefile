# 실습 예제 빌드 (WSL2 Ubuntu 24.04, GCC)
# 사용: make -C build test   (저장소 루트에서, 커밋된 바이너리로 테스트만 실행)
#       make -C build all    (소스에서 다시 빌드 — 컴파일러 버전이 다르면 해시가 달라질 수 있음)
#
# 기본 빌드(linux-x64): 최적화 없음(-O0), 디버그 정보 없음, 심볼 유지.
# 12장에서 다루는 빌드 A~H 비교용 빌드는 이후 추가한다.

CC      := gcc
CFLAGS  := -O0 -fno-stack-protector -Wall
ROOT    := ..
OUT     := $(ROOT)/binaries

EXAMPLES := ex01-hello/hello ex02-calculator/calc ex03-grade/grade ex04-discount/shop

all: $(foreach e,$(EXAMPLES),$(OUT)/$(dir $(e))linux-x64/$(notdir $(e)))
	@cd $(OUT) && sha256sum */linux-x64/* > SHA256SUMS
	@$(CC) --version | head -1 > $(OUT)/COMPILER.txt
	@echo "CFLAGS: $(CFLAGS)" >> $(OUT)/COMPILER.txt
	@cat $(OUT)/SHA256SUMS

$(OUT)/%/linux-x64/hello: $(ROOT)/answers/%/hello.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/calc:  $(ROOT)/answers/%/calc.c  ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/grade: $(ROOT)/answers/%/grade.c ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<
$(OUT)/%/linux-x64/shop:  $(ROOT)/answers/%/shop.c  ; @mkdir -p $(@D) && $(CC) $(CFLAGS) -o $@ $<

test:
	@sh $(ROOT)/answers/run_tests.sh

clean:
	rm -rf $(OUT)/ex*

.PHONY: all test clean
