"""25장: AI(Claude Opus 5.5)가 정적 분석으로 예측한 경계 사례 20개를 settle 1.0과 2.0으로 실행해 대조한다.
사용: python3 cmp_settle_ai.py <settle-1.0> <settle-2.0>"""
import subprocess
import sys

# 입력, 1.0 예측(rate, discount, fee, settle), 2.0 예측 (AI 보고서 4절 그대로)
CASES = [
    ("50000 card",           (3, 1500, 1213, 47287),     (0, 0, 1100, 48900)),
    ("50001 card",           (3, 1500, 1213, 47288),     (3, 1500, 1067, 47430)),
    ("50000 card gold",      (5, 2500, 1188, 46312),     (0, 0, 1100, 48900)),
    ("50000 point silver",   (3, 1500, 0, 48500),        (0, 0, 0, 50000)),
    ("299999 card",          (5, 10000, 7250, 282749),   (5, 14999, 6270, 278730)),
    ("300000 card",          (5, 10000, 7250, 282750),   (7, 20000, 6160, 273840)),
    ("300000 card gold",     (7, 10000, 7250, 282750),   (9, 20000, 6160, 273840)),
    ("285714 card gold",     (7, 10000, 6893, 268821),   (7, 19999, 5846, 259860)),
    ("285715 card gold",     (7, 10000, 6893, 268822),   (7, 20000, 5846, 259860)),
    ("142857 card gold",     (7, 9999, 3321, 129537),    (7, 9999, 2923, 129930)),
    ("142858 card gold",     (7, 10000, 3321, 129537),   (7, 10000, 2923, 129930)),
    ("4019 card",            (0, 0, 100, 3919),          (0, 0, 100, 3910)),
    ("4020 card",            (0, 0, 101, 3919),          (0, 0, 100, 3920)),
    ("4568 card",            (0, 0, 114, 4454),          (0, 0, 100, 4460)),
    ("4569 card",            (0, 0, 114, 4455),          (0, 0, 101, 4460)),
    ("55 card",              (0, 0, 100, -45),           (0, 0, 100, -40)),
    ("255 bank",             (0, 0, 300, -45),           (0, 0, 300, -40)),
    ("100001 bank",          (5, 5000, 300, 94701),      (5, 5000, 300, 94700)),
    ("300000 point gold",    (5, 10000, 0, 290000),      (7, 20000, 0, 280000)),
    ("10000000 card gold",   (7, 10000, 249750, 9740250), (9, 20000, 219560, 9760440)),
]


def run(binary, args):
    out = subprocess.run([binary] + args.split(), capture_output=True, text=True).stdout
    v = {}
    for line in out.splitlines():
        key, _, val = line.partition(":")
        v[key.strip()] = int(val.strip().rstrip("%"))
    return (v["rate"], v["discount"], v["fee"], v["settle"])


def main():
    v1, v2 = sys.argv[1], sys.argv[2]
    ok = 0
    total = 0
    for i, (args, p1, p2) in enumerate(CASES, 1):
        for name, binary, pred in (("1.0", v1, p1), ("2.0", v2, p2)):
            got = run(binary, args)
            total += 1
            if got == pred:
                ok += 1
            else:
                print(f"#{i:2} {args:20} {name} 예측 {pred} 실제 {got}")
    print(f"일치 {ok}/{total}")


main()
