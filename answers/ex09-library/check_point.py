"""libpoint.so를 정답 헤더(point.h)대로 불러 동작을 출력한다. run_tests.sh가 이 출력을 확인한다.

사용: python3 check_point.py <libpoint.so 경로>
"""
import ctypes
import sys

lib = ctypes.CDLL(sys.argv[1])
lib.pt_version.restype = ctypes.c_char_p
lib.pt_open.restype = ctypes.c_void_p
lib.pt_open.argtypes = [ctypes.c_int, ctypes.c_char_p]
lib.pt_close.argtypes = [ctypes.c_void_p]
lib.pt_earn.argtypes = [ctypes.c_void_p, ctypes.c_int]
lib.pt_redeem.argtypes = [ctypes.c_void_p, ctypes.c_int]
lib.pt_balance.argtypes = [ctypes.c_void_p]
lib.pt_format.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
lib.pt_strerror.restype = ctypes.c_char_p

print("version", lib.pt_version().decode())
acc = lib.pt_open(2, b"M1001")
print("earn 123456 ->", lib.pt_earn(acc, 123456))
print("earn 10000000 ->", lib.pt_earn(acc, 10000000))
print("earn 0 ->", lib.pt_earn(acc, 0))
print("redeem 105 ->", lib.pt_redeem(acc, 105))
print("redeem 2460 ->", lib.pt_redeem(acc, 2460))
print("redeem 999990 ->", lib.pt_redeem(acc, 999990))
print("balance ->", lib.pt_balance(acc))
need = lib.pt_format(acc, None, 0)
buf = ctypes.create_string_buffer(64)
print("format need ->", need)
print("format small ->", lib.pt_format(acc, buf, need))
print("format ->", lib.pt_format(acc, buf, 64), buf.value.decode())
print("open bad tier ->", lib.pt_open(4, b"M1001"))
print("open bad id ->", lib.pt_open(0, b"m1001"))
print("balance NULL ->", lib.pt_balance(None))
print("strerror -3 ->", lib.pt_strerror(-3).decode())
print("strerror 7 ->", lib.pt_strerror(7).decode())
lib.pt_close(acc)
