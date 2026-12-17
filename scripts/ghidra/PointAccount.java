// 24장: pt_account 구조체를 만들고 libpoint.so의 공개·내부 함수에 시그니처와 이름을 입힌다 (ex09 libpoint.so 전용, 주소 고정)
import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;

public class PointAccount extends GhidraScript {
    DataTypeManager dtm;

    void sig(long addr, String name, DataType ret, Object... ps) throws Exception {
        Function f = getFunctionAt(toAddr(addr));
        if (name != null) f.setName(name, SourceType.USER_DEFINED);
        Parameter[] params = new Parameter[ps.length / 2];
        for (int i = 0; i < params.length; i++)
            params[i] = new ParameterImpl((String) ps[2 * i], (DataType) ps[2 * i + 1], currentProgram);
        f.updateFunction(currentProgram.getCompilerSpec().getDefaultCallingConvention().getName(),
                new ReturnParameterImpl(ret, currentProgram),
                Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true,
                SourceType.USER_DEFINED, params);
    }

    public void run() throws Exception {
        dtm = currentProgram.getDataTypeManager();
        int tx = currentProgram.startTransaction("PointAccount");
        try {
            StructureDataType s = new StructureDataType(new CategoryPath("/libpoint"), "pt_account", 0, dtm);
            s.add(UnsignedIntegerDataType.dataType, "magic", "0x50544143");
            s.add(IntegerDataType.dataType, "tier", null);
            s.add(IntegerDataType.dataType, "balance", null);
            s.add(IntegerDataType.dataType, "earned_total", "공개 함수로 읽을 수 없음");
            s.add(new ArrayDataType(CharDataType.dataType, 16, 1, dtm), "member_id", null);
            DataType acc = dtm.addDataType(s, DataTypeConflictHandler.REPLACE_HANDLER);
            DataType pacc = new PointerDataType(acc, dtm);
            DataType pchar = new PointerDataType(CharDataType.dataType, dtm);
            DataType sizeT = dtm.addDataType(new TypedefDataType(new CategoryPath("/libpoint"), "size_t",
                    UnsignedLongDataType.dataType, dtm), DataTypeConflictHandler.REPLACE_HANDLER);
            DataType i = IntegerDataType.dataType;

            sig(0x1011b9L, "check_handle", i, "acc", pacc);
            sig(0x1011eeL, "valid_member_id", i, "id", pchar);
            sig(0x1012a3L, "put_commas", VoidDataType.dataType, "out", pchar, "value", i);
            sig(0x101373L, null, pchar);
            sig(0x101384L, null, pacc, "tier", i, "member_id", pchar);
            sig(0x10140cL, null, VoidDataType.dataType, "acc", pacc);
            sig(0x10143eL, null, i, "acc", pacc, "amount", i);
            sig(0x101516L, null, i, "acc", pacc, "points", i);
            sig(0x1015adL, null, i, "acc", pacc);
            sig(0x1015e0L, null, i, "acc", pacc, "buf", pchar, "size", sizeT);
            sig(0x1016d8L, null, pchar, "code", i);
            println("PointAccount applied, pt_account size " + acc.getLength());
        } finally {
            currentProgram.endTransaction(tx, true);
        }
    }
}
