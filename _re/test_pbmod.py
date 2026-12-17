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

from mods.clientside.src import build_pbmod, launcher, memory_patch, pbmod, unlock_1207

INSTALLED = Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates" / "2026121207" / "Pebble" / "Pebble.exe"
HAVE = INSTALLED.is_file() and hashlib.sha256(INSTALLED.read_bytes()).hexdigest() == unlock_1207.SOURCE_SHA256


def fake_package(path, manifest):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("mod.json", json.dumps(manifest))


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


@unittest.skipUnless(HAVE, "installed 2026121207 build not available")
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
            "tpa-offline-branch-mirror-gate", "visit-helper-mirror-gate",
            "home-mirror-gate", "friends-panel-mirror-flag",
            "friends-panel-mirror-gate"])
        patched, report = pbmod.apply_mods(self.source, [mod])
        self.assertEqual(len(report), 7)
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        for va, expected in (
                (0x1400DF830, "eb18"), (0x1400DFF12, "eb18"),
                (0x1400DF959, "909090909090"),
                (0x1400E00BD, "909090909090909090"),
                (0x140069D68, "eb1d"),
                (0x1402C545D, "bd010000009090"),
                (0x1402C83E8, "80b8c03b0000ff")):
            off = pe.get_offset_from_rva(va - 0x140000000)
            self.assertEqual(patched[off:off + len(bytes.fromhex(expected))].hex(),
                             expected)

    def test_all_builtin_mods_apply_together(self):
        mods = build_pbmod.default_mods(self.source)
        self.assertEqual({m["name"] for m in mods}, {
            "creative-unlocker", "test-realm", "v-trigger", "tp-command",
            "summon-unlocker", "god-mode", "speed-command", "tpa-unlocker",
            "slash-prefix", "pose-motion", "chat-channels", "chat-notice",
            "styled-chat-format", "full-illumination"})
        combined, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), 79)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        # /v stub must not overlap tp-command's .text padding.
        self.assertNotEqual(combined, self.source)
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        # The /tpa mirror gate and /visit helper gate are both applied.
        off = pe.get_offset_from_rva(0x1400DF830 - 0x140000000)
        self.assertEqual(combined[off:off + 2], b"\xeb\x18")
        off = pe.get_offset_from_rva(0x1400E00BD - 0x140000000)
        self.assertEqual(combined[off:off + 9], b"\x90" * 9)

    def test_tp_command_package_reproduces_the_bridge_exactly(self):
        from mods.clientside.src import tp_bridge_1207 as bridge
        target = self.dir / "tp-command.pbmod"
        pbmod.write(target, build_pbmod.tp_command(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-stub-padding", "stub", "hook"])

    def test_summon_unlocker_package_reproduces_the_bridge_exactly(self):
        from mods.clientside.src import summon_unlock_1207 as bridge
        target = self.dir / "summon-unlocker.pbmod"
        pbmod.write(target, build_pbmod.summon_unlocker(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-rdata-padding", "rdata-executable", "stub",
                          "dot-stub", "hook", "dot-hook"])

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
        from mods.clientside.src import full_illumination_1207 as bridge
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

    def test_god_mode_package_reproduces_the_bridge_exactly(self):
        from mods.clientside.src import god_mode_1207 as bridge
        target = self.dir / "god-mode.pbmod"
        pbmod.write(target, build_pbmod.god_mode(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-data-padding", "data-executable", "stub",
                          "chat-hook", "damage-hook"])

    def test_speed_command_package_reproduces_the_bridge_exactly(self):
        from mods.clientside.src import speed_1207 as bridge
        target = self.dir / "speed-command.pbmod"
        pbmod.write(target, build_pbmod.speed_command(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-tls-padding", "tls-executable", "stub",
                          "chat-hook", "stat-hook"])

    def test_slash_prefix_package_reproduces_the_bridge_exactly(self):
        from mods.clientside.src import slash_prefix_1207 as bridge
        target = self.dir / "slash-prefix.pbmod"
        pbmod.write(target, build_pbmod.slash_prefix(self.source))
        from_package, report = pbmod.apply_mods(self.source, [pbmod.load(target)])
        self.assertEqual(from_package, bridge.patch_image(self.source))
        self.assertEqual([name for _, name, _ in report],
                         ["map-xdata-padding", "xdata-executable", "stub",
                          "map-idata-padding", "idata-executable", "spawn-stub",
                          "gold-stub", "clear-stub", "map-rsrc-padding",
                          "rsrc-executable", "worldedit-stub",
                          "map-pdata-padding", "pdata-executable",
                          "spawn-helper", "tick-hook", "hook"])

    def test_summon_unlocker_combines_with_tp_command(self):
        mods = [build_pbmod.creative_unlocker(), build_pbmod.tp_command(self.source),
                build_pbmod.summon_unlocker(self.source)]
        combined, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        from mods.clientside.src import tp_bridge_1207, summon_unlock_1207
        self.assertEqual(combined.count(tp_bridge_1207.make_stub(0x141E802F0)), 1)
        self.assertEqual(combined.count(summon_unlock_1207.make_stub()), 1)
        self.assertEqual(combined.count(summon_unlock_1207.make_dot_stub()), 1)

    def test_god_mode_combines_with_existing_client_mods(self):
        from mods.clientside.src import god_mode_1207
        mods = [build_pbmod.creative_unlocker(), build_pbmod.tp_command(self.source),
                build_pbmod.summon_unlocker(self.source),
                build_pbmod.god_mode(self.source)]
        combined, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        self.assertEqual(combined.count(god_mode_1207.make_stub()), 1)

    def test_speed_command_combines_with_all_client_mods(self):
        from mods.clientside.src import speed_1207
        mods = [build_pbmod.creative_unlocker(), build_pbmod.tp_command(self.source),
                build_pbmod.summon_unlocker(self.source),
                build_pbmod.god_mode(self.source),
                build_pbmod.speed_command(self.source)]
        combined, report = pbmod.apply_mods(self.source, mods)
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        self.assertEqual(combined.count(speed_1207.make_stub()), 1)

    def test_all_three_packages_apply_together(self):
        mods = [build_pbmod.creative_unlocker(), build_pbmod.test_realm(),
                build_pbmod.v_trigger(self.source)]
        paths = []
        for mod in mods:
            path = self.dir / f"{mod['name']}.pbmod"
            pbmod.write(path, mod)
            paths.append(path)
        combined, report = pbmod.apply_mods(self.source, [pbmod.load(p) for p in paths])
        self.assertEqual(len(report), sum(len(m["patches"]) for m in mods))
        unlock_only, _ = unlock_1207.patch_image(self.source)
        # every unlock byte survives alongside the bridge edits
        for _, va, _original, replacement in unlock_1207.SCALAR_PATCHES:
            offset = unlock_1207.pefile.PE(data=self.source, fast_load=True).get_offset_from_rva(va - unlock_1207.IMAGE_BASE)
            self.assertEqual(combined[offset:offset + len(replacement)], replacement)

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
        offset = pe.get_offset_from_rva(0x1402F312B - 0x140000000)
        broken[offset] ^= 0xFF
        # Match the tampered hash so the whole-file guard passes and the
        # per-site byte assertion is what has to catch the change.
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
        # a tampered cache file must stop the launcher instead of being replaced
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
        self.assertEqual(len(plan), 79)
        # Every mapped RVA must hit the same file bytes the on-disk patcher
        # validates, and writing the plan through the PE section map must
        # reproduce the on-disk result byte for byte.
        pe = unlock_1207.pefile.PE(data=self.source, fast_load=True)
        mapped = bytearray(self.source)
        for rva, original, patch, label in plan:
            offset = pe.get_offset_from_rva(rva)
            self.assertEqual(bytes(mapped[offset:offset + len(original)]), original, label)
            mapped[offset:offset + len(patch)] = patch
        self.assertEqual(bytes(mapped), expected)
        # Known VA and file-offset patches resolve to the expected mapped RVAs.
        by_label = {label: rva for rva, _o, _p, label in plan}
        self.assertEqual(by_label["creative-unlocker/operator-block-creative"],
                         0x140068BA4 - 0x140000000)
        reloc = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc")
        self.assertEqual(by_label["v-trigger/stub"], 0x318)
        self.assertEqual(by_label["chat-notice/stub"],
                         reloc.VirtualAddress + reloc.Misc_VirtualSize)
        self.assertEqual(by_label["chat-notice/map-reloc-padding"],
                         reloc.get_file_offset() + 8)
        pdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".pdata")
        self.assertEqual(by_label["slash-prefix/spawn-helper"],
                         pdata.VirtualAddress + pdata.Misc_VirtualSize)
        text = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".text")
        self.assertEqual(by_label["tp-command/stub"],
                         text.VirtualAddress + text.Misc_VirtualSize)
        # The same whole-file and original-byte validation still applies.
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
            self.assertEqual(len(mods), 14)
            self.assertEqual(sum(len(m["patches"]) for m in mods), 79)
            self.assertFalse(cache.exists())
        with mock.patch.object(launcher.subprocess, "Popen", return_value=fake) as popen:
            self.assertEqual(launcher.main(["--game", str(INSTALLED), "--copy",
                                            "--cache", str(cache)]), 0)
            popen.assert_not_called()
            self.assertTrue(any(cache.glob("*.exe")))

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
