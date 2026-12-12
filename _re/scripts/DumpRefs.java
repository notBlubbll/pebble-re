// Find interesting embedded strings, list code refs, decompile the functions.
// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class DumpRefs extends GhidraScript {
    static final String[] NEEDLES = {
        "PEBBLE_GPU", "gpu.txt", "dx12vulkanmetalglsoftware", "pebbleGPU device ready",
        "no GPU adapter:", "use vulkan", "WGPU_BACKEND"
    };

    public void run() throws Exception {
        DecompInterface dec = new DecompInterface();
        dec.toggleCCode(true);
        dec.openProgram(currentProgram);

        for (String needle : NEEDLES) {
            println("================ NEEDLE: " + needle);
            List<Address> hits = findAll(needle.getBytes("US-ASCII"));
            if (hits.isEmpty()) { println("  (not found in memory)"); continue; }
            for (Address hit : hits) {
                println("  string @ " + hit);
                Set<Function> fns = new LinkedHashSet<>();
                ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(hit);
                while (it.hasNext()) {
                    Reference r = it.next();
                    println("    ref " + r.getReferenceType() + " from " + r.getFromAddress());
                    Function f = getFunctionContaining(r.getFromAddress());
                    if (f != null) fns.add(f);
                }
                if (fns.isEmpty()) fns.addAll(scanOperandRefs(hit));
                for (Function f : fns) {
                    println("---- FUNCTION " + f.getName() + " @ " + f.getEntryPoint() + " ----");
                    DecompileResults res = dec.decompileFunction(f, 90, monitor);
                    if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null)
                        println(res.getDecompiledFunction().getC());
                    else
                        println("  decompile failed: " + (res == null ? "null" : res.getErrorMessage()));
                }
            }
        }
        dec.dispose();
    }

    List<Address> findAll(byte[] pat) throws Exception {
        List<Address> out = new ArrayList<>();
        Address a = currentProgram.getMinAddress();
        while (a != null) {
            Address h = currentProgram.getMemory().findBytes(a, pat, null, true, monitor);
            if (h == null) break;
            out.add(h);
            a = h.add(1);
            if (out.size() > 8) break;
        }
        return out;
    }

    Set<Function> scanOperandRefs(Address target) {
        Set<Function> fns = new LinkedHashSet<>();
        InstructionIterator ii = currentProgram.getListing().getInstructions(true);
        int seen = 0;
        while (ii.hasNext()) {
            Instruction ins = ii.next();
            if ((++seen & 0xFFFFF) == 0) println("    scanned " + seen);
            for (int op = 0; op < ins.getNumOperands(); op++) {
                for (Reference r : ins.getOperandReferences(op)) {
                    if (r.getToAddress().equals(target)) {
                        Function f = getFunctionContaining(ins.getAddress());
                        if (f != null) {
                            println("    scan-hit " + ins.getAddress() + " in " + f.getName());
                            fns.add(f);
                        }
                    }
                }
            }
            if (fns.size() >= 6) break;
        }
        return fns;
    }
}
