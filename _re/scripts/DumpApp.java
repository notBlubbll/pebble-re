import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.app.decompiler.*;

public class DumpApp extends GhidraScript {
    public void run() throws Exception {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        long[] addrs = { 0x140d58430L };
        java.util.HashSet<Long> seen = new java.util.HashSet<Long>();
        for (long a : addrs) {
            Function f = getFunctionContaining(toAddr(a));
            if (f == null) {
                println("## no function at " + Long.toHexString(a));
                continue;
            }
            if (!seen.add(f.getEntryPoint().getOffset())) continue;
            println("### HIT " + Long.toHexString(a) + " -> FUNC " + f.getName() + " @"
                    + f.getEntryPoint() + " size=" + f.getBody().getNumAddresses());
            DecompileResults dr = di.decompileFunction(f, 120, monitor);
            if (dr != null && dr.decompileCompleted())
                println(dr.getDecompiledFunction().getC());
            else println("  (decompile failed)");
        }
    }
}
