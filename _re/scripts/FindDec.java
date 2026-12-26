import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.app.decompiler.*;

public class FindDec extends GhidraScript {
    public void run() throws Exception {
        DecompileInterfaceStub();
    }

    void DecompileInterfaceStub() throws Exception {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        java.util.ArrayList<long[]> scored = new java.util.ArrayList<long[]>();
        FunctionIterator fit = currentProgram.getFunctionManager().getFunctions(true);
        while (fit.hasNext()) {
            Function f = fit.next();
            long size = f.getBody().getNumAddresses();
            if (size > 600) continue;
            int shr = 0, and = 0;
            InstructionIterator it = currentProgram.getListing().getInstructions(f.getBody(), true);
            while (it.hasNext()) {
                Instruction ins = it.next();
                String m = ins.getMnemonicString();
                if (m.equals("SHR") || m.equals("SAR")) shr++;
                else if (m.equals("AND")) and++;
            }
            if (shr >= 5 && and >= 5) {
                scored.add(new long[] { f.getEntryPoint().getOffset(), shr, and, size });
            }
        }
        scored.sort((a, b) -> Long.compare(b[1] + b[2], a[1] + a[2]));
        println("candidates " + scored.size());
        for (int i = 0; i < Math.min(10, scored.size()); i++) {
            long[] s = scored.get(i);
            println("CAND " + Long.toHexString(s[0]) + " shr=" + s[1] + " and=" + s[2] + " size="
                    + s[3]);
            Function f = getFunctionAt(toAddr(s[0]));
            if (f == null) continue;
            DecompileResults dr = di.decompileFunction(f, 90, monitor);
            if (dr != null && dr.decompileCompleted())
                println(dr.getDecompiledFunction().getC());
        }
    }
}
