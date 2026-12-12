import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import ghidra.program.model.symbol.ReferenceManager;
import ghidra.app.decompiler.*;

public class DumpLook extends GhidraScript {
    DecompInterface di;

    java.util.List<Reference> refs(long va) {
        java.util.List<Reference> out = new java.util.ArrayList<Reference>();
        ReferenceManager rm = currentProgram.getReferenceManager();
        ReferenceIterator it = rm.getReferencesTo(toAddr(va));
        while (it.hasNext()) out.add(it.next());
        return out;
    }

    void dumpRefs(long va, String label) {
        java.util.List<Reference> rs = refs(va);
        println("=== " + label + " @" + toAddr(va) + " refs=" + rs.size());
        for (Reference r : rs) {
            Function f = getFunctionContaining(r.getFromAddress());
            println("  from " + r.getFromAddress() + " type=" + r.getReferenceType()
                    + " func=" + (f == null ? "?" : f.getName() + "@" + f.getEntryPoint()));
        }
    }

    void decompileAll(long va) {
        java.util.HashSet<Long> done = new java.util.HashSet<Long>();
        for (Reference r : refs(va)) {
            Function f = getFunctionContaining(r.getFromAddress());
            if (f == null) continue;
            if (!done.add(f.getEntryPoint().getOffset())) continue;
            DecompileResults dr = di.decompileFunction(f, 90, monitor);
            println("### FUNC " + f.getName() + " @" + f.getEntryPoint());
            if (dr != null && dr.decompileCompleted())
                println(dr.getDecompiledFunction().getC());
            else println("  (decompile failed)");
        }
    }

    public void run() throws Exception {
        di = new DecompInterface();
        di.openProgram(currentProgram);
        long[] targets = { 0x1f38e34L, 0x1f3ff3dL, 0x212c199L, 0x21466f5L };
        String[] labels = { "appearance_field_table", "src/character.rs#1", "publish_head_look",
                "lookleft" };
        for (int i = 0; i < targets.length; i++) dumpRefs(targets[i], labels[i]);
        println("======== DECOMPILE appearance_field_table refs ========");
        decompileAll(0x1f38e34L);
        println("======== DECOMPILE character.rs refs ========");
        decompileAll(0x1f3ff3dL);
        println("======== DECOMPILE character.rs refs (2) ========");
        decompileAll(0x21565a6L);
    }
}
