// 사용법: ex03-grade의 grade를 가져온 뒤 -postScript RenameGrade.java
// GUI의 시그니처 편집과 이름 바꾸기(L)에 해당하는 변경을 단계별로 적용하며 의사코드를 출력한다
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.data.*;
import ghidra.program.model.pcode.*;
import ghidra.program.model.symbol.SourceType;
import java.util.*;

public class RenameGrade extends GhidraScript {
    DecompInterface d;
    Function fn(String n) { for (Function f : currentProgram.getFunctionManager().getFunctions(true)) if (f.getName().equals(n)) return f; return null; }
    HighFunction dump(String tag, Function f) throws Exception {
        d.flushCache();
        DecompileResults r = d.decompileFunction(f, 60, monitor);
        println("##### " + tag + "\n" + r.getDecompiledFunction().getC());
        return r.getHighFunction();
    }
    @Override
    public void run() throws Exception {
        d = new DecompInterface(); d.openProgram(currentProgram);
        Function tg = fn("to_grade"), mn = fn("main");
        // 1단계: to_grade 시그니처 = char to_grade(int score)
        tg.setCallingConvention("__stdcall"); mn.setCallingConvention("__stdcall");
        tg.setReturnType(CharDataType.dataType, SourceType.USER_DEFINED);
        tg.replaceParameters(Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true, SourceType.USER_DEFINED,
            new ParameterImpl("score", IntegerDataType.dataType, currentProgram));
        dump("STEP1 to_grade", tg);
        dump("STEP1 main", mn);
        // 2단계: main 시그니처 = int main(int argc, char **argv)
        mn.setReturnType(IntegerDataType.dataType, SourceType.USER_DEFINED);
        mn.replaceParameters(Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true, SourceType.USER_DEFINED,
            new ParameterImpl("argc", IntegerDataType.dataType, currentProgram),
            new ParameterImpl("argv", new PointerDataType(new PointerDataType(CharDataType.dataType)), currentProgram));
        HighFunction h = dump("STEP2 main", mn);
        // 3단계: 지역 변수 이름 바꾸기 (GUI의 L 키)
        Map<String,String> ren = new LinkedHashMap<>();
        ren.put("local_c", "i"); ren.put("local_10", "count"); ren.put("local_14", "total");
        Iterator<HighSymbol> it = h.getLocalSymbolMap().getSymbols();
        List<HighSymbol> syms = new ArrayList<>(); while (it.hasNext()) syms.add(it.next());
        for (HighSymbol s : syms) if (ren.containsKey(s.getName()))
            HighFunctionDBUtil.updateDBVariable(s, ren.get(s.getName()), null, SourceType.USER_DEFINED);
        dump("STEP3 main", mn);
    }
}
