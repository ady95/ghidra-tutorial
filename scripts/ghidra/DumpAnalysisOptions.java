// 프로그램에 적용된 분석 옵션을 "이름<TAB>값<TAB>기본값 여부"로 파일에 씁니다(이름순).
// Headless: -postScript DumpAnalysisOptions.java <출력 파일>
//@category Tutorial

import java.io.PrintWriter;
import java.util.Map;
import java.util.TreeMap;

import ghidra.app.script.GhidraScript;

public class DumpAnalysisOptions extends GhidraScript {

	@Override
	protected void run() throws Exception {
		String[] args = getScriptArgs();
		if (args.length != 1) {
			throw new IllegalArgumentException("출력 파일 경로를 인수로 주세요");
		}
		Map<String, String> options =
			new TreeMap<>(getCurrentAnalysisOptionsAndValues(currentProgram));
		int changed = 0;
		try (PrintWriter w = new PrintWriter(args[0], "UTF-8")) {
			for (Map.Entry<String, String> e : options.entrySet()) {
				// 빈 문자열과 null(값 없음)은 같은 것으로 봅니다.
				String def = getAnalysisOptionDefaultValue(currentProgram, e.getKey());
				boolean isDefault = nz(def).equals(nz(e.getValue()));
				if (!isDefault) {
					changed++;
				}
				w.println(e.getKey() + "\t" + e.getValue() + "\t" + (isDefault ? "default" : "changed"));
			}
		}
		println(options.size() + " options, " + changed + " changed -> " + args[0]);
	}

	private static String nz(String s) {
		return s == null ? "" : s;
	}
}
