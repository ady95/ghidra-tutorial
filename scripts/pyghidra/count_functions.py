# 현재 프로그램의 함수 수와 큰 함수 3개를 출력한다
# @category Tutorial
# @runtime PyGhidra

fm = currentProgram.getFunctionManager()
funcs = sorted(fm.getFunctions(True), key=lambda f: f.getBody().getNumAddresses(), reverse=True)
print(f"{currentProgram.getName()}: functions {fm.getFunctionCount()}")
for f in funcs[:3]:
    print(f"  {f.getEntryPoint()}  {f.getName():<16} {f.getBody().getNumAddresses()} bytes")
