"""Testes básicos do motor (sem Qt): manifesto, download, AVB e perfis de dispositivo."""
from __future__ import annotations

import hashlib
import json
import tempfile
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from core.avb import AvbManager, avb_flags
from core.binary_manager import TOOLS, BinaryManager, normalize_manifest
from core.config import ASSETS_DIR, ROOT_DIR
from core.device_profiles import DeviceProfile, DeviceProfileManager

REPO = ROOT_DIR


def _manager(tmp: str, platform_key: str = "linux_x64") -> BinaryManager:
    return BinaryManager(base_dir=Path(tmp), platform_key=platform_key)


class ManifestTests(unittest.TestCase):
    def test_real_manifest_covers_all_tools(self):
        data = json.loads((REPO / "binaries" / "manifest.json").read_text(encoding="utf-8"))
        normalized = normalize_manifest(data)
        for plat in ("windows", "linux_x64", "android_arm64"):
            self.assertIn("avbtool", normalized[plat])
            self.assertIn("magiskboot", normalized[plat])
        # Toda ferramenta com download em alguma plataforma tem categoria no manifesto.
        for name in TOOLS:
            entry = data["tools"].get(name)
            self.assertIsNotNone(entry, f"{name} ausente do manifesto")
            self.assertIn("category", entry)
        # Cobertura de URLs por plataforma: só ficam sem URL as exceções documentadas
        # (signapk via shim/apksigner, fsck.erofs no Windows via Cygwin, lpflash no
        # Windows e f2fs no Android via pacote do sistema).
        allowed_without_url = {
            "windows": {"lpflash", "fsck.erofs", "signapk"},
            "linux_x64": {"signapk"},
            "android_arm64": {"mkfs.f2fs", "sload.f2fs", "signapk"},
        }
        for plat, allowed in allowed_without_url.items():
            for name in TOOLS:
                if name not in allowed:
                    self.assertIn(
                        name, normalized[plat],
                        f"{name} sem URL no manifesto para {plat}",
                    )

    def test_schema_v1_shape(self):
        # Formato enviado pelo usuário (schema_version 1 + cross_platform_jars).
        data = {
            "schema_version": 1,
            "platforms": {
                "windows": {
                    "target_dir": "binaries/windows",
                    "tools": [
                        {
                            "name": "payload-dumper-go.exe",
                            "category": "extraction",
                            "url": "https://example.invalid/pdg.tar.gz",
                            "archive_type": "tar.gz",
                            "extract_files": ["payload-dumper-go.exe"],
                            "required": True,
                        }
                    ],
                },
                "linux_x64": {
                    "target_dir": "binaries/linux_x64",
                    "tools": [
                        {
                            "name": "magiskboot",
                            "url": "https://example.invalid/Magisk.apk",
                            "archive_type": "apk_lib",
                            "apk_entry": "lib/x86_64/libmagiskboot.so",
                            "extract_files": ["magiskboot"],
                        }
                    ],
                },
            },
            "cross_platform_jars": [
                {"name": "avbtool.py", "url": "https://example.invalid/avbtool.py?format=TEXT", "encoding": "base64"}
            ],
        }
        normalized = normalize_manifest(data)
        self.assertEqual(
            normalized["windows"]["payload-dumper-go"]["member"], "payload-dumper-go.exe"
        )
        self.assertEqual(normalized["linux_x64"]["magiskboot"]["archive"], "zip")
        self.assertEqual(normalized["linux_x64"]["magiskboot"]["member"], "lib/x86_64/libmagiskboot.so")
        self.assertEqual(normalized["android_arm64"]["avbtool"]["encoding"], "base64")

    def test_legacy_shape_still_works(self):
        normalized = normalize_manifest({"linux_x64": {"7z": "https://example.invalid/7z"}})
        self.assertEqual(normalized["linux_x64"]["7z"]["url"], "https://example.invalid/7z")


class BinaryManagerTests(unittest.TestCase):
    def test_tool_filenames_per_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            win = _manager(tmp, "windows")
            self.assertEqual(win.tool_filename("7z"), "7z.exe")
            self.assertEqual(win.tool_filename("avbtool"), "avbtool.py")
            self.assertEqual(win.tool_filename("lpadd"), "lpadd.exe")
            lin = _manager(tmp, "linux_x64")
            self.assertEqual(lin.tool_filename("avbtool"), "avbtool.py")
            self.assertEqual(lin.tool_filename("signapk"), "signapk")

    def _serve_once(self, payload: bytes):
        """Sobe um servidor HTTP local servindo `payload` como /toolbin."""
        serve_dir = tempfile.mkdtemp()

        class Quiet(SimpleHTTPRequestHandler):
            def log_message(self, *a):  # noqa: D102
                pass

        Path(serve_dir, "toolbin").write_bytes(payload)
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=serve_dir))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server, f"http://127.0.0.1:{server.server_address[1]}/toolbin"

    def test_download_progress_checksum_and_executable(self):
        try:
            import requests  # noqa: F401
        except ImportError:
            self.skipTest("requests não instalado")
        payload = b"\x7fELF fake-tool-binary"
        sha = hashlib.sha256(payload).hexdigest()
        server, url = self._serve_once(payload)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                mgr = _manager(tmp)
                progress = []
                dest = mgr.download_tool(
                    "faktool",
                    {"url": url, "sha256": sha},
                    on_progress=lambda done, total: progress.append(done),
                )
                self.assertTrue(dest.exists())
                self.assertEqual(dest.read_bytes(), payload)
                self.assertTrue(progress and progress[-1] == len(payload))
                with self.assertRaises(ValueError):
                    mgr.download_tool(
                        "faktool",
                        {"url": url, "sha256": "0" * 64},
                    )
                self.assertFalse(dest.exists())  # checksum inválido remove o arquivo
        finally:
            server.shutdown()

    def test_download_sha256_optional_when_empty_or_null(self):
        try:
            import requests  # noqa: F401
        except ImportError:
            self.skipTest("requests não instalado")
        payload = b"tool-without-pinned-checksum"
        server, url = self._serve_once(payload)
        try:
            for sha_value in ("", None):
                with tempfile.TemporaryDirectory() as tmp:
                    mgr = _manager(tmp)
                    dest = mgr.download_tool("faktool", {"url": url, "sha256": sha_value})
                    self.assertEqual(dest.read_bytes(), payload)
            with tempfile.TemporaryDirectory() as tmp:
                mgr = _manager(tmp)
                dest = mgr.download_tool("faktool", {"url": url})  # sem a chave sha256
                self.assertEqual(dest.read_bytes(), payload)
        finally:
            server.shutdown()

    def test_download_retries_on_transient_404(self):
        try:
            import requests  # noqa: F401
        except ImportError:
            self.skipTest("requests não instalado")
        from unittest import mock

        payload = b"tool-after-retry"
        serve_dir = tempfile.mkdtemp()
        Path(serve_dir, "toolbin").write_bytes(payload)
        hits = {"n": 0}

        class Flaky(SimpleHTTPRequestHandler):
            def log_message(self, *a):  # noqa: D102
                pass

            def do_GET(self):  # noqa: N802
                hits["n"] += 1
                if hits["n"] == 1:
                    self.send_error(404)
                    return
                super().do_GET()

        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Flaky, directory=serve_dir))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                mgr = _manager(tmp)
                url = f"http://127.0.0.1:{server.server_address[1]}/toolbin"
                with mock.patch("time.sleep", return_value=None):
                    dest = mgr.download_tool("faktool", {"url": url})
                self.assertEqual(dest.read_bytes(), payload)
                self.assertGreaterEqual(hits["n"], 2)
        finally:
            server.shutdown()

    def test_resolve_fallback_system_dirs(self):
        import os
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            mgr = _manager(tmp)
            fake_dir = Path(tmp) / "sbin"
            fake_dir.mkdir()
            fake = fake_dir / "simg2img"
            fake.write_text("#!/bin/sh\n", encoding="utf-8")
            fake.chmod(0o755)
            empty_path = str(Path(tmp) / "emptybin")
            Path(empty_path).mkdir()
            # Isola do ROOT_DIR/binaries real (pode estar populado na máquina de teste).
            with mock.patch.dict(os.environ, {"PATH": empty_path}), \
                    mock.patch("core.binary_manager.ROOT_DIR", Path(tmp) / "emptyroot"), \
                    mock.patch.object(BinaryManager, "_system_dirs", return_value=[fake_dir]):
                status = mgr.resolve("simg2img")
            self.assertTrue(status.exists)
            self.assertEqual(status.source, "system")
            self.assertEqual(status.path, fake)

    def test_link_system_tools_creates_symlinks(self):
        import os
        from unittest import mock

        if os.name != "posix":
            self.skipTest("symlinks POSIX apenas")
        with tempfile.TemporaryDirectory() as tmp:
            mgr = _manager(tmp)
            sysbin = Path(tmp) / "usrbin"
            sysbin.mkdir()
            fake = sysbin / "simg2img"
            fake.write_text("#!/bin/sh\n", encoding="utf-8")
            fake.chmod(0o755)
            with mock.patch.dict(os.environ, {"PATH": str(sysbin)}), \
                    mock.patch("core.binary_manager.ROOT_DIR", Path(tmp) / "emptyroot"):
                links = mgr.link_system_tools()
                status = mgr.resolve("simg2img")
            self.assertTrue(any(p.name == "simg2img" for p in links))
            self.assertTrue((mgr.bin_dir / "simg2img").is_symlink())
            self.assertEqual(status.source, "bundled")


class AvbTests(unittest.TestCase):
    def _avb(self) -> AvbManager:
        return AvbManager(tool_path=Path("/bin/true"))

    def test_flags_bits(self):
        self.assertEqual(avb_flags(True, False), 1)   # só verificação
        self.assertEqual(avb_flags(False, True), 2)   # só hashtree
        self.assertEqual(avb_flags(True, True), 3)    # ambos
        self.assertEqual(avb_flags(False, False), 0)

    def test_make_vbmeta_command_flags(self):
        avb = self._avb()
        cmd = avb.build_make_vbmeta_command(
            "vbmeta.img", disable_verification=True, disable_hashtree=True
        )
        self.assertIn("--flags", cmd)
        self.assertEqual(cmd[cmd.index("--flags") + 1], "3")
        cmd = avb.build_make_vbmeta_command("vbmeta.img", disable_verification=True)
        self.assertEqual(cmd[cmd.index("--flags") + 1], "1")

    def test_hash_footer_default_size_is_aligned(self):
        avb = self._avb()
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "boot.img"
            img.write_bytes(b"\0" * 5000)
            cmd = avb.build_add_hash_footer_command(img, "boot", algorithm="NONE")
            self.assertEqual(cmd[cmd.index("--partition_size") + 1], "8192")

    def test_info_parse(self):
        text = (
            "Image size:     0 bytes\n"
            "Algorithm:      SHA256_RSA2048\n"
            "Rollback Index: 0\n"
            "Flags:          3\n"
            "Descriptors:\n"
            "    (none)\n"
        )
        info = AvbManager._parse_info(text, Path("vbmeta.img"))
        self.assertEqual(info["flags"], 3)
        self.assertEqual(info["algorithm"], "SHA256_RSA2048")
        self.assertEqual(info["descriptors"], ["(none)"])

    def test_test_keys_exist(self):
        for name in ("testkey_rsa2048.pem", "testkey_rsa4096.pem"):
            key = ASSETS_DIR / "keys" / name
            self.assertTrue(key.is_file(), name)
            self.assertIn("PRIVATE KEY", key.read_text(encoding="utf-8"))


class DeviceProfileTests(unittest.TestCase):
    def test_builtin_profiles_load(self):
        mgr = DeviceProfileManager()
        profiles = {p.codename: p for p in mgr.list_profiles()}
        for codename in ("generic-ab", "generic-a-only", "generic-virtual-ab", "samsung-exynos-galaxy"):
            self.assertIn(codename, profiles)
        self.assertTrue(profiles["samsung-exynos-galaxy"].flags.get("tar_md5"))

    def test_validate_sizes(self):
        mgr = DeviceProfileManager()
        profile = DeviceProfile(codename="x", super_size=1000)
        ok = mgr.validate_sizes(profile, {"system": 600, "vendor": 400})
        self.assertTrue(ok.fits)
        self.assertEqual(ok.used_bytes, 1000)
        bad = mgr.validate_sizes(profile, {"system": 1001})
        self.assertFalse(bad.fits)
        self.assertEqual(bad.excess_bytes, 1)
        self.assertTrue(bad.errors)

    def test_from_build_prop(self):
        mgr = DeviceProfileManager()
        text = (
            "ro.product.device=acme1\n"
            "ro.product.manufacturer=acme\n"
            "ro.product.model=Acme One\n"
            "ro.product.cpu.abi=arm64-v8a\n"
            "ro.build.ab_update=true\n"
        )
        profile = mgr.profile_from_build_prop(text)
        self.assertEqual(profile.codename, "acme1")
        self.assertEqual(profile.manufacturer, "Acme")
        self.assertEqual(profile.partition_scheme, "virtual_ab")
        self.assertIsNone(profile.super_size)

    def test_from_lpdump_text(self):
        mgr = DeviceProfileManager()
        text = "\n".join([
            "Metadata slot count: 3",
            "Partition table:",
            "  Name: system_a",
            "  Size: 100",
            "  Name: vendor_a",
            "  Size: 50",
            "Group table:",
            "  Name: main",
            "  Maximum size: 9126805504",
            "Block device table:",
            "  Name: super",
            "  Size: 9126805504",
        ])
        profile = mgr.profile_from_lpdump_text(text, codename="acme1")
        self.assertEqual(profile.partition_scheme, "virtual_ab")
        self.assertEqual(profile.super_size, 9126805504)
        self.assertEqual(sorted(profile.dynamic_partitions), ["system", "vendor"])

    def test_save_and_reload_user_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            mgr = DeviceProfileManager(builtin_dir=Path(tmp) / "builtin", user_dir=Path(tmp) / "user")
            profile = DeviceProfile(codename="acme1", super_size=2048)
            mgr.save_profile(profile)
            loaded = mgr.get_profile("acme1")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.super_size, 2048)


class LocaleTests(unittest.TestCase):
    def test_new_keys_in_all_locales(self):
        for path in sorted(REPO.glob("locales/*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for key in ("binaries.title", "avb.title", "profiles.title", "common.close"):
                self.assertIn(key, data, f"{key} ausente em {path.name}")


if __name__ == "__main__":
    unittest.main()
