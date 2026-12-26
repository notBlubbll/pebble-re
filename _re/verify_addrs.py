import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")

print('--- Appearance field table entries (VA, len, string)')
for i in range(13):
    ptr = 0x1421552f2 + [0, 9, 17, 26, 35, 45, 55, 64, 75, 85, 90, 95, 106][i]
    # lengths from the table dump
    lens = [9, 8, 9, 9, 10, 10, 9, 11, 10, 5, 5, 11, 5]
    print(hex(ptr), lens[i], repr(pe.cstr(ptr, 20)))

print('--- Appearance struct name')
print(hex(0x1421552e8), repr(pe.cstr(0x1421552e8, 20)))

print('--- settings.json path string')
for off in (0x21555a0,):
    va = pe.off2va(off)
    print(hex(off), '->', hex(va), repr(pe.cstr(va, 40)))

print('--- settings field blob (character..beard)')
for off in (0x1f37340,):
    va = pe.off2va(off)
    print(hex(off), '->', hex(va), repr(pe.data[off:off + 120]))

print('--- outfit field-name strings used by serializer 0x140b3d880')
for va, ln in ((0x14214664e, 4), (0x14214656b, 5), (0x1421466e5, 6), (0x1421466eb, 10),
               (0x14214640c, 4), (0x1421466f5, 4), (0x1421466f9, 4)):
    print(hex(va), ln, repr(pe.cstr(va, 20)))

print('--- src/character.rs anchor')
for off in (0x1f3f53d, 0x2154ba6):
    va = pe.off2va(off)
    print(hex(off), '->', hex(va), repr(pe.cstr(va, 30)))

print('--- publish_head_look / lookleft strings')
for off in (0x212a799, 0x2144cf5):
    va = pe.off2va(off)
    print(hex(off), '->', hex(va), repr(pe.cstr(va, 40)))

print('--- player.bbmodel string')
va = pe.off2va(0x21364cc)
print(hex(0x21364cc), '->', hex(va), repr(pe.cstr(va, 30)))
