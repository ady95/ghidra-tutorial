"""25장: 변경 보고서의 규칙을 Python으로 옮겨 settle 1.0, 2.0의 실제 출력과 대조한다.
사용: python3 check_settle_report.py <settle-1.0> <settle-2.0>"""
import random
import subprocess
import sys

METHODS = ["card", "bank", "point"]
GRADES = ["normal", "silver", "gold"]


def trunc10(v):
    """10원 미만을 0 쪽으로 버린다 (C의 정수 나눗셈과 같음)."""
    q = abs(v) // 10 * 10
    return q if v >= 0 else -q


def model(ver, amount, method, grade):
    """명세서(1.0)와 변경 보고서(2.0)의 규칙대로 계산한 출력값."""
    rate = 0
    if (amount >= 50000) if ver == 1 else (amount > 50000):
        rate = 3
    if amount >= 100000:
        rate = 5
    if ver == 2 and amount >= 300000:
        rate = 7
    if rate > 0 and method != "point":
        rate += {"normal": 0, "silver": 1, "gold": 2}[grade]
    discount = min(amount * rate // 100, 10000 if ver == 1 else 20000)
    pay = amount - discount
    if method == "card":
        fee = max((pay * (25 if ver == 1 else 22) + 500) // 1000, 100)
    elif method == "bank":
        fee = 300
    else:
        fee = 0
    settle = pay - fee if ver == 1 else trunc10(pay - fee)
    return (rate, discount, pay, fee, settle)


def run(binary, amount, method, grade):
    out = subprocess.run([binary, str(amount), method, grade],
                         capture_output=True, text=True).stdout
    v = {}
    for line in out.splitlines():
        key, _, val = line.partition(":")
        v[key.strip()] = int(val.strip().rstrip("%"))
    return (v["rate"], v["discount"], v["pay"], v["fee"], v["settle"])


def main():
    bins = {1: sys.argv[1], 2: sys.argv[2]}
    edges = [1, 2, 9, 10, 55, 99, 100, 101, 255, 299, 300, 301,
             4019, 4020, 4522, 4523, 4568, 4569, 49999, 50000, 50001,
             99999, 100000, 100001, 142857, 142858, 285714, 285715,
             299999, 300000, 300001, 333333, 333334, 9999999, 10000000]
    rng = random.Random(2026)
    amounts = edges + [rng.randint(1, 400000) for _ in range(300)] \
        + [rng.randint(1, 10000000) for _ in range(300)]
    for ver in (1, 2):
        ok = total = 0
        for amount in amounts:
            for method in METHODS:
                for grade in GRADES:
                    total += 1
                    want = model(ver, amount, method, grade)
                    got = run(bins[ver], amount, method, grade)
                    if want == got:
                        ok += 1
                    else:
                        print(f"{ver}.0 {amount} {method} {grade}: 모델 {want} 실제 {got}")
        print(f"{ver}.0 일치 {ok}/{total}")


main()
