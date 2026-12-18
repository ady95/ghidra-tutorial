"""원본 daily.c를 그대로 옮긴 기준 모델 (차분 테스트 도구 자체 검증용)."""
import re


def cdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def fgets_chunks(text, size=256):
    i = 0
    while i < len(text):
        j = text.find("\n", i)
        end = len(text) if j < 0 else j + 1
        end = min(end, i + size - 1)
        yield text[i:end]
        i = end


INT = re.compile(r"\s*([+-]?\d+)")


def scan(buf):
    s = buf.lstrip(" \t\n\r\v\f")
    if not s:
        return -1, None, "", 0, 0
    kind, rest = s[0], s[1:].lstrip(" \t\n\r\v\f")
    if not rest:
        return 1, kind, "", 0, 0
    m = re.match(r"\S{1,6}", rest)
    code, rest = m.group(0), rest[m.end():]
    vals = []
    for _ in range(2):
        m = INT.match(rest)
        if not m:
            break
        vals.append(int(m.group(1)))
        rest = rest[m.end():]
    n = 2 + len(vals)
    vals += [0] * (2 - len(vals))
    return n, kind, code, vals[0], vals[1]


def amount(kind, qty, price):
    if kind == "N":
        return qty * price
    if kind == "W":
        return cdiv(qty * price + 500, 1000)
    if kind == "R":
        return -qty * price
    if kind == "C":
        return -price
    if kind == "P":
        return qty * 100
    return 0


def run(text):
    sales = []
    receipts = in_receipt = start = 0
    for buf in fgets_chunks(text):
        if buf[0] in "\n#":
            if in_receipt and len(sales) > start:
                receipts += 1
            in_receipt = 0
            start = len(sales)
            continue
        in_receipt = 1
        n, kind, code, qty, price = scan(buf)
        if n < 1:
            continue
        if kind == "V":
            if len(sales) > start:
                sales.pop()
            continue
        if len(sales) >= 1000:
            return {"exit": 3, "error_to": "stderr"}
        sales.append((amount(kind, qty, price), code))
    if in_receipt and len(sales) > start:
        receipts += 1
    total = sum(a for a, _ in sales)
    supply = cdiv(total * 10, 11)
    best = None
    for a, c in sales:
        if best is None or a > best[0]:
            best = (a, c)
    return {
        "exit": 0, "error_to": None, "lines": len(sales), "receipts": receipts,
        "total": total, "supply": supply, "vat": total - supply,
        "avg": 0 if receipts == 0 else cdiv(total + receipts // 2, receipts),
        "max_amount": best[0] if best else None, "max_code": best[1] if best else None,
    }
