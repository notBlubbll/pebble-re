"""Offline tests for the .pbmod format and launcher; never starts a game."""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

from mods.clientside.src import (build_pbmod, chat_notice_1207, god_mode_1207,
                                 launcher, memory_patch, pbmod, slash_prefix_1207,
                                 speed_1207, tp_bridge_1207, unlock_1207)


def _installed_1602():
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Pebble" / "Pebble.exe",
        Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates" / "2026121602" / "Pebble" / "Pebble.exe",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[-1]


INSTALLED = _installed_1602()
HAVE = INSTALLED.is_file() and hashlib.sha256(INSTALLED.read_bytes()).hexdigest() == unlock_1207.SOURCE_SHA256


def fake_package(path, manifest):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("mod.json", json.dumps(manifest))


def rva_to_offset(pe, rva):
    try:
        return pe.get_offset_from_rva(rva)
    except Exception:
        for section in pe.sections:
            start = section.VirtualAddress
            raw_end = start + section.SizeOfRawData
            aligned_end = (raw_end + 0xFFF) & ~0xFFF
            if raw_end <= rva < aligned_end:
                return section.PointerToRawData + (rva - start)
        raise


class ManifestValidation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "x.pbmod"

    def manifest(self, **over):
        base = {"format": "pbmod/1", "name": "demo", "version": "1", "target_build": 1,
                "target_sha256": "0" * 64,
                "patches": [{"name": "p", "va": "0x1000", "original": "90", "patch": "cc"}]}
        base.update(over)
        return base

    def test_accepts_a_minimal_package(self):
        fake_package(self.path, self.manifest())
        mod = pbmod.load(self.path)
        self.assertEqual((mod["name"], mod["patches"][0]["va"]), ("demo", 0x1000))

    def test_rejects_extra_files(self):
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr("mod.json", json.dumps(self.manifest()))
            archive.writestr("evil.py", "print('no')")
        with self.assertRaisesRegex(pbmod.ModError, "only mod.json"):
            pbmod.load(self.path)

    def test_rejects_bad_format_name_hash_and_patches(self):
        cases = {
            "format": self.manifest(format="pbmod/9"),
            "name": self.manifest(name="../escape"),
            "hash": self.manifest(target_sha256="zz"),
            "build": self.manifest(target_build="1"),
            "empty": self.manifest(patches=[]),
            "length": self.manifest(patches=[{"name": "p", "va": "0x1000", "original": "90", "patch": "cccc"}]),
            "same": self.manifest(patches=[{"name": "p", "va": "0x1000", "original": "90", "patch": "90"}]),
            "hex": self.manifest(patches=[{"name": "p", "va": "0x1000", "original": "zz", "patch": "cc"}]),
            "dupe": self.manifest(patches=[{"name": "a", "va": "0x1000", "original": "90", "patch": "cc"},
                                           {"name": "b", "va": "0x1000", "original": "90", "patch": "cc"}]),
        }
        for label, manifest in cases.items():
            with self.subTest(label):
                fake_package(self.path, manifest)
                with self.assertRaises(pbmod.ModError):
                    pbmod.load(self.path)

    def test_rejects_non_zip_and_bad_json(self):
        self.path.write_bytes(b"not a zip")
        with self.assertRaisesRegex(pbmod.ModError, "not a zip"):
            pbmod.load(self.path)
        with zipfile.ZipFile(self.path, "w") as archive:
            archive.writestr("mod.json", "{oops")
        with self.assertRaisesRegex(pbmod.ModError, "valid JSON"):
            pbmod.load(self.path)


@unittest.skipUnless(HAVE, "installed 2026121602 build not available")
class PackagesAgainstInstalledBuild(unittest.TestCase):
    def setUp(self):
        self.source = INSTALLED.read_bytes()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_packaged_mod_reproduces_the_python_patcher_exactly(self):
        target = self.dir / "creative-unlocker.pbmod"
        pbmod.write(target, build_pbmod.creative_unlocker())
        mod = pbmod.load(target)
        from_package, report = pbmod.apply_mods(self.source, [mod])
        from_python, applied = unlock_1207.patch_image(self.source)
        self.assertEqual(from_package, from_python)
        self.assertEqual([name for _, name, _ in report], applied)
        self.assertEqual(len(report), len(unlock_1207.SCALAR_PATCHES))

    def test_v_trigger_package_reproduces_the_bridge_exactly(self):
        from mods.mitm.commands import v_bridge_1207 as bridge
        target = self.dir / "v-trigger.pbmod"
        pbmod.write(target, build_pbmod.v_trigger(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report], ["stub", "hook"])

    def test_tpa_unlocker_package_has_all_mirror_gates(self):
        target = self.dir / "tpa-unlocker.pbmod"
        pbmod.write(target, build_pbmod.tpa_unlocker())
        mod = pbmod.load(target)
        self.assertEqual(mod["name"], "tpa-unlocker")
        names = [p["name"] for p in mod["patches"]]
        self.assertEqual(names, [
            "tpa-mirror-gate", "tpa-send-helper-mirror-gate",
            "visit-helper-mirror-gate", "home-mirror-gate",
            "friends-panel-mirror-flag", "friends-panel-mirror-gate"])
        patched, report = pbmod.apply_mods(self.source, [mod])
        self.assertEqual(len(report), 6)
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        for va, expected in (
                (0x1400E655E, "9090"), (0x1400E6A72, "eb18"),
                (0x1400E6C1D, "909090909090909090"),
                (0x14006E1F7, "eb19"),
                (0x14036DDAE, "bd010000009090"),
                (0x1403717CB, "80b968850000ff")):
            off = pe.get_offset_from_rva(va - 0x140000000)
            self.assertEqual(patched[off:off + len(bytes.fromhex(expected))].hex(),
                             expected)

    def test_all_builtin_mods_apply_together(self):
        mods = build_pbmod.default_mods(self.source)
        self.assertEqual({m["name"] for m in mods}, {
            "creative-unlocker", "test-realm", "v-trigger", "tp-command",
            "god-mode", "speed-command", "tpa-unlocker",
            "slash-prefix", "pose-motion", "chat-channels", "chat-notice",
            "styled-chat-format", "online-list-style", "night-vision",
            "summon-1602"})
        self.assertNotIn("full-illumination", {m["name"] for m in mods})
        combined, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), 93)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        self.assertEqual(len(combined), len(self.source) + 0x800)
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        off = pe.get_offset_from_rva(0x1400E655E - 0x140000000)
        self.assertEqual(combined[off:off + 2], b"\x90\x90")
        off = pe.get_offset_from_rva(0x1400E6C1D - 0x140000000)
        self.assertEqual(combined[off:off + 9], b"\x90" * 9)
        loaded = pbmod.make_copy_loadable(combined)
        self.assertGreaterEqual(len(loaded), len(combined))
        pe2 = unlock_1207.pefile.PE(data=loaded, fast_load=True)
        last = pe2.sections[-1]
        self.assertEqual(last.Misc_VirtualSize, 0x19000)
        self.assertEqual(last.SizeOfRawData, 0x19000)
        self.assertTrue(last.Characteristics & 0x20000000)
        self.assertTrue(last.Characteristics & 0x80000000)

    def test_tp_command_package_reproduces_the_bridge_exactly(self):
        target = self.dir / "tp-command.pbmod"
        pbmod.write(target, build_pbmod.tp_command(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, tp_bridge_1207.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report], ["stub", "hook"])

    def test_god_mode_package_reproduces_the_bridge_exactly(self):
        target = self.dir / "god-mode.pbmod"
        pbmod.write(target, build_pbmod.god_mode(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, god_mode_1207.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["stub", "chat-hook", "damage-hook"])

    def test_speed_command_package_reproduces_the_bridge_exactly(self):
        target = self.dir / "speed-command.pbmod"
        pbmod.write(target, build_pbmod.speed_command(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, speed_1207.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-tls-padding", "tls-executable", "stub",
                          "chat-hook", "stat-hook"])

    def test_slash_prefix_package_reproduces_the_bridge_exactly(self):
        target = self.dir / "slash-prefix.pbmod"
        pbmod.write(target, build_pbmod.slash_prefix(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, slash_prefix_1207.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-xdata-padding", "xdata-executable", "stub",
                          "map-idata-padding", "idata-executable", "spawn-stub",
                          "gold-stub", "map-rsrc-padding", "rsrc-executable",
                          "worldedit-stub", "slash-we-replace",
                          "slash-we-replace-hook", "clear-stub", "spawn-helper",
                          "tick-hook", "hook"])
        target = self.dir / "slash-prefix-server.pbmod"
        pbmod.write(target, build_pbmod.slash_prefix(self.source, "server"))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package,
                         slash_prefix_1207.patch_image(self.source, "server"))
        self.assertEqual(len(report), 16)

    def test_chat_channels_package_forces_channel_chat_branch(self):
        from mods.clientside.src import chat_channels_1207 as bridge
        target = self.dir / "chat-channels.pbmod"
        pbmod.write(target, build_pbmod.chat_channels(self.source))
        mod = pbmod.load(target)
        self.assertEqual([p["name"] for p in mod["patches"]],
                         ["channel-chat-send-branch"])
        patched, report = pbmod.apply_mods(self.source, [mod])
        self.assertEqual(patched, bridge.patch_image(self.source))
        self.assertEqual(len(report), 1)
        off = self.source.find(bridge.CHAT_BRANCH_ORIGINAL)
        self.assertNotEqual(off, -1)
        self.assertEqual(patched[off:off + len(bridge.CHAT_BRANCH_ORIGINAL)],
                         bridge.CHAT_BRANCH_PATCH)

    def test_full_illumination_package_patches_the_embedded_shader(self):
        from mods.clientside.archive import full_illumination_1207 as bridge
        target = self.dir / "full-illumination.pbmod"
        pbmod.write(target, build_pbmod.full_illumination(self.source))
        mod = pbmod.load(target)
        self.assertEqual([p["name"] for p in mod["patches"]], ["shader-light-curve"])
        patched, report = pbmod.apply_mods(self.source, [mod])
        self.assertEqual(patched, bridge.patch_image(self.source))
        self.assertEqual(len(report), 1)
        off = self.source.find(bridge.CURVE_ORIGINAL)
        self.assertNotEqual(off, -1)
        self.assertEqual(patched[off:off + len(bridge.CURVE_ORIGINAL)],
                         bridge.CURVE_REPLACEMENT)

    def test_full_illumination_is_archived_not_in_default_roster(self):
        default = build_pbmod.default_mods(self.source)
        archived = build_pbmod.archived_mods(self.source)
        self.assertNotIn("full-illumination", {m["name"] for m in default})
        self.assertEqual([m["name"] for m in archived], ["full-illumination"])
        _combined, report = pbmod.apply_mods(self.source, default + archived)
        self.assertEqual(len(report), 94)

    def test_chat_notice_package_reproduces_the_bridge_exactly(self):
        target = self.dir / "chat-notice.pbmod"
        pbmod.write(target, build_pbmod.chat_notice(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, chat_notice_1207.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-reloc-padding", "reloc-executable", "stub",
                          "helper", "snowman-handler", "immune-stub",
                          "snowman-immune", "rightclick-stub",
                          "snowman-rightclick-nop", "hook"])

    def test_night_vision_package_reproduces_the_patcher_exactly(self):
        from mods.clientside.src import night_vision_1602 as bridge
        target = self.dir / "night-vision.pbmod"
        pbmod.write(target, build_pbmod.night_vision(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["data-executable", "bss-state-space",
                          "max-effect-duration", "stub", "hook"])
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        hook = pe.get_offset_from_rva(bridge.HOOK - bridge.IMAGE_BASE)
        self.assertEqual(from_package[hook:hook + len(bridge.HOOK_ORIGINAL)],
                         bridge.make_hook_jump())
        stub = pe.get_offset_from_rva(bridge.STUB_ADDRESS - bridge.IMAGE_BASE)
        self.assertEqual(from_package[stub:stub + len(bridge.STUB)], bridge.STUB)
        self.assertEqual(from_package[bridge.DATA_CHARS_OFFSET:bridge.DATA_CHARS_OFFSET + 4],
                         bridge.DATA_CHARS_PATCH)
        self.assertEqual(from_package[bridge.BSS_VSIZE_OFFSET:bridge.BSS_VSIZE_OFFSET + 4],
                         bridge.BSS_VSIZE_PATCH)
        const = pe.get_offset_from_rva(bridge.MAX_DURATION_VA - bridge.IMAGE_BASE)
        self.assertEqual(from_package[const:const + 4], bridge.MAX_DURATION_PATCH)

    def test_pose_motion_package_matches_python_patcher(self):
        from mods.clientside.src import pose_motion_1207 as bridge
        target = self.dir / "pose-motion.pbmod"
        pbmod.write(target, build_pbmod.pose_motion(self.source))
        patched, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(patched, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report], ["pose-motion-branch"])

    def test_tail_mods_combine_without_overlap(self):
        mods = [build_pbmod.tp_command(self.source),
                build_pbmod.god_mode(self.source),
                build_pbmod.slash_prefix(self.source)]
        combined, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        self.assertEqual(combined.count(tp_bridge_1207.make_stub()), 1)
        self.assertEqual(combined.count(god_mode_1207.make_stub()), 1)
        self.assertEqual(combined.count(slash_prefix_1207.make_stub()), 1)
        self.assertEqual(combined.count(slash_prefix_1207.make_clear_stub()), 1)
        self.assertEqual(combined.count(slash_prefix_1207.make_helper()), 1)

    def test_wrong_target_is_refused(self):
        mod = pbmod.load(self._packaged())
        mod = dict(mod, target_sha256="0" * 64)
        with self.assertRaisesRegex(pbmod.ModError, "not this file"):
            pbmod.apply_mods(self.source, [mod])

    def test_overlapping_mods_are_refused(self):
        first = pbmod.load(self._packaged())
        second = dict(first, name="copy")
        with self.assertRaisesRegex(pbmod.ModError, "overlaps"):
            pbmod.apply_mods(self.source, [first, second])

    def test_tampered_source_is_refused_at_the_site(self):
        mod = pbmod.load(self._packaged())
        broken = bytearray(self.source)
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        _name, va, original, _replacement = unlock_1207.SCALAR_PATCHES[0]
        offset = pe.get_offset_from_rva(va - 0x140000000)
        broken[offset] ^= 0xFF
        mod = dict(mod, target_sha256=hashlib.sha256(bytes(broken)).hexdigest())
        with self.assertRaisesRegex(pbmod.ModError, "expected"):
            pbmod.apply_mods(bytes(broken), [mod])

    def test_launcher_reuses_and_never_overwrites(self):
        packaged = self._packaged()
        target, report, reused = launcher.build(INSTALLED, [pbmod.load(packaged)], self.dir / "cache")
        self.assertFalse(reused)
        self.assertTrue(target.exists())
        self.assertEqual(target.read_bytes(), unlock_1207.patch_image(self.source)[0])
        again, _, reused = launcher.build(INSTALLED, [pbmod.load(packaged)], self.dir / "cache")
        self.assertTrue(reused)
        self.assertEqual(again, target)
        target.write_bytes(b"x" * 16)
        with self.assertRaises(SystemExit):
            launcher.build(INSTALLED, [pbmod.load(packaged)], self.dir / "cache")

    def test_launcher_dry_run_and_list_write_nothing(self):
        packaged = self._packaged()
        cache = self.dir / "cache"
        self.assertEqual(launcher.main(["--mod", str(packaged), "--dry-run", "--cache", str(cache)]), 0)
        self.assertEqual(launcher.main(["--mod", str(packaged), "--list"]), 0)
        self.assertFalse(cache.exists())

    def test_memory_patch_plan_matches_file_patcher_for_every_builtin_mod(self):
        mods = build_pbmod.default_mods(self.source)
        expected, report = pbmod.apply_mods(self.source, mods)
        plan = memory_patch.memory_patch_plan(self.source, mods)
        self.assertEqual(len(plan), len(report))
        self.assertEqual(len(plan), 93)
        # Every mapped RVA must hit the same file bytes the on-disk patcher
        # validates, and writing the plan through the PE section map must
        # reproduce the on-disk result byte for byte.
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        mapped = bytearray(self.source)
        for rva, original, patch, label in plan:
            offset = rva_to_offset(pe, rva)
            if len(mapped) < offset + len(patch):
                mapped.extend(bytes(offset + len(patch) - len(mapped)))
            self.assertEqual(bytes(mapped[offset:offset + len(original)]), original, label)
            mapped[offset:offset + len(patch)] = patch
        self.assertEqual(bytes(mapped), expected)
        by_label = {label: rva for rva, _o, _p, label in plan}
        self.assertEqual(by_label["creative-unlocker/operator-block-creative"],
                         0x14006D25D - 0x140000000)
        reloc = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc")
        self.assertEqual(by_label["v-trigger/stub"], 0x318)
        self.assertEqual(by_label["chat-notice/stub"],
                         reloc.VirtualAddress + reloc.Misc_VirtualSize)
        self.assertEqual(by_label["chat-notice/map-reloc-padding"],
                         reloc.get_file_offset() + 8)
        self.assertEqual(by_label["slash-prefix/spawn-helper"],
                         slash_prefix_1207.HELPER_ADDRESS - 0x140000000)
        self.assertEqual(by_label["slash-prefix/clear-stub"],
                         slash_prefix_1207.CLEAR_STUB_ADDRESS - 0x140000000)
        self.assertEqual(by_label["tp-command/stub"],
                         tp_bridge_1207.STUB_ADDRESS - 0x140000000)
        self.assertEqual(by_label["god-mode/stub"],
                         god_mode_1207.STUB_ADDRESS - 0x140000000)
        wrong = dict(mods[0], target_sha256="0" * 64)
        with self.assertRaisesRegex(pbmod.ModError, "not this file"):
            memory_patch.memory_patch_plan(self.source, [wrong])

    def test_launcher_launch_defaults_to_memory_and_copy_is_explicit(self):
        packaged = self._packaged()
        cache = self.dir / "cache"
        fake = mock.Mock(pid=4242)
        fake.wait.return_value = 0
        with mock.patch.object(memory_patch, "launch_patched", return_value=fake) as launch, \
                mock.patch.object(launcher.subprocess, "Popen", return_value=fake) as popen:
            self.assertEqual(launcher.main(["--mod", str(packaged), "--launch",
                                            "--cache", str(cache)]), 0)
            launch.assert_called_once()
            popen.assert_not_called()
            self.assertFalse(cache.exists())
        with mock.patch.object(memory_patch, "launch_patched", return_value=fake) as launch, \
                mock.patch.object(launcher.subprocess, "Popen", return_value=fake) as popen:
            self.assertEqual(launcher.main(["--mod", str(packaged), "--launch", "--copy",
                                            "--cache", str(cache)]), 0)
            launch.assert_not_called()
            popen.assert_called_once()
            self.assertTrue(any(cache.glob("*.exe")))

    def test_launcher_uses_builtin_python_mods_without_packages(self):
        cache = self.dir / "cache"
        fake = mock.Mock(pid=4242)
        fake.wait.return_value = 0
        with mock.patch.object(memory_patch, "launch_patched", return_value=fake) as launch, \
                mock.patch.object(launcher.subprocess, "Popen", return_value=fake) as popen:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--launch",
                                            "--cache", str(cache)]), 0)
            launch.assert_called_once()
            popen.assert_not_called()
            mods = launch.call_args.args[1]
            self.assertEqual(len(mods), 15)
            self.assertEqual(sum(len(m["patches"]) for m in mods), 93)
            self.assertNotIn("full-illumination", {m["name"] for m in mods})
            self.assertFalse(cache.exists())
        with mock.patch.object(memory_patch, "launch_patched", return_value=fake) as launch:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--launch",
                                            "--archived", "--cache", str(cache)]), 0)
            mods = launch.call_args.args[1]
            self.assertEqual(len(mods), 16)
            self.assertEqual(sum(len(m["patches"]) for m in mods), 94)
            self.assertIn("full-illumination", {m["name"] for m in mods})
        with mock.patch.object(launcher.subprocess, "Popen", return_value=fake) as popen:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--copy",
                                            "--cache", str(cache)]), 0)
            popen.assert_not_called()
            self.assertTrue(any(cache.glob("*.exe")))
            built = next(cache.glob("*.exe")).read_bytes()
            pe = unlock_1207.pefile.PE(data=built, fast_load=True)
            self.assertEqual(pe.sections[-1].Misc_VirtualSize, 0x19000)

    def test_local_and_proxy_presets_fill_launch_environment(self):
        fake = mock.Mock(pid=4242)
        fake.wait.return_value = 0
        with mock.patch.object(memory_patch, "launch_patched", return_value=fake) as launch:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--launch",
                                            "--local"]), 0)
            env = launch.call_args.args[2]
            self.assertEqual(env["PEBBLE_SERVER"], "127.0.0.1:28444")
            self.assertEqual(env["PEBBLE_SERVER_NAME"], "Pebble custom")
            self.assertEqual(env["PEBBLE_WEB_URL"], "http://127.0.0.1:28081")
            self.assertTrue(env["PEBBLE_SAVES"].endswith("local-profile"))
        with mock.patch.object(memory_patch, "launch_patched", return_value=fake) as launch:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--launch",
                                            "--proxy"]), 0)
            env = launch.call_args.args[2]
            self.assertEqual(env["PEBBLE_SERVER"], "127.0.0.1:28443")
            self.assertEqual(env["PEBBLE_SERVER_NAME"], "Pebble proxy")
            self.assertEqual(env["PEBBLE_WEB_URL"], "https://pebbleworlds.com")

    def _packaged(self):
        target = self.dir / f"p{len(list(self.dir.iterdir()))}.pbmod"
        pbmod.write(target, build_pbmod.creative_unlocker())
        return target


if __name__ == "__main__":
    unittest.main()
