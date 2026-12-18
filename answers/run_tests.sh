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
T=ex10-settlement/linux-x64-strip/settle; T2=ex10-settlement/linux-x64-strip-v2/settle
V=ex07-viewer/linux-x64/catview; VS=ex07-viewer/samples
L=ex09-library/linux-x64/libpoint.so; LP=../answers/ex09-library/check_point.py
F=ex08-filter/linux-x64/imgfilter; FS=ex08-filter/samples; FO=${TMPDIR:-/tmp}/imgfilter_test.pgm
# 출력 이미지의 바이트 하나를 확인: <파일> <오프셋> <기대값>
check_px() {
    v=$(od -An -tu1 -j "$2" -N1 "$1" | tr -d " ")
    if [ "$v" = "$3" ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "FAIL: $1 offset $2 = $v (expect: $3)"; fi
}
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
# 25장 2.0: 바뀐 규칙
check $T2 "rate     : 0%" 50000 card
check $T2 "rate     : 3%" 50001 card
check $T2 "fee      : 1067" 50001 card
check $T2 "settle   : 47430" 50001 card
check $T2 "rate     : 7%" 299999 card gold
check $T2 "discount : 20000" 300000 card gold
check $T2 "rate     : 7%" 300000 point gold
check $T2 "fee      : 100" 3000 card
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
check $F "after:  min=106 max=255 mean=180" $FS/scene.pgm $FO bright 40
check $F "after:  min=35 max=255 mean=147" $FS/scene.pgm $FO contrast 150
check $F "after:  min=1 max=189 mean=112" $FS/scene.pgm $FO invert
check $F "after:  min=66 max=251 mean=142" $FS/scene.pgm $FO blur
check $F "size: 16x16" $FS/ramp.pgm $FO contrast 150
check_px $FO 56 1
check $F "value out of range" $FS/scene.pgm $FO bright -300
check $F "unknown operation" $FS/scene.pgm $FO sharpen
check $F "not a P5 PGM file" $V $FO invert
check $F "Usage:"
rm -f $FO
# 24장 라이브러리: 정답 헤더대로 ctypes로 불러 확인
for e in "version 2.3.1" "earn 123456 -> 2469" "earn 10000000 -> 50000" "redeem 105 -> -2" \
         "balance -> 50009" "format -> 18 M1001 GOLD 50,009P" "strerror 7 -> unknown error"; do
    check python3 "$e" $LP $L
done
# 30장 일 마감: 세 빌드가 같은 결과를 내는지 확인
DS=../answers/ex30-daily/sales-0612.txt; DT=${TMPDIR:-/tmp}/daily_test.txt
for b in linux-x64-O0-strip linux-x64-O2-strip linux-x64-clang-O0-strip; do
    D=ex30-daily/$b/daily
    for e in "lines    : 8" "receipts : 3" "total    : 47105" "supply   : 42822" "vat      : 4283" "avg      : 15702" "max      : 32000 (A1002)"; do
        check $D "$e" $DS
    done
    check $D "sync: DAILY_SYNC_TOKEN not set, skipped" $DS --sync
    check $D "unknown option" $DS --upload
    check $D "cannot open" /nonexistent.txt
    check $D "Usage:"
    printf 'W X1 1 499\nW X2 1 500\n' > $DT
    check $D "total    : 1" $DT
    printf 'N A 1 10\n\n#\nV - 0 0\n' > $DT
    check $D "receipts : 1" $DT
done
rm -f $DT
# 32장 수도 요금 청구 프로그램 (12단계)
WB=ex12-legacy/linux-x64-O2-strip/wbill; WD=ex12-legacy/data
check $WB "file version 3, 15 customers, created 2026-10-31" list $WD/customers.dat
check $WB "checksum OK 5a5a3b37, 15 records" check $WD/customers.dat
check $WB "total charged 4,918,689" bill $WD/customers.dat $WD/readings-202611.txt 202611
check $WB "10010005  H   31   16,840   11,160   5,270         0    33,070  ROLL" bill $WD/customers.dat $WD/readings-202611.txt 202611
check $WB "total charged 4,911,079" bill $WD/customers.dat $WD/readings-202611.txt 202607
check $WB "bad billing month 2026-11" bill $WD/customers.dat $WD/readings-202611.txt 2026-11
check $WB "cannot open nofile.dat" list nofile.dat
check $WB "usage: wbill list" bill
# 부록C 추가 연습: 5단계 CSV 통계
K=ex05-csvstat/linux-x64/csvstat; KS=ex05-csvstat/samples
check $K "rows 56  columns 5  skipped 1" $KS/bakery.csv
check $K "qty            56        716        2       24     12.8     13.0" $KS/bakery.csv
check $K "discount       56      -5500     -500        0    -98.2      0.0" $KS/bakery.csv
check $K "score           4        330       70       90     82.5     85.0" $KS/scores.csv
check $K "cannot open" /nonexistent.csv
check $K "usage: csvstat" 
echo "passed: $pass, failed: $fail"
[ "$fail" -eq 0 ]
