import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import ghidra.app.decompiler.*;

public class Callers extends GhidraScript {
    public void run() throws Exception {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        long[] targets = { 0x14062f7f0L, 0x140d44f00L, 0x140d52c10L };
        java.util.HashSet<Long> seen = new java.util.HashSet<Long>();
        for (long t : targets) {
            println("=== callers of " + Long.toHexString(t));
            ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(toAddr(t));
            while (it.hasNext()) {
                Reference r = it.next();
                if (!r.getReferenceType().isCall()) continue;
                Function f = getFunctionContaining(r.getFromAddress());
                println("  " + r.getFromAddress() + " in " + (f == null ? "?" : f.getName()
                        + "@" + f.getEntryPoint()));
                if (f != null) seen.add(f.getEntryPoint().getOffset());
            }
        }
        for (Long off : seen) {
            Function f = getFunctionAt(toAddr(off));
            if (f == null) continue;
            DecompileResults dr = di.decompileFunction(f, 120, monitor);
            println("### FUNC " + f.getName() + " @" + f.getEntryPoint());
            if (dr != null && dr.decompileCompleted())
                println(dr.getDecompiledFunction().getC());
            else println("  (failed)");
        }
    }
}
