#!/usr/bin/env python3
"""기준 모델에 규칙 하나씩 틀린 돌연변이를 만들고, 테스트 묶음이 잡아내는지 센다.

사용법: python3 mutate.py <바이너리> <기준모델.py> <샘플파일> <무작위횟수>
"""
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts", "verify"))
import diff_test  # noqa: E402

MUTANTS = [
    ("W 반올림 없음", "return cdiv(qty * price + 500, 1000)", "return cdiv(qty * price, 1000)"),
    ("평균 버림", "cdiv(total + receipts // 2, receipts)", "cdiv(total, receipts)"),
    ("부가세 반올림", "supply = cdiv(total * 10, 11)", "supply = cdiv(total * 10 + 5, 11)"),
    ("C 수량 곱함", 'return -price\n', 'return -qty * price\n'),
    ("P 단가 사용", "return qty * 100", "return qty * price"),
    ("V 영수증 넘어 취소", "if len(sales) > start:\n                sales.pop()", "if sales:\n                sales.pop()"),
    ("# 줄 무시", 'if buf[0] in "\\n#":', 'if buf[0] == "#":\n            continue\n        if buf[0] == "\\n":'),
    ("종류만 있는 줄 버림", "if n < 1:", "if n < 2:"),
    ("255자 경계 없음", "def fgets_chunks(text, size=256):", "def fgets_chunks(text, size=100000):"),
    ("1000줄 제한 없음", "if len(sales) >= 1000:", "if len(sales) >= 10**9:"),
]


def make(src, old, new, dirpath, i):
    assert old in src, old
    path = os.path.join(dirpath, f"mut{i}.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(old, new, 1))
    return diff_test.load_model(path)


def main():
    binary, ref, sample, count = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    src = open(ref, encoding="utf-8").read()
    sample_text = open(sample, encoding="latin-1").read()
    rng = random.Random(31)
    texts = [diff_test.gen_text(rng) for _ in range(count)]
    big = "".join(f"N A{i} 1 1\n" for i in range(1001))
    with tempfile.TemporaryDirectory() as d:
        print(f"{'돌연변이':<16} 샘플1개  무작위{count}  +1001줄")
        for i, (name, old, new) in enumerate(MUTANTS):
            m = make(src, old, new, d, i)
            s = bool(diff_test.compare(binary, m, sample_text)[2])
            hits = sum(1 for t in texts if diff_test.compare(binary, m, t)[2])
            b = bool(diff_test.compare(binary, m, big)[2])
            print(f"{name:<16} {'잡음' if s else '놓침':<6} {hits:>5}건    {'잡음' if (hits or b) else '놓침'}")


if __name__ == "__main__":
    main()
