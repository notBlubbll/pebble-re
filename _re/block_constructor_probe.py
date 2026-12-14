"""Experimental isolated registry-constructor probe for Pebble build 1207.

Runs a bounded part of the constructor in Unicorn, not the game process. Some
external helpers are modeled rather than executed. Output is exploratory and
must not be treated as a verified complete registry or block-ID map.
"""
import argparse
from collections import Counter
import json
import struct

import capstone
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11
from unicorn.x86_const import UC_X86_REG_RIP, UC_X86_REG_RSP
from unicorn.x86_const import UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2
from unicorn.x86_const import UC_X86_REG_XMM3, UC_X86_REG_XMM4, UC_X86_REG_XMM5

from _re import item_catalog

START = 0x1410C1B90
STOP = 0x1410D4CDD  # before name-to-index map construction and later initialization
VECTOR = 0x50000000
STACK = 0x51000000
OBJECT = 0x52000000
HEAP = 0x53000000


def constructor(data, *, poison_volatile=False):
    if not item_catalog.check_build(data):
        raise ValueError("wrong executable SHA256; expected build 2026121207")
    base, sections = item_catalog.pe_sections(data)
    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(base, 0x4000000)
    for _name, va, _vs, raw, size in sections:
        if size:
            uc.mem_write(base + va, data[raw:raw + size])
    for address, size in ((VECTOR, 0x20000), (STACK, 0x20000),
                          (OBJECT, 0x10000), (HEAP, 0x100000)):
        uc.mem_map(address, size)
    uc.mem_write(OBJECT, struct.pack('<Q', OBJECT + 0x1000))
    uc.reg_write(UC_X86_REG_RCX, OBJECT)
    uc.reg_write(UC_X86_REG_RDX, OBJECT)
    uc.reg_write(UC_X86_REG_RSP, STACK + 0x10008)

    offset = item_catalog.va_to_off(base, sections, START)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    calls = {i.address: (int(i.op_str, 16), i.size)
             for i in md.disasm(data[offset:offset + STOP - START], START)
             if i.mnemonic == 'call'}
    # Execute the vector producer and its record-generation loop. Their own
    # allocation, formatting and texture calls use the same models below.
    for begin, end in ((0x140393410, 0x1403934E5), (0x140D63470, 0x140D639E0)):
        offset = item_catalog.va_to_off(base, sections, begin)
        calls.update({i.address: (int(i.op_str, 16), i.size)
                      for i in md.disasm(data[offset:offset + end - begin], begin)
                      if i.mnemonic == 'call' and i.op_str.startswith('0x')})
    counts = Counter()
    writes = {}
    next_heap = HEAP

    def read_qword(addr):
        return struct.unpack('<Q', uc.mem_read(addr, 8))[0]

    def write_qword(addr, value):
        uc.mem_write(addr, struct.pack('<Q', value))

    def hook(uc, address, _size, _user):
        nonlocal next_heap
        if address not in calls:
            return
        target, length = calls[address]
        counts[target] += 1
        rcx = uc.reg_read(UC_X86_REG_RCX)
        if target in (0x140393410, 0x140D63470):
            return  # execute the producer and loop, not a replacement
        if target == 0x140907F00:  # initial 64-byte vector allocation
            if counts[target] != 1:
                raise ValueError('unexpected vector growth')
            write_qword(rcx, 1024)
            write_qword(rcx + 8, VECTOR)
        elif target == 0x141E5D5E0:  # texture-name formatting, mocked empty
            uc.mem_write(rcx, struct.pack('<QQQ', 0, OBJECT + 0x1000, 0))
        elif target == 0x140E8A9A0:  # texture lookup, mocked
            uc.reg_write(UC_X86_REG_RAX, 0)
        elif target == 0x14106B930:  # fills texture words only
            uc.mem_write(rcx, bytes(12))
        elif target == 0x14106BAD0:  # name pairs passed to a record builder
            rsp = uc.reg_read(UC_X86_REG_RSP)
            uc.mem_write(rcx, struct.pack('<QQQQ', uc.reg_read(UC_X86_REG_R8),
                                         uc.reg_read(UC_X86_REG_R9),
                                         read_qword(rsp + 0x20),
                                         read_qword(rsp + 0x28)) + bytes(32))
        elif target == 0x141E7ED60:  # bounded memcpy
            src = uc.reg_read(UC_X86_REG_RDX)
            size = uc.reg_read(UC_X86_REG_R8)
            if size > 0x10000:
                raise ValueError('unexpected memcpy size')
            uc.mem_write(rcx, bytes(uc.mem_read(src, size)))
            uc.reg_write(UC_X86_REG_RAX, rcx)
        elif target == 0x1413541E0:  # allocation setup
            pass
        elif target == 0x1413541A0:  # alloc for copied texture names
            size = rcx
            if not 0 < size <= 0x10000 or next_heap + size > HEAP + 0x100000:
                raise ValueError('unexpected allocation size')
            uc.reg_write(UC_X86_REG_RAX, next_heap)
            next_heap += (size + 15) & ~15
        elif target == 0x1413541B0:  # free, heap is isolated
            pass
        else:
            raise ValueError('unmodeled call %#x at %#x' % (target, address))
        if poison_volatile:
            # Sensitivity check: these Windows x64 volatile registers may be
            # clobbered by modeled calls. RAX is excluded because it also
            # carries some modeled return values.
            for reg in (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                        UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_R11):
                uc.reg_write(reg, 0xDEADBEEFDEADBEEF)
            for reg in (UC_X86_REG_XMM0, UC_X86_REG_XMM1, UC_X86_REG_XMM2,
                        UC_X86_REG_XMM3, UC_X86_REG_XMM4, UC_X86_REG_XMM5):
                uc.reg_write(reg, 0xDEADBEEFDEADBEEFDEADBEEFDEADBEEF)
        uc.reg_write(UC_X86_REG_RIP, address + length)

    uc.hook_add(UC_HOOK_CODE, hook)
    def record_write(uc, _access, address, size, _value, _user):
        index, field = divmod(address - VECTOR, 64)
        if field < 32:
            writes.setdefault(index, []).append((uc.reg_read(UC_X86_REG_RIP), field, size))
    uc.hook_add(UC_HOOK_MEM_WRITE, record_write, begin=VECTOR, end=VECTOR + 0xffff)
    uc.emu_start(START, STOP, count=1000000)
    if uc.reg_read(UC_X86_REG_RIP) != STOP:
        raise ValueError('constructor did not reach the bounded stop')
    rsp = uc.reg_read(UC_X86_REG_RSP)
    count = read_qword(rsp + 0x50)
    if read_qword(rsp + 0x48) != VECTOR or count > 1024:
        raise ValueError('unexpected constructor vector')
    rows = []
    for index in range(count):
        fields = struct.unpack('<QQQQ', uc.mem_read(VECTOR + index * 64, 32))
        strings = []
        for ptr, size in ((fields[0], fields[1]), (fields[2], fields[3])):
            if not size:
                strings.append('')
            elif size > 512:
                raise ValueError('unexpected string size at registry index %d' % index)
            else:
                if not any(name == '.rdata' and base + va <= ptr and
                           ptr + size <= base + va + raw_size
                           for name, va, _vs, _raw, raw_size in sections):
                    raise ValueError('non-file-backed name at registry index %d' % index)
                strings.append(bytes(uc.mem_read(ptr, size)).decode('utf-8'))
        rows.append((index, *strings))
    return rows, counts, writes, read_qword(0x1426D9140)


def lookup(data, states, count, late_base):
    """Execute the lookup with a synthetic registry; return indexes or special VAs.

    Count and late_base must come from the modeled constructor or be explicitly
    supplied synthetic values; neither proves final live initialization.
    """
    if not item_catalog.check_build(data):
        raise ValueError('wrong executable SHA256; expected build 2026121207')
    base, sections = item_catalog.pe_sections(data)
    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(base, 0x4000000)
    for _name, va, _vs, raw, size in sections:
        if size:
            uc.mem_write(base + va, data[raw:raw + size])
    uc.mem_map(STACK, 0x20000)
    uc.mem_map(VECTOR, 0x20000)
    uc.mem_map(OBJECT, 0x10000)
    uc.mem_write(0x141E83138, bytes(4))
    uc.mem_write(0x141E82EB0, struct.pack('<QQ', VECTOR, count))
    uc.mem_write(0x1426D9140, struct.pack('<Q', late_base))
    fallback = False

    def fallback_hook(_uc, _address, _size, _user):
        nonlocal fallback
        fallback = True

    uc.hook_add(UC_HOOK_CODE, fallback_hook, begin=0x1403475DE, end=0x1403475DE)
    end = OBJECT
    results = []
    for state in states:
        fallback = False
        if not 0 <= state <= 0xffff:
            raise ValueError('state is not a u16')
        uc.reg_write(UC_X86_REG_RSP, STACK + 0x10000)
        uc.mem_write(STACK + 0x10000, struct.pack('<Q', end))
        uc.reg_write(UC_X86_REG_RCX, state)
        uc.emu_start(0x1403471A0, end, count=1000)
        if uc.reg_read(UC_X86_REG_RIP) != end:
            raise ValueError('lookup did not return for state %#x' % state)
        result = uc.reg_read(UC_X86_REG_RAX)
        if fallback:
            results.append(('fallback', result))
        elif VECTOR <= result < VECTOR + count * 64 and (result - VECTOR) % 64 == 0:
            results.append(('index', (result - VECTOR) // 64))
        else:
            results.append(('special', result))
    return results


def zero_data_table(data):
    """Reconstruct the 0..255 zero-data lookup, subject to the stub limitations."""
    rows, _counts, _writes, late_base = constructor(data)
    if len(rows) != 329 or late_base != 323:
        raise ValueError('unexpected partial registry count')
    resolved = lookup(data, (block_id << 6 for block_id in range(256)), len(rows), late_base)
    table = []
    for block_id, (kind, value) in enumerate(resolved):
        if kind != 'index' or value >= len(rows):
            raise ValueError('unexpected lookup result at block ID %d' % block_id)
        _index, token, name = rows[value]
        table.append((block_id, value, token, name))
    return table


def additional_names(data):
    """One representative nonzero-data state for each additional named record."""
    rows, _counts, _writes, late_base = constructor(data)
    if len(rows) != 329 or late_base != 323:
        raise ValueError('unexpected partial registry count')
    resolved = lookup(data, range(256 * 64), len(rows), late_base)
    if any(kind == 'fallback' for kind, _value in resolved):
        raise ValueError('unexpected registry fallback in IDs 0..255')
    zero_indexes = {value for kind, value in resolved[::64] if kind == 'index'}
    found = set()
    table = []
    for state, (kind, index) in enumerate(resolved):
        if kind != 'index' or index in zero_indexes or index in found:
            continue
        _index, token, name = rows[index]
        if token and name:
            table.append((state >> 6, state & 63, index, token, name))
            found.add(index)
    return table


def additional_markdown(table):
    result = ['| Block ID | Example data | Definition index | Token | Display name |',
              '|---:|---:|---:|---|---|']
    for block_id, data, index, token, name in table:
        result.append('| %d | %d | %d | \x60%s\x60 | %s |' %
                      (block_id, data, index, token, name.replace('|', '&#124;')))
    return '\n'.join(result)


def special_definition_names(data, rows):
    """Model name construction and the once-cell callback's aggregate copy.

    Entry 102 comes from the separately modeled registry prefix. The two
    straight-line constructor fragments and the successful copy callback are
    executed, with only the callback's two memcpy calls modeled. The full
    initialization path and live runtime values are not emulated.
    """
    if not item_catalog.check_build(data):
        raise ValueError('wrong executable SHA256; expected build 2026121207')
    if len(rows) <= 102 or rows[102][0] != 102:
        raise ValueError('missing modeled registry entry 102')
    base, sections = item_catalog.pe_sections(data)
    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(base, 0x4000000)
    for _name, va, _vs, raw, size in sections:
        if size:
            uc.mem_write(base + va, data[raw:raw + size])
    for address, size in ((STACK, 0x20000), (VECTOR, 0x20000),
                          (HEAP, 0x10000), (OBJECT, 0x10000)):
        uc.mem_map(address, size)
    rsp = STACK + 0x10000
    uc.reg_write(UC_X86_REG_RSP, rsp)
    uc.mem_write(rsp + 0x48, struct.pack('<Q', VECTOR))
    token, label = (s.encode('utf-8') for s in rows[102][1:])
    if len(token) > 512 or len(label) > 512:
        raise ValueError('unexpected modeled registry name length')
    uc.mem_write(HEAP, token or b'\0')
    uc.mem_write(HEAP + 0x400, label or b'\0')
    uc.mem_write(VECTOR + 102 * 64,
                 struct.pack('<QQQQ', HEAP, len(token), HEAP + 0x400, len(label)))
    uc.emu_start(0x1410D4EF1, 0x1410D4F32, count=100)
    if uc.reg_read(UC_X86_REG_RIP) != 0x1410D4F32:
        raise ValueError('special record source copy did not reach its stop')
    uc.emu_start(0x1410D69A0, 0x1410D6C32, count=300)
    if uc.reg_read(UC_X86_REG_RIP) != 0x1410D6C32:
        raise ValueError('special record assembly did not reach its stop')

    # The callback receives a pointer to a closure holding [source, target].
    # It copies the first qword then performs two consecutive 0x288-byte copies.
    uc.mem_write(HEAP + 0x2000, struct.pack('<Q', HEAP + 0x2010))
    uc.mem_write(HEAP + 0x2010, struct.pack('<QQ', rsp + 0xC0, 0x141E82EA8))
    uc.reg_write(UC_X86_REG_RCX, HEAP + 0x2000)
    uc.reg_write(UC_X86_REG_RSP, STACK + 0x17000)
    uc.mem_write(STACK + 0x17000, struct.pack('<Q', OBJECT))
    copies = []

    def copy_hook(uc, address, _size, _user):
        dst = uc.reg_read(UC_X86_REG_RCX)
        src = uc.reg_read(UC_X86_REG_RDX)
        size = uc.reg_read(UC_X86_REG_R8)
        if size != 0x288:
            raise ValueError('unexpected special aggregate copy size')
        uc.mem_write(dst, bytes(uc.mem_read(src, size)))
        copies.append((address, size))
        uc.reg_write(UC_X86_REG_RIP, address + 5)

    uc.hook_add(UC_HOOK_CODE, copy_hook, begin=0x140E88F92, end=0x140E88F92)
    uc.hook_add(UC_HOOK_CODE, copy_hook, begin=0x140E88FAA, end=0x140E88FAA)
    uc.emu_start(0x140E88F50, OBJECT, count=200)
    if uc.reg_read(UC_X86_REG_RIP) != OBJECT or copies != [(0x140E88F92, 0x288), (0x140E88FAA, 0x288)]:
        raise ValueError('special aggregate callback did not complete')
    result = {}
    for va in (0x141E82EF0, 0x141E82F30, 0x141E82F70, 0x141E82FB0):
        fields = struct.unpack('<QQQQ', uc.mem_read(va, 32))
        names = []
        for ptr, size in ((fields[0], fields[1]), (fields[2], fields[3])):
            if size > 512:
                raise ValueError('unexpected special record name length')
            names.append(bytes(uc.mem_read(ptr, size)).decode('utf-8') if size else '')
        result[va] = tuple(names)
    return result


def all_data_groups(data):
    """Group every u16 input by selected definition in the bounded model."""
    rows, _counts, _writes, late_base = constructor(data)
    if len(rows) != 329 or late_base != 323:
        raise ValueError('unexpected partial registry count')
    special_names = special_definition_names(data, rows)
    resolved = lookup(data, range(65536), len(rows), late_base)
    result = []
    for block_id in range(1024):
        groups = {}
        for metadata, (kind, value) in enumerate(resolved[block_id * 64:(block_id + 1) * 64]):
            groups.setdefault((kind, value), []).append(metadata)
        entries = []
        for (kind, value), metadata in groups.items():
            if kind == 'index':
                _index, token, name = rows[value]
            elif kind == 'special':
                token, name = special_names.get(value, ('', ''))
            else:
                token, name = '', ''
            entries.append((tuple(metadata), kind, value, token, name))
        result.append(entries)
    return result


def metadata_ranges(values):
    """Format a sorted set of values as exact, inclusive ranges."""
    if not values:
        return ''
    spans = []
    start = last = values[0]
    for value in values[1:]:
        if value == last + 1:
            last = value
        else:
            spans.append(str(start) if start == last else '%d-%d' % (start, last))
            start = last = value
    spans.append(str(start) if start == last else '%d-%d' % (start, last))
    return ', '.join(spans)


def all_data_markdown(groups):
    """Format the full lookup, grouping consecutive empty/fallback ID rows."""
    result = ['| Block ID | Data values | Definition index / result | Token | Display name |',
              '|---:|---|---|---|---|']

    def empty_signature(block_id):
        entries = groups[block_id]
        if all(kind == 'index' and not token and not name
               for _meta, kind, _value, token, name in entries):
            return tuple((meta, kind, value - block_id) for meta, kind, value, _t, _n in entries)
        if all(kind == 'fallback' for _meta, kind, _value, _t, _n in entries):
            return tuple((meta, kind) for meta, kind, _value, _t, _n in entries)
        return None

    block_id = 0
    while block_id < len(groups):
        end = block_id
        signature = empty_signature(block_id)
        if signature is not None:
            while end + 1 < len(groups) and empty_signature(end + 1) == signature:
                end += 1
        ids = str(block_id) if block_id == end else '%d-%d' % (block_id, end)
        for meta, kind, value, token, name in groups[block_id]:
            if kind == 'index':
                definition = str(value) if block_id == end else '%d-%d' % (value, value + end - block_id)
                token = '`%s`' % token if token else '*empty*'
                name = name.replace('|', '&#124;') if name else '*empty*'
            elif kind == 'special':
                definition = 'special `0x%x`' % value
                token = '`%s`' % token if token else '*unresolved*'
                name = name.replace('|', '&#124;') if name else '*unresolved*'
            else:
                definition, token, name = '*fallback*', '*unresolved*', '*unresolved*'
            result.append('| %s | %s | %s | %s | %s |' %
                          (ids, metadata_ranges(meta), definition, token, name))
        block_id = end + 1
    return '\n'.join(result)


def fluid_query(data, states):
    """Run the 1207 liquid query for water/lava, stubbing only world lookup.

    The input state is returned by the emulated world-lookup call. This is a
    query result, not a simulation of rendering, flow, placement or a server.
    """
    if not item_catalog.check_build(data):
        raise ValueError('wrong executable SHA256; expected build 2026121207')
    base, sections = item_catalog.pe_sections(data)
    uc = Uc(UC_ARCH_X86, UC_MODE_64)
    uc.mem_map(base, 0x4000000)
    for _name, va, _vs, raw, size in sections:
        if size:
            uc.mem_write(base + va, data[raw:raw + size])
    uc.mem_map(STACK, 0x20000)
    uc.mem_map(OBJECT, 0x10000)
    current = 0

    def world_lookup_hook(uc, _address, _size, _user):
        uc.reg_write(UC_X86_REG_RAX, current)
        uc.reg_write(UC_X86_REG_RIP, 0x1407FBCB5)

    uc.hook_add(UC_HOOK_CODE, world_lookup_hook, begin=0x1407FBCB0, end=0x1407FBCB0)
    results = []
    for state in states:
        if not 0 <= state <= 0xffff or state >> 6 not in (53, 54):
            raise ValueError('query only models packed water and lava states')
        current = state
        uc.reg_write(UC_X86_REG_RSP, STACK + 0x10000)
        uc.mem_write(STACK + 0x10000, struct.pack('<Q', OBJECT))
        uc.emu_start(0x1407FBCA0, OBJECT, count=1000)
        if uc.reg_read(UC_X86_REG_RIP) != OBJECT:
            raise ValueError('liquid query did not return')
        raw = uc.reg_read(UC_X86_REG_RAX)
        results.append((raw & 0xffff, (raw >> 16) & 0xffff, (raw >> 32) & 0xff))
    return results


def table_markdown(table):
    result = ['| Block ID | Definition index | Token | Display name |',
              '|---:|---:|---|---|']
    cursor = 0
    while cursor < len(table):
        block_id, index, token, name = table[cursor]
        end = cursor
        if not token and not name:
            while end + 1 < len(table):
                next_id, next_index, next_token, next_name = table[end + 1]
                offset = end + 1 - cursor
                if (next_token or next_name or next_id != block_id + offset or
                        next_index != index + offset):
                    break
                end += 1
        id_cell = str(block_id) if end == cursor else '%d-%d' % (block_id, table[end][0])
        index_cell = str(index) if end == cursor else '%d-%d' % (index, table[end][1])
        token = chr(96) + token + chr(96) if token else '*empty*'
        name = name.replace('|', '&#124;') if name else '*empty*'
        result.append('| %s | %s | %s | %s |' % (id_cell, index_cell, token, name))
        cursor = end + 1
    return '\n'.join(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', required=True)
    parser.add_argument('--zero-data', choices=('json', 'markdown'))
    parser.add_argument('--additional', choices=('json', 'markdown'))
    parser.add_argument('--all-data', choices=('json', 'markdown'))
    args = parser.parse_args()
    with open(args.exe, 'rb') as fh:
        data = fh.read()
    if sum(bool(x) for x in (args.zero_data, args.additional, args.all_data)) > 1:
        parser.error('choose only one output mode')
    if args.all_data:
        groups = all_data_groups(data)
        print(json.dumps(groups, ensure_ascii=False) if args.all_data == 'json'
              else all_data_markdown(groups))
        return
    if args.additional:
        table = additional_names(data)
        print(json.dumps(table, ensure_ascii=False) if args.additional == 'json'
              else additional_markdown(table))
        return
    if args.zero_data:
        table = zero_data_table(data)
        print(json.dumps(table, ensure_ascii=False) if args.zero_data == 'json'
              else table_markdown(table))
        return
    rows, counts, writes, late_base = constructor(data)
    print('Exploratory partial registry, not block IDs; %d rows, late base %d' %
          (len(rows), late_base))
    for index, token, label in rows:
        print('%3d  %-32s %s' % (index, repr(token), repr(label)))
    print('modeled calls:', {hex(k): v for k, v in sorted(counts.items())})
    for index, token, label in rows:
        if not token or not label:
            print('empty field:', index, [(hex(pc), field, size)
                                          for pc, field, size in writes.get(index, [])])


if __name__ == '__main__':
    main()
