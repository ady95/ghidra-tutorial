#!/usr/bin/env python3
"""PyGhidra로 바이너리를 가져와 자동 분석하고 이름 없는 함수를 출력한다 (27-1).

사용법: python hello_pyghidra.py <바이너리> <프로젝트-폴더>
환경 변수 GHIDRA_INSTALL_DIR에 Ghidra 설치 폴더를 지정한다.
"""
import sys
import time
from pathlib import Path

import pyghidra

binary = Path(sys.argv[1]).resolve()
project_dir = Path(sys.argv[2]).resolve()  # Ghidra는 절대 경로를 요구한다
project_dir.mkdir(parents=True, exist_ok=True)

t0 = time.time()
pyghidra.start()  # JVM을 띄우고 Ghidra를 Headless 모드로 초기화한다
print(f"start   {time.time() - t0:5.1f}s")

with pyghidra.open_project(str(project_dir), "hello", create=True) as project:
    path = "/" + binary.name
    fresh = project.getProjectData().getFile(path) is None
    if fresh:  # 처음 실행할 때만 가져오고 분석한다
        loader = pyghidra.program_loader().project(project).source(str(binary))
        with loader.load() as results:
            results.save(pyghidra.task_monitor())
    with pyghidra.program_context(project, path) as program:
        if fresh:
            pyghidra.analyze(program)
            program.save("auto analysis", pyghidra.task_monitor())
        print(f"ready   {time.time() - t0:5.1f}s")
        fm = program.getFunctionManager()
        print(program.getName(), program.getLanguageID(), "functions:", fm.getFunctionCount())
        for f in fm.getFunctions(True):
            if f.getName().startswith("FUN_"):
                print(" ", f.getEntryPoint(), f.getName(), f.getBody().getNumAddresses(), "bytes")
