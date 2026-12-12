import re, os

src = open(r".\_re\ghidra_out.txt", encoding="utf-8", errors="replace").read()
outdir = r".\_re\decompiled"
os.makedirs(outdir, exist_ok=True)

blocks = re.split(r"^---- FUNCTION ", src, flags=re.M)
index = {}
for b in blocks[1:]:
    head, _, body = b.partition("\n")
    addr = re.search(r"@ (14[0-9a-f]+)", head).group(1)
    body = body.split("\n\n (GhidraScript)")[0]
    body = body.replace(" (GhidraScript)", "")
    index[addr] = body

names = {
    "140b0dfe0": "env_override_PEBBLE_GPU_WGPU_BACKEND",
    "140b0ea10": "gpu_txt_read",
    "140b0e270": "gpu_txt_parse_directives",
    "140ab7de0": "backend_word_to_enum",
    "140f644c0": "adapter_and_device_init",
}
for addr, name in names.items():
    if addr in index:
        path = os.path.join(outdir, f"{name}__{addr}.c")
        open(path, "w", encoding="utf-8").write(f"// {name} @ {addr}\n" + index[addr])
        print("wrote", path, len(index[addr]))
