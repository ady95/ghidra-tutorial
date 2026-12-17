// 23장: Image 구조체를 만들고 blur·build_table·apply_table의 매개변수와 지역 변수에 이름과 타입을 입힌다 (ex08 imgfilter 전용, 함수 주소 고정)
import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;

public class ImageStruct extends GhidraScript {
    void params(Function f, Parameter... ps) throws Exception {
        f.replaceParameters(Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true,
                SourceType.USER_DEFINED, ps);
        f.setCallingConvention(currentProgram.getCompilerSpec().getDefaultCallingConvention().getName());
    }

    void locals(Function f, Object[][] names) throws Exception {
        StackFrame sf = f.getStackFrame();
        for (Object[] n : names) {
            Variable v = sf.getVariableContaining((Integer) n[0]);
            if (v != null) v.setName((String) n[1], SourceType.USER_DEFINED);
            else println("no local at " + n[0] + " in " + f.getName());
        }
    }

    public void run() throws Exception {
        DataTypeManager dtm = currentProgram.getDataTypeManager();
        int tx = currentProgram.startTransaction("ImageStruct");
        try {
            StructureDataType s = new StructureDataType(new CategoryPath("/imgfilter"), "Image", 0, dtm);
            s.add(IntegerDataType.dataType, "width", null);
            s.add(IntegerDataType.dataType, "height", null);
            s.add(new PointerDataType(ByteDataType.dataType, dtm), "pixels", null);
            DataType img = dtm.addDataType(s, DataTypeConflictHandler.REPLACE_HANDLER);
            DataType pimg = new PointerDataType(img, dtm);
            DataType pbyte = new PointerDataType(ByteDataType.dataType, dtm);

            Function blur = getFunctionAt(toAddr(0x101770L));
            params(blur, new ParameterImpl("img", pimg, currentProgram));
            locals(blur, new Object[][] {{-0x10, "y"}, {-0xc, "x"}, {-0x18, "dy"}, {-0x14, "dx"},
                    {-0x1c, "sum"}, {-0x30, "out"}});

            Function bt = getFunctionAt(toAddr(0x101617L));
            params(bt, new ParameterImpl("table", pbyte, currentProgram),
                    new ParameterImpl("op", new PointerDataType(CharDataType.dataType, dtm), currentProgram),
                    new ParameterImpl("arg", IntegerDataType.dataType, currentProgram));
            locals(bt, new Object[][] {{-0xc, "v"}});

            Function at = getFunctionAt(toAddr(0x101701L));
            params(at, new ParameterImpl("img", pimg, currentProgram),
                    new ParameterImpl("table", pbyte, currentProgram));
            println("ImageStruct applied, Image size " + img.getLength());
        } finally {
            currentProgram.endTransaction(tx, true);
        }
    }
}
