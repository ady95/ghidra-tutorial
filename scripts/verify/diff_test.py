#!/usr/bin/env python3
"""차분 테스트: 바이너리와 model.py(run 함수)의 결과를 무작위 입력으로 비교한다.

사용법: python3 diff_test.py <바이너리> <model.py> <횟수> [시드]
"""
import importlib.util
import os
import random
import subprocess
import sys
import tempfile

FIELDS = ["lines", "receipts", "total", "supply", "vat", "avg", "max_amount", "max_code"]


def parse_binary(binary, text):
    with tempfile.NamedTemporaryFile("wb", suffix=".txt", delete=False) as f:
        f.write(text.encode("latin-1"))
        path = f.name
    try:
        p = subprocess.run([binary, path], capture_output=True, timeout=10)
    finally:
        os.unlink(path)
    out = p.stdout.decode("latin-1")
    err = p.stderr.decode("latin-1")
    res = {k: None for k in FIELDS}
    res["exit"] = p.returncode
    res["error_to"] = "stderr" if err.strip() else None
    for line in out.splitlines():
        if ":" not in line:
            continue
        key, val = [x.strip() for x in line.split(":", 1)]
        if key == "max":
            amount, code = val.split(" ", 1)
            res["max_amount"] = int(amount)
            res["max_code"] = code.strip("()")
        elif key in FIELDS:
            res[key] = int(val)
    return res


def load_model(path):
    spec = importlib.util.spec_from_file_location("model", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gen_line(rng):
    r = rng.random()
    if r < 0.08:
        return ""                                    # 빈 줄
    if r < 0.12:
        return "# memo"                              # 주석처럼 보이는 줄
    kind = rng.choice("NNNNWWRRCPPVVX")
    code = "".join(rng.choice("ABCDEFG0123456789") for _ in range(rng.choice([2, 4, 5, 6, 6, 7, 8])))
    qty = rng.choice([0, 1, 2, 3, 10, 350, 1250, rng.randint(-5, 2000)])
    price = rng.choice([0, 100, 990, 1500, 3000, 12900, rng.randint(0, 50000)])
    r = rng.random()
    if r < 0.05:
        return kind                                  # 종류만 있는 줄
    if r < 0.10:
        return f"{kind} {code}"                      # 수량·단가 없음
    if r < 0.13:
        return "  " + f"{kind} {code} {qty} {price}"  # 앞 공백
    if r < 0.15:
        return " " * rng.randint(240, 270) + f"{kind} {code} {qty} {price}"  # 긴 줄
    return f"{kind} {code} {qty} {price}"


def gen_text(rng):
    n = rng.randint(0, 25)
    lines = [gen_line(rng) for _ in range(n)]
    eol = "\r\n" if rng.random() < 0.05 else "\n"
    text = eol.join(lines)
    if lines and rng.random() < 0.8:
        text += eol
    return text


def compare(binary, model, text):
    want = parse_binary(binary, text)
    try:
        got = model.run(text)
    except Exception as e:  # 모델이 죽으면 그것도 불일치다
        return want, {"crash": repr(e)}, ["crash"]
    diff = [k for k in ["exit", "error_to"] + FIELDS if got.get(k) != want.get(k)]
    return want, got, diff


def shrink(binary, model, text):
    """불일치가 유지되는 동안 줄을 하나씩 지운다."""
    lines = text.split("\n")
    changed = True
    while changed:
        changed = False
        for i in range(len(lines)):
            cand = "\n".join(lines[:i] + lines[i + 1:])
            if compare(binary, model, cand)[2]:
                lines = lines[:i] + lines[i + 1:]
                changed = True
                break
    return "\n".join(lines)


def main():
    binary, model_path, count = sys.argv[1], sys.argv[2], int(sys.argv[3])
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 31
    rng = random.Random(seed)
    model = load_model(model_path)
    fails = {}
    nfail = 0
    for i in range(count):
        text = gen_text(rng)
        want, got, diff = compare(binary, model, text)
        if not diff:
            continue
        nfail += 1
        key = ",".join(diff)
        fails.setdefault(key, []).append(text)
    print(f"cases={count} mismatch={nfail} match_rate={(count - nfail) / count:.4f}")
    for key, texts in sorted(fails.items(), key=lambda kv: -len(kv[1])):
        small = shrink(binary, model, min(texts, key=len))
        want, got, _ = compare(binary, model, small)
        print(f"--- diff={key} count={len(texts)}")
        print("input=" + repr(small))
        print("binary=" + repr({k: want.get(k) for k in ["exit", "error_to"] + FIELDS}))
        print("model =" + repr({k: got.get(k) for k in ["exit", "error_to", "crash"] + FIELDS}))


if __name__ == "__main__":
    main()
