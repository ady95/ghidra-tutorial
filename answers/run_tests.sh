#!/bin/sh
# 원본 바이너리의 동작을 기록한 검증 테스트. 각 줄: <바이너리> <인자> => <기대 출력에 포함될 문자열>
cd "$(dirname "$0")/../binaries" || exit 1
pass=0; fail=0
check() {
    bin=$1; shift; expect=$1; shift
    out=$("$bin" "$@" 2>&1)
    if printf '%s' "$out" | grep -qF -- "$expect"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $bin $* (expect: $expect)"; echo "$out"; fi
}
# 표준 입력으로 명령을 받는 프로그램용: <바이너리> <기대 문자열> <입력>
check_in() {
    bin=$1; expect=$2; input=$3
    out=$(printf "$input" | "$bin" 2>&1)
    if printf '%s' "$out" | grep -qF -- "$expect"; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $bin <<< $input (expect: $expect)"; echo "$out"; fi
}
H=ex01-hello/linux-x64/hello; C=ex02-calculator/linux-x64/calc
G=ex03-grade/linux-x64/grade;  S=ex04-discount/linux-x64/shop
U=ex06-customer/linux-x64/customer
T=ex10-settlement/linux-x64-strip/settle
V=ex07-viewer/linux-x64/catview; VS=ex07-viewer/samples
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
check_in $U "3 customers" "list\nquit\n"
check_in $U "1001 HongGildong       7200 G" "list\n"
check_in $U "1004 ParkMinji         5000 G" "add ParkMinji 5000\n"
check $T "rate     : 0%" 49999 card
check $T "rate     : 3%" 50000 card
check $T "fee      : 1213" 50000 card
check $T "rate     : 7%" 100000 card gold
check $T "discount : 9999" 142857 card gold
check $T "discount : 10000" 142858 card gold
check $T "rate     : 5%" 100000 point gold
check $T "fee      : 100" 3000 card
check $T "fee      : 300" 50000 bank silver
check $T "invalid amount" abc card
check $T "amount out of range" 0 card
check $T "unknown payment method" 5000 cash
check_in $U "1004 ParkMinji          999 B" "add ParkMinji 999\n"
check_in $U "1002 KimCheolsu        1500 S" "find KimCheolsu\n"
check_in $U "not found: Nobody" "find Nobody\n"
check_in $U "1004 ABCDEFGHIJKLMNO     10 B" "add ABCDEFGHIJKLMNOPQRST 10\n"
check_in $U "cannot add: list is full" "add A 1\nadd B 1\nadd C 1\nadd D 1\nadd E 1\nadd F 1\n"
# 12장 빌드 비교 세트: 빌드 조건이 달라도 업무 규칙은 같아야 한다 (H-arm64는 x86-64에서 실행 불가라 제외)
for b in A-O0-g B-O0 C-O0-strip D-O2 E-O3; do
    check ex11-builds/$b/shop "rate     : 7%" 50000 member
    check ex11-builds/$b/shop "rate     : 5%" 100000
done
check $V "title   : WINTER SALE 2026" $VS/winter.cat
check $V "[4] id=1004 etc     12345 sale=11106  겨울 담요" $VS/winter.cat
check $V "total   : 40206" $VS/winter.cat
check $V "total   : 25290" $VS/spring.cat
check $V "Usage:"
check $V "Error: cannot open" $VS/none.cat
check $V "Error: not a catalog file" $V
echo "passed: $pass, failed: $fail"
[ "$fail" -eq 0 ]
