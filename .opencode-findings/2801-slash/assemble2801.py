"""Assemble the final 2801 block and insert it into slash_prefix_1207.py."""
PATH = 'mods/clientside/src/slash_prefix_1207.py'
raw = open('.opencode-findings/2801-slash/block_2801_raw.py', encoding='utf-8').read()
newdict = open('.opencode-findings/2801-slash/H2801_dict.py', encoding='utf-8').read().rstrip('\n')

marker = "\n#: The helper's data layout is internal to the blob, so it is shared with 2001."
idx = raw.index(marker)
rest = raw[idx:]

# Route stub: 2801 has the text pointer in r12 (the 2301 stub used r14).
old = '''    a.emit("418a06")                   # mov al, [r14]
    a.emit("24fe")                     # and al, 0xfe   ('/'=0x2f, '.'=0x2e)
    a.emit("3c2e")                     # cmp al, 0x2e
    a.jcc("85", "chat")                # jne chat
    a.jmp("command")
    stub = a.finish({"chat": _H2801["ROUTE_CHAT"],
                     "command": _H2801["ROUTE_COMMAND"]})
    if _H2801["ROUTE_STUB_ADDRESS"] + len(stub) > _H2801["STUB_ADDRESS"] + 0xAC:
        raise ValueError("2801 chat-route stub overruns its .xdata slot")
    return stub'''
new = '''    a.emit("418a0424")                 # mov al, [r12]   (2801 text pointer; 2301 used r14)
    a.emit("24fe")                     # and al, 0xfe   ('/'=0x2f, '.'=0x2e)
    a.emit("3c2e")                     # cmp al, 0x2e
    a.jcc("85", "chat")                # jne chat
    a.jmp("command")
    stub = a.finish({"chat": _H2801["ROUTE_CHAT"],
                     "command": _H2801["ROUTE_COMMAND"]})
    # 0x13 bytes: 2301's `mov al,[r14]` was 3 bytes, `mov al,[r12]` is 4.
    # The helper stream's .xdata run starts at +0xAD (HELPER_CAVES[1]).
    if _H2801["ROUTE_STUB_ADDRESS"] + len(stub) > _H2801["STUB_ADDRESS"] + 0xAD:
        raise ValueError("2801 chat-route stub overruns its .xdata slot")
    return stub'''
assert old in rest, 'route stub anchor not found'
rest = rest.replace(old, new)

block = newdict + '\n' + rest
block_crlf = block.replace('\n', '\r\n')

with open(PATH, encoding='utf-8', newline='') as f:
    src = f.read()
anchor = '\r\n\r\nBUILDS = {\r\n'
assert src.count(anchor) == 1, src.count(anchor)
src = src.replace(anchor, '\r\n\r\n' + block_crlf + anchor, 1)

# BUILDS entry: copy the 2301 entry renamed.
start = src.index('    "2301": {\r\n      "slash-prefix": {')
insert_at = src.index('\r\n}\r\n', start)
entry = src[start:insert_at]
entry = entry.replace('"2301"', '"2801"', 1)
entry = entry.replace('_H2301', '_H2801').replace('_2301', '_2801')
entry = entry.replace('2301', '2801')
src = src[:insert_at] + '\r\n' + entry + src[insert_at:]
with open(PATH, 'w', encoding='utf-8', newline='') as f:
    f.write(src)
print('inserted; entry lines', len(entry.split('\r\n')))
