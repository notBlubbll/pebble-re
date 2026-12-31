"""Offline tests for the build registry and the per-build cave map."""
from pathlib import Path
import struct
import types
import unittest

from mods.clientside.src import builds, caves, pbmod, slash_prefix_1207, god_mode_1207


def _pe(path):
    import pefile
    return pefile.PE(data=Path(path).read_bytes(), fast_load=True)


class RegistryTests(unittest.TestCase):
    def test_ids_and_hashes_are_unique(self):
        self.assertEqual(set(builds.ids()), set(builds.REGISTRY))
        self.assertEqual(len({b.sha256 for b in builds.all()}), len(builds.all()))
        self.assertEqual(len({b.number for b in builds.all()}), len(builds.all()))
        for build in builds.all():
            self.assertEqual(len(build.sha256), 64)
            self.assertEqual(build.sha256, build.sha256.lower())

    def test_lookup_round_trips(self):
        for build in builds.all():
            self.assertIs(builds.by_id(build.id), build)
            self.assertIs(builds.by_number(build.number), build)
            self.assertIs(builds.by_sha256(build.sha256.upper()), build)

    def test_unknown_values_are_named_in_the_error(self):
        with self.assertRaisesRegex(builds.UnknownBuild, "feedface"):
            builds.by_id("feedface")
        with self.assertRaisesRegex(builds.UnknownBuild, "123"):
            builds.by_number(123)
        with self.assertRaisesRegex(builds.UnknownBuild, "ab" * 32):
            builds.by_sha256("ab" * 32)

    def test_identify(self):
        for build in builds.all():
            exe = build.find_exe()
            if exe is None:
                continue
            self.assertIs(builds.identify(exe.read_bytes()), build)
        with self.assertRaises(builds.UnknownBuild):
            builds.identify(b"not a pe")

    def test_resolve_precedence(self):
        source = b"unknown bytes"
        self.assertEqual(builds.resolve().id, builds.DEFAULT_ID)
        with self.assertRaises(builds.UnknownBuild):
            builds.resolve(source=source)
        self.assertEqual(builds.resolve("2001", source=source).id, "2001")
        self.assertEqual(builds.resolve(2026122001, source=source).id, "2001")
        self.assertEqual(builds.resolve(environ={"PEBBLE_BUILD": "2001"}).id, "2001")
        # an explicit value outranks the environment
        self.assertEqual(builds.resolve("1602", environ={"PEBBLE_BUILD": "2001"}).id,
                         "1602")

    def test_install_candidates_follow_the_build_number(self):
        environ = {"APPDATA": r"C:\roam", "LOCALAPPDATA": r"C:\local", "TEMP": r"C:\tmp"}
        update, fallback = builds.by_id("2001").install_candidates(environ)
        self.assertEqual(update, Path(r"C:\roam\Pebble\updates\2026122001\Pebble"))
        self.assertEqual(fallback, Path(r"C:\local\Programs\Pebble"))
        self.assertEqual(builds.by_id("2001").installed_root(environ), fallback)


class PatchPointerGuardTests(unittest.TestCase):
    """Patch data is not relocated: an absolute image pointer is rejected."""

    BASE, SIZE = 0x140000000, 0x33F7000

    def test_absolute_image_pointer_is_found(self):
        blob = b"\x90" * 5 + struct.pack("<Q", self.BASE + 0x1234) + b"\x90"
        self.assertEqual(pbmod._absolute_image_pointer(blob, self.BASE, self.SIZE),
                         (5, self.BASE + 0x1234))

    def test_relative_offset_and_out_of_range_values_pass(self):
        for value in (0, 0x1234, self.BASE - 8, self.BASE + self.SIZE,
                      self.BASE + self.SIZE + 0x100):
            with self.subTest(value=value):
                blob = struct.pack("<Q", value)
                self.assertIsNone(pbmod._absolute_image_pointer(blob, self.BASE, self.SIZE))


class ModTableTests(unittest.TestCase):
    def setUp(self):
        self.module = types.ModuleType("fake_1207")
        self.module.SOURCE_SHA256 = "1602sha"
        self.module.STUB_ADDRESS = 0x1000
        self.module.HOOK = 0x2000
        self.module.BUILDS = {"2001": {"SOURCE_SHA256": "2001sha",
                                       "STUB_ADDRESS": 0x3000}}

    def test_default_build_is_the_module_itself(self):
        self.assertIs(builds.mod_table(self.module, "1602"), self.module)

    def test_the_default_build_is_2801(self):
        # 2801 since 2026-12-31 (docs/builds/2801/verification.md); 2301 stays
        # registered and fully ported for --build 2301.
        self.assertEqual(builds.DEFAULT_ID, "2801")
        self.assertIn("2301", builds.ids())
        self.assertEqual(builds.by_id("2301").number, 2026122301)
        # the module's own constants are still the 1602 base table
        self.assertEqual(builds.BASE_ID, "1602")

    def test_declared_build_overlays_and_falls_back(self):
        table = builds.mod_table(self.module, "2001")
        self.assertEqual(table.SOURCE_SHA256, "2001sha")
        self.assertEqual(table.STUB_ADDRESS, 0x3000)
        self.assertEqual(table.HOOK, 0x2000)          # not overridden
        self.assertEqual(set(table.overrides()), {"SOURCE_SHA256", "STUB_ADDRESS"})
        # the module itself is never mutated
        self.assertEqual(self.module.STUB_ADDRESS, 0x1000)

    def test_undeclared_build_is_skipped(self):
        self.module.BUILDS = {"1602": {}}
        self.assertIsNone(builds.mod_table(self.module, "2001"))

    def test_nested_per_mod_table(self):
        self.module.BUILDS = {"2001": {"a": {"HOOK": 0x4000}, "b": {"HOOK": 0x5000}}}
        self.assertEqual(builds.mod_table(self.module, "2001", "a").HOOK, 0x4000)
        self.assertEqual(builds.mod_table(self.module, "2001", "b").HOOK, 0x5000)
        self.assertIsNone(builds.mod_table(self.module, "2001", "c"))

    def test_entry_builds_from_suffix_and_declaration(self):
        module = types.ModuleType("entry")
        self.assertEqual(builds.entry_builds(module, Path("chat_notice_1602.py")), ("1602",))
        self.assertEqual(builds.entry_builds(module, Path("legacy_1207.py")), ("1602",))
        self.assertEqual(builds.entry_builds(module, Path("new_2001.py")), ("2001",))
        self.assertEqual(builds.entry_builds(module, Path("plain.py")), ("1602",))
        module.BUILD = "2001"
        self.assertEqual(builds.entry_builds(module, Path("chat_notice_1602.py")), ("2001",))
        module.BUILD_IDS = ("1602", "2001")
        self.assertEqual(builds.entry_builds(module, Path("chat_notice_1602.py")),
                         ("1602", "2001"))


class PlanTests(unittest.TestCase):
    """The real exes drive these; they are skipped when a build is not present."""

    def _source(self, build_id):
        exe = builds.by_id(build_id).find_exe()
        if exe is None:
            self.skipTest(f"build {build_id} exe not available")
        return exe.read_bytes()

    def test_1602_builtin_plan_is_unchanged(self):
        from mods.clientside.src import build_pbmod
        source = self._source("1602")
        mods = build_pbmod.default_mods(source, extra_mods=False)
        self.assertEqual(len(mods), 13)
        _patched, report = pbmod.apply_mods(source, mods)
        self.assertEqual(len(report), 75)
        self.assertEqual({mod["target_build"] for mod in mods}, {2026121602})

    def test_2001_plan_builds_only_ported_mods(self):
        from mods.clientside.src import build_pbmod
        source = self._source("2001")
        skipped = []
        mods = build_pbmod.default_mods(source, extra_mods=False,
                                        on_skip=lambda name, build: skipped.append((name, build)))
        roster = {"creative-unlocker", "test-realm", "v-trigger", "tp-command",
                  "god-mode", "slash-prefix", "pose-motion", "tpa-unlocker",
                  "chat-channels", "styled-chat-format", "summon-1602",
                  "back-command", "no-splash", "auto-reconnect"}
        built = {mod["name"] for mod in mods}
        skipped_names = {name for name, _build in skipped}
        # every roster entry is either built for 2001 or skipped exactly once
        self.assertEqual(built | skipped_names, roster)
        self.assertEqual(built & skipped_names, set())
        self.assertEqual({build for _name, build in skipped}, {"2001"})
        self.assertEqual({mod["target_build"] for mod in mods}, {2026122001} if mods else set())
        # no-splash is ported to 2001 in this tree
        self.assertIn("no-splash", built)
        _patched, report = pbmod.apply_mods(source, mods)
        self.assertEqual(len(report), sum(len(mod["patches"]) for mod in mods))

    def test_2103_plan_builds_the_ported_mods(self):
        from mods.clientside.src import build_pbmod
        source = self._source("2103")
        skipped = []
        mods = build_pbmod.default_mods(source, extra_mods=False,
                                        on_skip=lambda name, build: skipped.append((name, build)))
        built = {mod["name"] for mod in mods}
        # The unlock family, pose-motion and no-splash are ported to 2103.
        self.assertTrue({"creative-unlocker", "test-realm", "tpa-unlocker",
                         "pose-motion", "no-splash"} <= built)
        # Every other roster mod is skipped for 2103, never built from 2001.
        self.assertEqual({build for _name, build in skipped},
                         {"2103"} if skipped else set())
        self.assertEqual({mod["target_build"] for mod in mods}, {2026122103})
        _patched, report = pbmod.apply_mods(source, mods)
        self.assertEqual(len(report), sum(len(mod["patches"]) for mod in mods))

    def test_a_declared_table_with_wrong_bytes_still_hard_fails(self):
        source = self._source("2001")
        build = builds.by_id("2001")
        cave = caves.cave("2001", "xdata_padding")
        mod = {"name": "fake", "version": "0", "target_build": build.number,
               "target_sha256": build.sha256,
               "patches": [{"name": "stub", "va": cave.va,
                            "original": b"\xcc" * 16, "patch": b"\x90" * 16}]}
        with self.assertRaisesRegex(pbmod.ModError, "expected"):
            pbmod.apply_mods(source, [mod])


class CaveMapTests(unittest.TestCase):
    def test_every_map_belongs_to_a_registered_build(self):
        # A registered build may still be waiting for its cave map (the port
        # that maps it is a separate task); an orphan map is always a bug.
        self.assertLessEqual(set(caves.CAVES), set(builds.ids()))
        self.assertIn(builds.DEFAULT_ID, caves.CAVES)
        for build_id, entries in caves.CAVES.items():
            names = list(entries)
            self.assertEqual(names, list(dict.fromkeys(names)))
            self.assertTrue(entries, build_id)

    def test_a_registered_build_without_a_map_audits_empty(self):
        unmapped = [build_id for build_id in builds.ids() if build_id not in caves.CAVES]
        for build_id in unmapped:
            with self.subTest(build=build_id):
                self.assertEqual(caves.for_build(build_id), {})
                self.assertEqual(caves.audit_status(build_id), ([], []))

    def test_caves_do_not_overlap(self):
        for build_id, entries in caves.CAVES.items():
            ordered = sorted(entries.values(), key=lambda cave: cave.va)
            for first, second in zip(ordered, ordered[1:]):
                self.assertLessEqual(first.va + first.size, second.va,
                                     f"{build_id}: {first.name} overlaps {second.name}")

    def test_slots_fit_inside_their_cave(self):
        for build_id, entries in caves.CAVES.items():
            for cave in entries.values():
                for slot in cave.slots:
                    self.assertGreaterEqual(slot.offset, 0,
                                            f"{build_id}: {cave.name}/{slot.mod}")
                    self.assertLessEqual(slot.offset + slot.size, cave.size,
                                         f"{build_id}: {cave.name}/{slot.mod}")

    def test_1602_anchors_match_the_mod_constants(self):
        self.assertEqual(caves.cave("1602", "xdata_padding").va, slash_prefix_1207.STUB_ADDRESS)
        self.assertEqual(caves.cave("1602", "idata_padding").va, slash_prefix_1207.SPAWN_STUB_ADDRESS)
        self.assertEqual(caves.cave("1602", "rsrc_padding").va, slash_prefix_1207.WE_STUB_ADDRESS)
        self.assertEqual(caves.cave("1602", "reloc_tail").va, slash_prefix_1207.CLEAR_STUB_ADDRESS - 0x300)
        self.assertEqual(caves.cave("1602", "reloc_tail").va + 0x110, god_mode_1207.STUB_ADDRESS)
        self.assertEqual(caves.cave("1602", "reloc_tail").va + 0x460, slash_prefix_1207.HELPER_ADDRESS)
        self.assertEqual(caves.cave("1602", "data_padding").va,
                         caves.cave("1602", "data_padding").slots[0].offset + 0x14233B3B0)

    def test_1602_slots_match_the_builtin_plan(self):
        exe = builds.by_id("1602").find_exe()
        if exe is None:
            self.skipTest("1602 exe not available")
        from mods.clientside.src import build_pbmod
        pe = _pe(exe)
        base = pe.OPTIONAL_HEADER.ImageBase

        def file_offset(va):
            rva = va - base
            if rva < pe.OPTIONAL_HEADER.SizeOfHeaders:
                return rva
            for section in pe.sections:
                if (section.VirtualAddress
                        <= rva < section.VirtualAddress + max(section.SizeOfRawData,
                                                             section.Misc_VirtualSize)):
                    return section.PointerToRawData + (rva - section.VirtualAddress)
            return None

        mods = build_pbmod.default_mods(exe.read_bytes(), extra_mods=False)
        names = {mod["name"] for mod in mods}
        patches = {(mod["name"], patch["name"]): patch
                   for mod in mods for patch in mod["patches"]}
        for cave in caves.for_build("1602").values():
            for slot in cave.slots:
                if slot.mod not in names:
                    continue
                patch = patches.get((slot.mod, slot.patch))
                self.assertIsNotNone(patch, f"{slot.mod}/{slot.patch}")
                self.assertEqual(len(patch["patch"]), slot.size, f"{slot.mod}/{slot.patch}")
                where = cave.va + slot.offset
                if "va" in patch:
                    self.assertEqual(patch["va"], where, f"{slot.mod}/{slot.patch}")
                else:
                    self.assertEqual(patch["offset"], file_offset(where),
                                     f"{slot.mod}/{slot.patch}")

    def test_caves_are_mapped_zero_space_in_the_exe(self):
        for build in builds.all():
            exe = build.find_exe()
            if exe is None or build.id not in caves.CAVES:
                continue
            pe = _pe(exe)
            data = Path(exe).read_bytes()
            base = pe.OPTIONAL_HEADER.ImageBase
            header_end = base + pe.OPTIONAL_HEADER.SizeOfHeaders
            for cave in caves.for_build(build.id).values():
                end = cave.va + cave.size
                if cave.section == ".headers":
                    self.assertLessEqual(end, header_end, cave.name)
                    self.assertEqual(data[cave.va - base:end - base], bytes(cave.size), cave.name)
                    continue
                section = next(s for s in pe.sections
                               if s.Name.rstrip(b"\0") == cave.section.encode())
                start_rva = section.VirtualAddress
                raw_end = start_rva + section.SizeOfRawData
                virtual = max(section.Misc_VirtualSize, section.SizeOfRawData)
                mapped_end = start_rva + ((virtual + 0xFFF) & ~0xFFF)
                rva = cave.va - base
                self.assertGreaterEqual(rva, start_rva, cave.name)
                self.assertLessEqual(rva + cave.size, mapped_end, cave.name)
                if cave.section != ".bss":
                    backed_end = min(rva + cave.size, raw_end)
                    if backed_end > rva:
                        offset = section.PointerToRawData + (rva - start_rva)
                        self.assertEqual(data[offset:offset + backed_end - rva],
                                         bytes(backed_end - rva), cave.name)


if __name__ == "__main__":
    unittest.main()
