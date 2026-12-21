// Find every instruction whose operands contain one of the given scalar
// constants (hex), printing the containing function. Bounded to one program.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;

public class FindScalar extends GhidraScript {
    @Override
    public void run() throws Exception {
        long[] targets = new long[getScriptArgs().length];
        for (int i = 0; i < targets.length; i++) {
            String a = getScriptArgs()[i].toLowerCase();
            if (a.startsWith("0x")) a = a.substring(2);
            targets[i] = Long.parseUnsignedLong(a, 16);
        }
        FunctionManager fm = currentProgram.getFunctionManager();
        InstructionIterator it = currentProgram.getListing().getInstructions(true);
        long count = 0;
        while (it.hasNext()) {
            Instruction ins = it.next();
            for (int op = 0; op < ins.getNumOperands(); op++) {
                for (Object o : ins.getOpObjects(op)) {
                    if (!(o instanceof Scalar)) continue;
                    Scalar s = (Scalar) o;
                    for (long t : targets) {
                        if (s.getUnsignedValue() == t) {
                            Function f = fm.getFunctionContaining(ins.getAddress());
                            String fn = (f == null) ? "?" : f.getName() + "@" + f.getEntryPoint();
                            println("MATCH 0x" + Long.toHexString(t) + " " + ins.getAddress()
                                    + " " + fn + " | " + ins.toString());
                            count++;
                        }
                    }
                }
            }
        }
        println("TOTAL " + count);
    }
}
