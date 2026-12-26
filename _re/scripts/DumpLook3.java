import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.scalar.Scalar;
import ghidra.program.model.address.Address;
import ghidra.app.decompiler.*;

public class DumpLook3 extends GhidraScript {
    DecompInterface di;

    boolean matches(Instruction ins, long target) {
        for (int i = 0; i < ins.getNumOperands(); i++) {
            for (Object o : ins.getOpObjects(i)) {
                if (o instanceof Scalar && ((Scalar) o).getUnsignedValue() == target) return true;
                if (o instanceof Address && ((Address) o).getOffset() == target) return true;
            }
        }
        return false;
    }

    public void run() throws Exception {
        di = new DecompInterface();
        di.openProgram(currentProgram);
        long[] targets = { 0x142157c70L, 0x1421d208aL, 0x141f40b88L, 0x141f1a10cL, 0x141f40f3dL };
        String[] labels = { "head_model.rs", "head_model.rs2", "signs/appearance.rs",
                "player_heads.rs", "character.rs" };
        java.util.HashSet<Long> funcs = new java.util.HashSet<Long>();
        for (int t = 0; t < targets.length; t++) {
            println("=== scan " + labels[t]);
            InstructionIterator it = currentProgram.getListing().getInstructions(true);
            while (it.hasNext()) {
                Instruction ins = it.next();
                if (matches(ins, targets[t])) {
                    Function f = getFunctionContaining(ins.getAddress());
                    println("  hit " + ins.getAddress() + " : " + ins + "  func="
                            + (f == null ? "?" : f.getName() + "@" + f.getEntryPoint()));
                    if (f != null) funcs.add(f.getEntryPoint().getOffset());
                }
            }
        }
        println("======== FUNCS: " + funcs.size());
        for (Long off : funcs) {
            Function f = getFunctionAt(toAddr(off));
            if (f == null) continue;
            DecompileResults dr = di.decompileFunction(f, 90, monitor);
            println("### FUNC " + f.getName() + " @" + f.getEntryPoint());
            if (dr != null && dr.decompileCompleted())
                println(dr.getDecompiledFunction().getC());
            else println("  (decompile failed)");
        }
    }
}
