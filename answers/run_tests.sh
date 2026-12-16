#!/bin/sh
# 원본 바이너리의 동작을 기록한 검증 테스트. 각 줄: <바이너리> <인자> => <기대 출력에 포함될 문자열>
cd "$(dirname "$0")/../binaries" || exit 1
pass=0; fail=0
check() {
    bin=$1; shift; expect=$1; shift
    out=$("$bin" "$@" 2>&1)
    if printf '%s' "$out" | grep -qF -- "$expect"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $bin $* (expect: $expect)"; echo "$out"; fi
}
H=ex01-hello/linux-x64/hello; C=ex02-calculator/linux-x64/calc
G=ex03-grade/linux-x64/grade;  S=ex04-discount/linux-x64/shop
check $H "Hello, Ghidra!"
check $H "Hello, WSL!" WSL
check $C "Result: 42" 12 + 30
check $C "Result: -18" 12 - 30
check $C "Result: 360" 12 x 30
check $C "Result: 3" 10 / 3
check $C "division by zero" 10 / 0
check $G "score  90 -> A" 90
check $G "score  89 -> B" 89
check $G "score  59 -> F" 59
check $G "average 84 -> B" 90 79
check $S "rate     : 0%" 49999
check $S "rate     : 5%" 50000
check $S "rate     : 5%" 99999
check $S "rate     : 5%" 100000
check $S "rate     : 10%" 100001
check $S "rate     : 7%" 50000 member
check $S "rate     : 0%" 49999 member
check $S "discount : 2999" 59999
echo "passed: $pass, failed: $fail"
[ "$fail" -eq 0 ]
