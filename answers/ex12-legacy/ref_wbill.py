#!/usr/bin/env python3
"""wbill.c를 그대로 옮긴 기준 구현 (32장). 차분 테스트 도구(scripts/verify/diff_wbill.py)를
검사하는 데 쓴다. AI가 명세서로 만든 구현과 달리 원본 소스를 보고 만들었다.

사용: ref_wbill.py list|check <고객파일>
      ref_wbill.py bill <고객파일> <검침파일> <YYYYMM> [-o <CSV파일>]
"""
import struct
import sys

HEADER = struct.Struct("<4sHHII")
RECORD = struct.Struct("<I20sBBBBIiHHII")
KEY = 0x5A5A5A5A
MAX_CUST, MAX_READ = 500, 2000
HOME_LIM, HOME_RATE = (20, 30, 0), (430, 570, 840)
GEN_LIM, GEN_RATE = (50, 300, 0), (1050, 1300, 1550)

out = sys.stdout.buffer
err = sys.stderr.buffer


def p(fmt, *a):
    out.write((fmt % a).encode("latin-1") if a else fmt.encode("latin-1"))


def e(msg):
    err.write(msg.encode("latin-1"))


def cdiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def fmt_won(v):
    s = ""
    if v < 0:
        s, v = "-", -v
    d = str(v)
    n = len(d)
    for i, ch in enumerate(d):
        if i > 0 and (n - i) % 3 == 0:
            s += ","
        s += ch
    return s


def type_char(t):
    return {1: "H", 2: "G", 3: "B"}.get(t, "?")


def load_customers(path):
    try:
        data = open(path, "rb").read()
    except IsADirectoryError:
        data = b""                   # fopen은 성공하고 fread가 실패한다
    except OSError:
        e("cannot open %s\n" % path)
        return 2, None, None
    if len(data) < 16 or data[:4] != b"WBC1":
        e("not a customer file\n")
        return 3, None, None
    magic, version, count, created, checksum = HEADER.unpack_from(data)
    if version not in (2, 3):
        e("unsupported version %u\n" % version)
        return 3, None, None
    if count > MAX_CUST:
        e("too many customers (%u)\n" % count)
        return 3, None, None
    body = data[16:16 + 48 * count]
    if len(body) < 48 * count:
        e("truncated file\n")
        return 3, None, None
    cust = []
    for i in range(count):
        r = list(RECORD.unpack_from(body, 48 * i))
        if version == 2:
            r[5] = 1      # households
            r[10] = 0     # last_bill
        cust.append(r)
    # 원본은 버전 2의 세대수·청구액을 바꾼 뒤의 메모리 내용으로 체크섬을 계산한다
    mem = b"".join(RECORD.pack(*r) for r in cust)
    hdr = dict(version=version, count=count, created=created, checksum=checksum,
               sum=(sum(mem) & 0xFFFFFFFF) ^ KEY)
    return 0, hdr, cust


def c_name(raw):
    n = raw.split(b"\0", 1)[0][:20]
    return n.decode("latin-1")


def cmd_list(hdr, cust):
    c = hdr["created"]
    p("file version %u, %u customers, created %04u-%02u-%02u\n",
      hdr["version"], hdr["count"], c // 10000, c // 100 % 100, c % 100)
    p("ID        NAME                 TYPE METER HH FLAGS PREV  ARREARS\n")
    for cid, name, typ, meter, flags, hh, prev, arr, mon, _r, last, _p in cust:
        fl = ("W" if flags & 1 else "-") + ("M" if flags & 2 else "-") + \
             ("A" if flags & 4 else "-") + ("X" if flags & 0x80 else "-")
        p("%08u  %-20.20s %c    %3u   %2u %s  %04u  %s\n",
          cid, c_name(name), type_char(typ), meter, hh, fl, prev, fmt_won(arr))
    return 0


def cmd_check(hdr):
    if hdr["sum"] != hdr["checksum"]:
        p("checksum BAD stored %08x computed %08x\n", hdr["checksum"], hdr["sum"])
        return 4
    p("checksum OK %08x, %u records\n", hdr["sum"], hdr["count"])
    return 0


def scan_u(s, i):
    """sscanf %u: 공백 건너뜀, 부호 허용, 10진수. (값, 다음 위치) 또는 None"""
    while i < len(s) and s[i] in b" \t\n\v\f\r":
        i += 1
    neg = False
    if i < len(s) and s[i] in b"+-":
        neg = s[i] == ord("-")
        i += 1
    j = i
    while j < len(s) and 48 <= s[j] <= 57:
        j += 1
    if j == i:
        return None
    v = min(int(s[i:j]), 0xFFFFFFFFFFFFFFFF)
    if neg:
        v = (-v) & 0xFFFFFFFFFFFFFFFF
    return v & 0xFFFFFFFF, j


def load_readings(path):
    try:
        data = open(path, "rb").read()
    except IsADirectoryError:
        data = b""                   # fopen은 성공하고 fgets가 곧바로 실패한다
    except OSError:
        e("cannot open %s\n" % path)
        return None
    chunks, pos = [], 0
    while pos < len(data):           # fgets(line, 128, f)
        nl = data.find(b"\n", pos, pos + 127)
        end = nl + 1 if nl >= 0 else min(pos + 127, len(data))
        chunks.append(data[pos:end])
        pos = end
    reads = []
    for ch in chunks:
        ch = ch.split(b"\0", 1)[0]
        if ch[:1] == b"#":
            continue
        a = scan_u(ch, 0)
        if a is None:
            continue
        b = scan_u(ch, a[1])
        if b is None:
            continue
        if len(reads) >= MAX_READ:
            break
        reads.append((a[0], b[0]))
    return reads


def tier(use, lim, rate, mult):
    total, low = 0, 0
    for i in range(3):
        if use <= low:
            break
        top = use if i == 2 else (lim[i] * mult) & 0xFFFFFFFF
        total += (min(use, top) - low) * rate[i]
        low = top
    return total


def basic(meter):
    for lim, fee in ((15, 1080), (20, 1700), (25, 3100), (32, 6800), (40, 12400)):
        if meter <= lim:
            return fee
    return 25000


def calc_bill(c, value, month):
    cid, name, typ, meter, flags, hh, prev, arr, mon, _r, last, _p = c
    note = []
    if value > 9999:
        return "BAD READING"
    if value >= prev:
        usage = value - prev
    elif prev >= 9000:
        usage = (value + 10000 - prev) & 0xFFFFFFFF
        note.append("ROLL")
    else:
        return "REVERSE"
    if typ == 1:
        lim = (25 if month in (7, 8) else 20, 30, 0)
        fee = tier(usage, lim, HOME_RATE, hh or 1)
        if flags & 2:
            fee -= cdiv(fee * 20, 100)
    elif typ == 2:
        fee = tier(usage, GEN_LIM, GEN_RATE, 1)
    elif typ == 3:
        fee = usage * 690
    else:
        return "BAD TYPE"
    water = basic(meter) + fee
    if flags & 1:
        water -= min(cdiv(water * 50, 100), 10000)
    sewer = usage * (210 if typ == 3 else 360)
    levy = 0 if flags & 1 else usage * 170
    current = water + sewer + levy
    if flags & 4 and current >= 10000:
        current -= 200
    current = cdiv(current, 10) * 10
    if last > 0 and current > 2 * last:
        note.append("LEAK?")
    if mon >= 3:
        note.append("SUSPEND")
    surcharge = 0
    if arr > 0:
        surcharge = cdiv(arr * 3, 100)
        total = current + arr + surcharge
    else:
        total = current + arr
        if arr < 0:
            note.append("CREDIT")
        if total < 0:
            total = 0
    return dict(usage=usage, water=water, sewer=sewer, levy=levy, arrears=arr,
                surcharge=surcharge, total=total, note="|".join(note))


def scan_d(s, i, width):
    """sscanf %<width>d"""
    while i < len(s) and s[i] in " \t\n\v\f\r":
        i += 1
    j, lim = i, i + width
    if j < len(s) and j < lim and s[j] in "+-":
        j += 1
    k = j
    while k < len(s) and k < lim and s[k].isdigit() and s[k].isascii():
        k += 1
    if k == j:
        return None
    return int(s[i:k]), k


def cmd_bill(hdr, cust, rpath, ym, csv):
    y = scan_d(ym, 0, 4) if len(ym.encode("latin-1", "replace")) == 6 else None
    m = scan_d(ym, y[1], 2) if y else None
    if m is None or y[0] < 1990 or not 1 <= m[0] <= 12:
        e("bad billing month %s\n" % ym)
        return 1
    year, month = y[0], m[0]
    if hdr["sum"] != hdr["checksum"]:
        e("data file damaged, run check\n")
        return 4
    reads = load_readings(rpath)
    if reads is None:
        return 2
    fo = None
    if csv is not None:
        try:
            fo = open(csv, "wb")
        except OSError:
            e("cannot write %s\n" % csv)
            return 2
        fo.write(b"id,month,type,usage,water,sewer,levy,arrears,surcharge,total,note\n")
    p("WBILL 1.3  billing month %04d-%02d\n", year, month)
    p("ID        T  USE    WATER    SEWER    LEVY   ARREARS     TOTAL  NOTE\n")
    billed = closed = unread = errors = grand = 0
    for c in cust:
        if c[4] & 0x80:
            closed += 1
            continue
        value = None
        for rid, v in reads:
            if rid == c[0]:
                value = v
        if value is None:
            p("%08u  NO READING\n", c[0])
            unread += 1
            continue
        b = calc_bill(c, value, month)
        if isinstance(b, str):
            p("%08u  ERROR %s\n", c[0], b)
            errors += 1
            continue
        p("%08u  %c %4u %8s %8s %7s %9s %9s  %s\n", c[0], type_char(c[2]), b["usage"],
          fmt_won(b["water"]), fmt_won(b["sewer"]), fmt_won(b["levy"]),
          fmt_won(b["arrears"] + b["surcharge"]), fmt_won(b["total"]), b["note"])
        if fo:
            fo.write(("%08u,%04d%02d,%c,%u,%d,%d,%d,%d,%d,%d,%s\n" % (
                c[0], year, month, type_char(c[2]), b["usage"], b["water"], b["sewer"], b["levy"],
                b["arrears"], b["surcharge"], b["total"], b["note"])).encode())
        billed += 1
        grand += b["total"]
    if fo:
        fo.close()
    p("customers %u  billed %d  closed %d  unread %d  error %d\n",
      hdr["count"], billed, closed, unread, errors)
    p("total charged %s\n", fmt_won(grand))
    return 0


def usage():
    e("WBILL 1.3 water billing\n"
      "usage: wbill list  <customer file>\n"
      "       wbill check <customer file>\n"
      "       wbill bill  <customer file> <reading file> <YYYYMM> [-o <csv file>]\n")


def main(argv):
    if len(argv) < 3:
        usage()
        return 1
    cmd = argv[1]
    if cmd in ("list", "check") and len(argv) == 3:
        rc, hdr, cust = load_customers(argv[2])
        if rc:
            return rc
        return cmd_list(hdr, cust) if cmd == "list" else cmd_check(hdr)
    if cmd == "bill" and (len(argv) == 5 or (len(argv) == 7 and argv[5] == "-o")):
        rc, hdr, cust = load_customers(argv[2])
        if rc:
            return rc
        return cmd_bill(hdr, cust, argv[3], argv[4], argv[6] if len(argv) == 7 else None)
    usage()
    return 1


if __name__ == "__main__":
    rc = main(sys.argv)
    sys.stdout.flush()
    sys.exit(rc)
