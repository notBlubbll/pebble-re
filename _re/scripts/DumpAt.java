import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.app.decompiler.*;

public class DumpAt extends GhidraScript {
    public void run() throws Exception {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        long[] addrs = { 0x140d1b2c1L, 0x140d1c494L, 0x140d45a60L, 0x14062f9a8L,
                0x140b3d880L, 0x140c03c70L };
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
