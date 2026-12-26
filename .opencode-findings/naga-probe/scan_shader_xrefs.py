"""Find RIP-relative LEAs into a file-offset range, then show nearby code.

Candidates are untrusted until verified by instruction-boundary disassembly.
No binary data or shader source is emitted.
"""

import argparse
import hashlib
import struct

import capstone
import numpy as np
import pefile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("exe")
    parser.add_argument("lo", type=lambda x: int(x, 0))
    parser.add_argument("hi", type=lambda x: int(x, 0))
    args = parser.parse_args()
    data = open(args.exe, "rb").read()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    print("sha256", hashlib.sha256(data).hexdigest())
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    for text in pe.sections:
        if not text.Characteristics & 0x20000000:
            continue
        raw = text.PointerToRawData
        code = data[raw:raw + text.SizeOfRawData]
        arr = np.frombuffer(code, dtype=np.uint8)
        mask = ((arr[:-6] >= 0x48) & (arr[:-6] <= 0x4f) &
                (arr[1:-5] == 0x8d) & ((arr[2:-4] & 0xc7) == 5))
        for i in np.flatnonzero(mask):
            i = int(i)
            address = base + text.VirtualAddress + i
            target = address + 7 + struct.unpack_from("<i", code, i + 3)[0]
            try:
                file_target = pe.get_offset_from_rva(target - base)
            except pefile.PEFormatError:
                continue
            if not args.lo <= file_target < args.hi:
                continue
            print(f"candidate insn={address:#x} target_va={target:#x} "
                  f"target_off={file_target:#x}")
            for ins in md.disasm(code[i:i + 120], address):
                print(f"  {ins.address:#x}: {ins.mnemonic} {ins.op_str}")
                if ins.mnemonic in ("call", "ret", "jmp"):
                    break


if __name__ == "__main__":
    main()
