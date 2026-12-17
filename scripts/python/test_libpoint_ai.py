#!/usr/bin/env python3
# 24장: Claude Code(Claude Opus 5.5)가 REA로 libpoint.so를 분석하고 답변에 담은 ctypes 테스트. 원문 그대로 저장했다.
"""libpoint API 문서 초안의 주장 [D-1]..[D-15]를 하나씩 assert로 확인한다.

사용법: python3 -I test_libpoint.py /path/to/libpoint.so
"""
import ctypes
import sys
from ctypes import (POINTER, c_char_p, c_int, c_size_t, c_uint32, c_void_p,
                    create_string_buffer)

PT_E_INVALID_ARGUMENT = -1
PT_E_OUT_OF_RANGE = -2
PT_E_INSUFFICIENT = -3
PT_E_BUFFER_TOO_SMALL = -4
PT_E_INVALID_HANDLE = -5
TIER_NAMES = ["BASIC", "SILVER", "GOLD", "VIP"]
RATES = [5, 10, 20, 30]
MAGIC = 0x50544143


def load(path):
    lib = ctypes.CDLL(path)
    sig = {
        "pt_version": (c_char_p, []),
        "pt_open": (c_void_p, [c_int, c_char_p]),
        "pt_close": (None, [c_void_p]),
        "pt_earn": (c_int, [c_void_p, c_int]),
        "pt_redeem": (c_int, [c_void_p, c_int]),
        "pt_balance": (c_int, [c_void_p]),
        "pt_format": (c_int, [c_void_p, c_char_p, c_size_t]),
        "pt_strerror": (c_char_p, [c_int]),
    }
    for name, (res, args) in sig.items():
        fn = getattr(lib, name)
        fn.restype = res
        fn.argtypes = args
    return lib


class Account:
    def __init__(self, lib, tier, member_id):
        self.lib = lib
        self.h = lib.pt_open(tier, member_id)
        assert self.h, f"pt_open({tier}, {member_id!r}) 실패"

    def __enter__(self):
        return self.h

    def __exit__(self, *exc):
        self.lib.pt_close(self.h)


def fmt(lib, h):
    n = lib.pt_format(h, None, 0)
    assert n >= 0, n
    buf = create_string_buffer(n + 1)
    assert lib.pt_format(h, buf, n + 1) == n
    return buf.value.decode()


def set_balance_basic(lib, h, target):
    """BASIC 계정에 earn만으로 잔액을 target으로 맞춘다(호출 1회당 최대 50,000)."""
    remaining = target - lib.pt_balance(h)
    while remaining > 0:
        step = min(remaining, 50000)
        assert lib.pt_earn(h, step * 200) == step
        remaining -= step
    assert lib.pt_balance(h) == target


def d01_version(lib):
    assert lib.pt_version() == b"2.3.1"


def d02_open_tier(lib):
    for tier in range(4):
        with Account(lib, tier, b"A1"):
            pass
    for tier in (-1, 4, 100, -2**31):
        assert not lib.pt_open(tier, b"A1"), tier


def d03_open_member_id(lib):
    for ok in (b"A", b"9", b"ABCDEFGHIJ12345", b"Z0Z0"):
        with Account(lib, 0, ok):
            pass
    for bad in (None, b"", b"ABCDEFGHIJ123456", b"abc", b"AB-1", b"AB 1",
                b"A_1", b"\xc0A"):
        assert not lib.pt_open(0, bad), bad


def d04_initial_balance(lib):
    with Account(lib, 2, b"NEW") as h:
        assert lib.pt_balance(h) == 0


def d05_earn_rates_truncation(lib):
    for tier, rate in enumerate(RATES):
        with Account(lib, tier, b"R") as h:
            assert lib.pt_earn(h, 1000) == rate
            assert lib.pt_balance(h) == rate
    with Account(lib, 0, b"T") as h:
        assert lib.pt_earn(h, 199) == 0
        assert lib.pt_earn(h, 200) == 1
        assert lib.pt_earn(h, 1) == 0
        assert lib.pt_balance(h) == 1


def d06_earn_amount_range(lib):
    with Account(lib, 3, b"E") as h:
        for bad in (0, -1, -2**31, 10_000_001, 2**31 - 1):
            assert lib.pt_earn(h, bad) == PT_E_OUT_OF_RANGE, bad
        assert lib.pt_balance(h) == 0
        assert lib.pt_earn(h, 1) == 0
        assert lib.pt_earn(h, 10_000_000) == 50000


def d07_earn_cap(lib):
    with Account(lib, 3, b"CAP") as h:
        assert lib.pt_earn(h, 1_666_666) == 49999
        assert lib.pt_earn(h, 1_666_667) == 50000
        assert lib.pt_earn(h, 1_700_000) == 50000   # 51,000 -> 50,000
        assert lib.pt_balance(h) == 149999
    with Account(lib, 0, b"CAPB") as h:
        assert lib.pt_earn(h, 10_000_000) == 50000


def d08_null_handle(lib):
    assert lib.pt_earn(None, 1000) == PT_E_INVALID_ARGUMENT
    assert lib.pt_redeem(None, 100) == PT_E_INVALID_ARGUMENT
    assert lib.pt_balance(None) == PT_E_INVALID_ARGUMENT
    buf = create_string_buffer(b"X", 8)
    assert lib.pt_format(None, buf, 8) == PT_E_INVALID_ARGUMENT
    assert buf.value == b"X"


def d09_bad_magic(lib):
    fake = (ctypes.c_uint8 * 32)()             # 매직 0 = 유효하지 않은 핸들
    h = ctypes.cast(fake, c_void_p)
    assert lib.pt_earn(h, 1000) == PT_E_INVALID_HANDLE
    assert lib.pt_redeem(h, 100) == PT_E_INVALID_HANDLE
    assert lib.pt_balance(h) == PT_E_INVALID_HANDLE
    buf = create_string_buffer(b"X", 8)
    assert lib.pt_format(h, buf, 8) == PT_E_INVALID_HANDLE
    assert buf.value == b"X"
    assert bytes(fake) == bytes(32)              # 아무 필드도 쓰지 않음


def d10_redeem(lib):
    with Account(lib, 0, b"RD") as h:
        set_balance_basic(lib, h, 1000)
        for bad in (99, 0, -100, 105, 101, -2**31):
            assert lib.pt_redeem(h, bad) == PT_E_OUT_OF_RANGE, bad
        assert lib.pt_redeem(h, 1010) == PT_E_INSUFFICIENT
        assert lib.pt_balance(h) == 1000
        assert lib.pt_redeem(h, 100) == 900
        assert lib.pt_redeem(h, 900) == 0
        assert lib.pt_redeem(h, 100) == PT_E_INSUFFICIENT
        assert lib.pt_balance(h) == 0


def d11_format(lib):
    with Account(lib, 2, b"ABC123") as h:
        assert fmt(lib, h) == "ABC123 GOLD 0P"
        for target, text in ((999, "999"), (1000, "1,000"), (1234, "1,234"),
                             (123456, "123,456"), (1234567, "1,234,567")):
            set_balance_basic_any(lib, h, target)
            assert fmt(lib, h) == f"ABC123 GOLD {text}P", target
        n = lib.pt_format(h, None, 0)
        assert n == len("ABC123 GOLD 1,234,567P")
        assert lib.pt_format(h, None, 1) == n       # buf NULL이면 cap 무시
        buf = create_string_buffer(b"ZZZZ", n + 1)
        assert lib.pt_format(h, buf, n) == PT_E_BUFFER_TOO_SMALL
        assert buf.raw[0] == 0
        buf = create_string_buffer(b"ZZZZ", 8)
        assert lib.pt_format(h, buf, 0) == PT_E_BUFFER_TOO_SMALL
        assert buf.raw[:4] == b"ZZZZ"                 # cap 0이면 쓰지 않음
    for tier, name in enumerate(TIER_NAMES):
        with Account(lib, tier, b"ABCDEFGHIJ12345") as h:
            assert fmt(lib, h) == f"ABCDEFGHIJ12345 {name} 0P"


def set_balance_basic_any(lib, h, target):
    """현재 계정(등급 무관)의 잔액을 target으로 맞춘다: 먼저 10 단위로 줄이고 earn으로 채운다."""
    tier = ctypes.cast(h, POINTER(c_int))[1]
    rate = RATES[tier]
    bal = lib.pt_balance(h)
    if bal > target:
        drop = (bal - target) // 10 * 10
        if drop >= 100:
            assert lib.pt_redeem(h, drop) == bal - drop
            bal -= drop
    while bal < target:
        step = min(target - bal, 50000)
        amount = step * 1000 // rate
        if amount * rate // 1000 != step:
            amount += 1
        got = lib.pt_earn(h, amount)
        assert got >= 0
        bal += got
    assert lib.pt_balance(h) == target, (lib.pt_balance(h), target)


def d12_strerror(lib):
    expect = {0: b"ok", -1: b"invalid argument", -2: b"out of range",
              -3: b"insufficient balance", -4: b"buffer too small",
              -5: b"invalid handle"}
    for code, text in expect.items():
        assert lib.pt_strerror(code) == text, code
    for code in (1, -6, 100, -100, 2**31 - 1, -2**31):
        assert lib.pt_strerror(code) == b"unknown error", code


def d13_close_null(lib):
    lib.pt_close(None)
    h = lib.pt_open(0, b"C")
    assert h
    lib.pt_close(h)


def d14_internal_layout(lib):
    """내부 구조체 배치 검증용(공개 API 아님)."""
    with Account(lib, 1, b"LAYOUT9") as h:
        raw = (ctypes.c_uint8 * 32).from_address(h)
        words = (c_int * 4).from_address(h)
        assert bytes(raw[0:4]) == b"CATP"
        assert c_uint32.from_address(h).value == MAGIC
        assert words[1] == 1                          # +0x04 tier
        assert words[2] == 0 and words[3] == 0       # +0x08 balance, +0x0c lifetime
        assert bytes(raw[16:32]).split(b"\0")[0] == b"LAYOUT9"
        assert bytes(raw[16 + 7:32]) == bytes(32 - 16 - 7)
        assert lib.pt_earn(h, 100_000) == 1000
        assert lib.pt_earn(h, 50_000) == 500
        assert words[2] == lib.pt_balance(h) == 1500
        assert words[3] == 1500                       # 누적 적립
        assert lib.pt_redeem(h, 1000) == 500
        assert words[2] == 500
        assert words[3] == 1500                       # redeem은 누적을 바꾸지 않음
        assert lib.pt_redeem(h, 99) == PT_E_OUT_OF_RANGE
        assert words[3] == 1500


def d15_balance_wraps(lib):
    """오버플로 검사가 없다는 주장(0x14f3의 32비트 ADD)."""
    with Account(lib, 3, b"OVF") as h:
        calls = (2**31 - 1) // 50000                  # 42949회
        for _ in range(calls):
            assert lib.pt_earn(h, 10_000_000) == 50000
        bal = lib.pt_balance(h)
        assert bal == calls * 50000 == 2_147_450_000
        assert lib.pt_earn(h, 10_000_000) == 50000
        wrapped = (bal + 50000) - 2**32
        assert lib.pt_balance(h) == wrapped < 0
        words = (c_int * 4).from_address(h)
        assert words[3] == wrapped                    # 누적 필드도 같이 넘어감
        assert lib.pt_redeem(h, 100) == PT_E_INSUFFICIENT


TESTS = [d01_version, d02_open_tier, d03_open_member_id, d04_initial_balance,
         d05_earn_rates_truncation, d06_earn_amount_range, d07_earn_cap,
         d08_null_handle, d09_bad_magic, d10_redeem, d11_format,
         d12_strerror, d13_close_null, d14_internal_layout, d15_balance_wraps]


def main():
    if len(sys.argv) != 2:
        sys.exit(f"usage: {sys.argv[0]} /path/to/libpoint.so")
    lib = load(sys.argv[1])
    failed = 0
    for test in TESTS:
        try:
            test(lib)
        except AssertionError as e:
            failed += 1
            print(f"FAIL {test.__name__}: {e!r}")
        else:
            print(f"PASS {test.__name__}")
    print(f"{len(TESTS) - failed}/{len(TESTS)} passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
