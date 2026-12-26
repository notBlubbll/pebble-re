import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.app.decompiler.*;

public class FindEnc extends GhidraScript {
    public void run() throws Exception {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        java.util.ArrayList<long[]> scored = new java.util.ArrayList<long[]>();
        FunctionIterator fit = currentProgram.getFunctionManager().getFunctions(true);
        while (fit.hasNext()) {
            Function f = fit.next();
            long size = f.getBody().getNumAddresses();
            if (size > 300) continue;
            int shl = 0, or = 0, movzx = 0, and = 0;
            InstructionIterator it = currentProgram.getListing().getInstructions(f.getBody(), true);
            while (it.hasNext()) {
                Instruction ins = it.next();
                String m = ins.getMnemonicString();
                if (m.equals("SHL")) shl++;
                else if (m.equals("OR")) or++;
                else if (m.startsWith("MOVZX")) movzx++;
                else if (m.equals("AND")) and++;
            }
            if (shl >= 9 && movzx >= 8) {
                scored.add(new long[] { f.getEntryPoint().getOffset(), shl, or, movzx, and, size });
            }
        }
        scored.sort((a, b) -> Long.compare(b[3] + b[1], a[3] + a[1]));
        println("candidates " + scored.size());
        for (int i = 0; i < Math.min(8, scored.size()); i++) {
            long[] s = scored.get(i);
            println("CAND " + Long.toHexString(s[0]) + " shl=" + s[1] + " or=" + s[2] + " movzx="
                    + s[3] + " and=" + s[4] + " size=" + s[5]);
            Function f = getFunctionAt(toAddr(s[0]));
            if (f == null) continue;
            DecompileResults dr = di.decompileFunction(f, 90, monitor);
            if (dr != null && dr.decompileCompleted())
                println(dr.getDecompiledFunction().getC());
        }
    }
}
