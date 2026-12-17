"""24장: point.c에 결함을 하나씩 넣은 변종 라이브러리를 만들고, 테스트 스크립트가 잡아내는지 본다.

사용: python3 mutate_libpoint.py <point.c> <테스트 스크립트>
"""
import os
import subprocess
import sys
import tempfile

MUTANTS = [
    ("버퍼 크기 비교를 1 작게", "if (size < (size_t)len + 1) {", "if (size < (size_t)len) {"),
    ("GOLD 적립률 20 -> 25", "{ 5, 10, 20, 30 }", "{ 5, 10, 25, 30 }"),
    ("사용 포인트 10 단위 검사 빠짐", "points < PT_MIN_REDEEM || points % 10 != 0", "points < PT_MIN_REDEEM"),
    ("적립 금액 0 허용", "amount < 1 ||", "amount < 0 ||"),
    ("쉼표를 네 자리마다", "(n - i) % 3 == 0", "(n - i) % 4 == 0"),
    ("매직 검사 빠짐", "if (acc->magic != PT_MAGIC)\n        return PT_ERR_HANDLE;", ""),
    ("누적 적립 필드 갱신 빠짐", "acc->earned_total += (int)points;", ""),
    ("닫을 때 매직을 지우지 않음", "acc->magic = 0;\n    free(acc);", "free(acc);"),
    ("회원 번호 16자 허용", "n > 15", "n > 16"),
]

src = open(sys.argv[1], encoding="utf-8").read()
test = os.path.abspath(sys.argv[2])
inc = os.path.dirname(os.path.abspath(sys.argv[1]))
caught = 0
with tempfile.TemporaryDirectory() as d:
    for i, (label, old, new) in enumerate(MUTANTS, 1):
        assert old in src, label
        c = os.path.join(d, f"m{i}.c")
        so = os.path.join(d, f"m{i}.so")
        open(c, "w", encoding="utf-8").write(src.replace(old, new, 1))
        subprocess.run(["gcc", "-O0", "-fno-stack-protector", "-fPIC", "-shared", "-I", inc,
                        "-o", so, c], check=True)
        p = subprocess.run([sys.executable, "-I", test, so], capture_output=True, text=True)
        fails = [l.split(":")[0].replace("FAIL ", "") for l in p.stdout.splitlines() if l.startswith("FAIL")]
        if p.returncode < 0:
            fails.append(f"신호 {-p.returncode}")
        mark = "잡음" if p.returncode != 0 else "놓침"
        caught += p.returncode != 0
        print(f"M{i} {mark}  {label:20}  {', '.join(fails)}")
print(f"{caught}/{len(MUTANTS)} 잡음")
