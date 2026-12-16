// 사용법: -postScript DecompileFunctions.java [함수이름 ...]
// 지정한 함수(없으면 사용자 함수 전체)의 의사코드와 변수 저장 위치를 출력한다
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.*;
import java.util.*;

public class DecompileFunctions extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        Set<String> want = new HashSet<>(Arrays.asList(args));
        DecompInterface d = new DecompInterface();
        d.openProgram(currentProgram);
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            if (f.isExternal() || f.isThunk()) continue;
            if (!want.isEmpty() && !want.contains(f.getName())) continue;
            DecompileResults r = d.decompileFunction(f, 60, monitor);
            println("=== " + f.getName() + " @ " + f.getEntryPoint() + " sig=" + f.getSignature());
            println(r.getDecompiledFunction().getC());
            HighFunction h = r.getHighFunction();
            Iterator<HighSymbol> it = h.getLocalSymbolMap().getSymbols();
            while (it.hasNext()) {
                HighSymbol s = it.next();
                println("SYM " + s.getName() + " type=" + s.getDataType() + " storage=" + s.getStorage() + " param=" + s.isParameter());
            }
        }
    }
}
