// 32장: AI가 복원한 wbill 고객 파일의 머리(wbill_header)와 레코드(wbill_customer) 구조체를 만들어 Raw Binary로 가져온 customers.dat에 적용한다
import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.*;

public class WbillStructs extends GhidraScript {
    public void run() throws Exception {
        DataTypeManager dtm = currentProgram.getDataTypeManager();
        CategoryPath cp = new CategoryPath("/wbill");
        StructureDataType h = new StructureDataType(cp, "wbill_header", 0, dtm);
        h.add(StringDataType.dataType, 4, "magic", "WBC1");
        h.add(UnsignedShortDataType.dataType, "version", "2 or 3");
        h.add(UnsignedShortDataType.dataType, "count", "<= 500");
        h.add(UnsignedIntegerDataType.dataType, "created", "YYYYMMDD");
        h.add(UnsignedIntegerDataType.dataType, "checksum", "sum(records) ^ 0x5A5A5A5A");
        StructureDataType r = new StructureDataType(cp, "wbill_customer", 0, dtm);
        r.add(UnsignedIntegerDataType.dataType, "id", null);
        r.add(StringDataType.dataType, 20, "name", null);
        r.add(ByteDataType.dataType, "type", "1 H, 2 G, 3 B");
        r.add(ByteDataType.dataType, "meter", "mm");
        r.add(ByteDataType.dataType, "flags", "W M A .. X");
        r.add(ByteDataType.dataType, "households", "0 -> 1");
        r.add(UnsignedIntegerDataType.dataType, "prev", null);
        r.add(IntegerDataType.dataType, "arrears", "signed");
        r.add(UnsignedShortDataType.dataType, "unpaid_months", null);
        r.add(UnsignedShortDataType.dataType, "field_26", "unused");
        r.add(UnsignedIntegerDataType.dataType, "avg_bill", "0 = no leak check");
        r.add(UnsignedIntegerDataType.dataType, "field_2c", "unused");
        int tx = currentProgram.startTransaction("WbillStructs");
        try {
            DataType hd = dtm.addDataType(h, DataTypeConflictHandler.REPLACE_HANDLER);
            DataType rd = dtm.addDataType(r, DataTypeConflictHandler.REPLACE_HANDLER);
            println("sizes " + hd.getLength() + " " + rd.getLength());
            Listing l = currentProgram.getListing();
            l.clearCodeUnits(toAddr(0), currentProgram.getMaxAddress(), false);
            createData(toAddr(0), hd);
            createLabel(toAddr(0), "header", true);
            int count = getShort(toAddr(6));
            createData(toAddr(0x10), new ArrayDataType(rd, count, rd.getLength(), dtm));
            createLabel(toAddr(0x10), "customers", true);
            println("applied " + count);
        } finally { currentProgram.endTransaction(tx, true); }
    }
}
