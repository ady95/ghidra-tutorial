// 26장: 자주 쓰는 Ghidra API를 한 번씩 불러 본다.
// GUI: Script Manager에서 실행 / Headless: -postScript ApiTour.java
//@category Tutorial
//@runtime Java

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Data;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.symbol.Reference;

public class ApiTour extends GhidraScript {

	@Override
	protected void run() throws Exception {
		// 1. 현재 프로그램
		println("program   : " + currentProgram.getName() + " / " +
			currentProgram.getLanguageID());
		println("functions : " + currentProgram.getFunctionManager().getFunctionCount());

		// 2. 주소와 함수
		Address a = toAddr(0x10123c);
		Function f = getFunctionAt(a);
		println("function  : " + f.getName() + " @ " + f.getEntryPoint() + ", " +
			f.getBody().getNumAddresses() + " bytes");

		// 3. 명령어 하나
		Instruction insn = getInstructionAt(toAddr(0x101266));
		println("insn      : " + insn + " (in " + getFunctionContaining(insn.getAddress()).getName() + ")");

		// 4. 데이터와 그 데이터를 가리키는 참조
		Data d = getDataAt(toAddr(0x102004));
		println("data      : " + d.getDataType().getName() + " " + d.getDefaultValueRepresentation());
		for (Reference r : getReferencesTo(d.getAddress())) {
			monitor.checkCancelled();
			println("  ref from " + r.getFromAddress() + " " + r.getReferenceType() + " " +
				r.getSource());
		}

		// 5. 실행 환경
		println("headless  : " + isRunningHeadless() + ", args=" + getScriptArgs().length);
	}
}
