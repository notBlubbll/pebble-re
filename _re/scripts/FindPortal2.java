// Follow the portal_lead encoder to its callers, and find the joined deserializer
// via its serde error string.
// @category Pebble
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;
import java.util.*;

public class FindPortal2 extends GhidraScript {
    static final String[] NEEDLES = {
        "joinedstruct variant ServerMessage::JoinLeave with 5 elements",
        "portal_leadleadmob_snapshot",
        "PortalLeadrealmexitopen_bothexit_open_both"
    };
    static long ROOT = 0x140f54fb0L;

    DecompInterface dec;

    public void run() throws Exception {
        dec = new DecompInterface();
        dec.toggleCCode(true);
        dec.openProgram(currentProgram);

        for (String needle : NEEDLES) {
            println("================ NEEDLE: " + needle);
            List<Address> hits = findAll(needle.getBytes("US-ASCII"));
            if (hits.isEmpty()) { println("  (not found in memory)"); continue; }
            for (Address hit : hits) {
                println("  string @ " + hit);
                Set<Function> fns = refFunctions(hit);
                for (Function f : fns) decompile(f);
            }
        }

        // callers of the PortalLead encoder, two levels up
        println("================ CALLERS of " + Long.toHexString(ROOT));
        Set<Function> level1 = refFunctions(toAddr(ROOT));
        for (Function f : level1) {
            decompile(f);
            for (Function g : refFunctions(f.getEntryPoint())) {
                if (!level1.contains(g)) decompile(g);
            }
        }
        dec.dispose();
    }

    Set<Function> refFunctions(Address a) {
        Set<Function> fns = new LinkedHashSet<>();
        ReferenceIterator it = currentProgram.getReferenceManager().getReferencesTo(a);
        while (it.hasNext()) {
            Reference r = it.next();
            println("    ref " + r.getReferenceType() + " from " + r.getFromAddress());
            Function f = getFunctionContaining(r.getFromAddress());
            if (f != null) fns.add(f);
        }
        return fns;
    }

    void decompile(Function f) {
        println("---- FUNCTION " + f.getName() + " @ " + f.getEntryPoint() + " ----");
        DecompileResults res = dec.decompileFunction(f, 120, monitor);
        if (res != null && res.decompileCompleted() && res.getDecompiledFunction() != null)
            println(res.getDecompiledFunction().getC());
        else
            println("  decompile failed: " + (res == null ? "null" : res.getErrorMessage()));
    }

    List<Address> findAll(byte[] pat) throws Exception {
        List<Address> out = new ArrayList<>();
        Address a = currentProgram.getMinAddress();
        while (a != null) {
            Address h = currentProgram.getMemory().findBytes(a, pat, null, true, monitor);
            if (h == null) break;
            out.add(h);
            a = h.add(1);
            if (out.size() >= 4) break;
        }
        return out;
    }
}
