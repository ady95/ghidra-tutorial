// 사용법: -postScript BinaryLayout.java
// 파일 형식, 언어, 이미지 베이스, 진입점, 메모리 블록(섹션), 함수 수, 임포트·익스포트를 출력한다
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.address.*;
import java.util.*;

public class BinaryLayout extends GhidraScript {
    @Override
    public void run() throws Exception {
        Program p = currentProgram;
        println("FORMAT " + p.getExecutableFormat());
        println("LANGUAGE " + p.getLanguageID() + " / " + p.getCompilerSpec().getCompilerSpecID());
        println("IMAGEBASE " + p.getImageBase());
        SymbolTable st = p.getSymbolTable();
        AddressIterator eps = st.getExternalEntryPointIterator();
        int nexp = 0;
        while (eps.hasNext()) {
            Address a = eps.next(); nexp++;
            Symbol s = st.getPrimarySymbol(a);
            if (nexp <= 20) println("ENTRY/EXPORT " + a + " " + (s == null ? "?" : s.getName()));
        }
        println("ENTRY/EXPORT COUNT " + nexp);
        for (MemoryBlock b : p.getMemory().getBlocks()) {
            String perm = (b.isRead() ? "r" : "-") + (b.isWrite() ? "w" : "-") + (b.isExecute() ? "x" : "-");
            println(String.format("BLOCK %-22s %s-%s size=%d %s %s", b.getName(), b.getStart(), b.getEnd(),
                b.getSize(), perm, b.isInitialized() ? "init" : "uninit"));
        }
        int internal = 0, thunk = 0;
        for (Function f : p.getFunctionManager().getFunctions(true)) { if (f.isThunk()) thunk++; else internal++; }
        int external = 0;
        for (FunctionIterator it = p.getFunctionManager().getExternalFunctions(); it.hasNext(); it.next()) external++;
        println("FUNCTIONS internal=" + internal + " thunk=" + thunk + " external=" + external);
        ExternalManager em = p.getExternalManager();
        for (String lib : em.getExternalLibraryNames()) {
            List<String> names = new ArrayList<>();
            ExternalLocationIterator it = em.getExternalLocations(lib);
            while (it.hasNext()) names.add(it.next().getLabel());
            println("IMPORT " + lib + " (" + names.size() + "): " + String.join(", ", names));
        }
    }
}
