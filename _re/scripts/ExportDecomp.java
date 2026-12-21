// Decompile the function containing an address and write it to a .c file.
// usage: ExportDecomp.java <addr> [outDir] [outFile]
// @category Pebble
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.io.*;

public class ExportDecomp extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) {
            println("USAGE ExportDecomp.java <addr> [outDir] [outFile]");
            return;
        }
        Address a = toAddr(Long.parseUnsignedLong(args[0].replaceFirst("^0[xX]", ""), 16));
        Function f = getFunctionContaining(a);
        if (f == null) f = getFunctionAt(a);
        if (f == null) {
            println("NOFUNC " + a);
            return;
        }
        println("FUNC " + f.getName() + " @ " + f.getEntryPoint());

        DecompInterface dec = new DecompInterface();
        dec.toggleCCode(true);
        dec.toggleSyntaxTree(true);
        dec.setSimplificationStyle("decompile");
        if (!dec.openProgram(currentProgram)) {
            println("DECOMP_FAIL openProgram: " + dec.getLastMessage());
            return;
        }
        DecompileResults res = dec.decompileFunction(f, 240, monitor);
        dec.dispose();
        if (res == null || !res.decompileCompleted() || res.getDecompiledFunction() == null) {
            println("DECOMP_FAIL " + f.getName() + ": " + (res == null ? "null result" : res.getErrorMessage()));
            return;
        }

        String outDir = args.length > 1 ? args[1] : ".";
        File out;
        if (args.length > 2 && !args[2].isEmpty()) {
            out = new File(args[2]);
        } else {
            String name = f.getName().replaceAll("[^A-Za-z0-9._-]", "_");
            if (name.length() > 120) name = name.substring(0, 120);
            String addr = Long.toHexString(f.getEntryPoint().getOffset());
            out = new File(outDir, name + "__" + addr + ".c");
        }
        File parent = out.getParentFile();
        if (parent != null) parent.mkdirs();

        String c = res.getDecompiledFunction().getC();
        try (PrintWriter pw = new PrintWriter(new OutputStreamWriter(new FileOutputStream(out), "UTF-8"))) {
            pw.println("// " + currentProgram.getName() + " - Ghidra 12.2 headless decompiler");
            pw.println("// function: " + f.getName());
            pw.println("// entry:    0x" + Long.toHexString(f.getEntryPoint().getOffset()));
            pw.println("// queried:  0x" + Long.toHexString(a.getOffset()));
            pw.println();
            pw.print(c);
        }
        println("WROTE " + out.getAbsolutePath());
    }
}
