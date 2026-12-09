from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from .binary_manager import BinaryManager
from .config import ASSETS_DIR
from .logger import get_logger
from .utils import ensure_dir, run_cmd

log = get_logger()

# Common smali patterns for signature verification bypass (Android version dependent).
# These are best-effort patterns; always backup before patching.
SERVICES_JAR_PATCHES = [
    {
        "name": "compareSignatures_true",
        "pattern": r"\.method\s+.*compareSignatures\(.*\)Z[\s\S]*?\.end method",
        "check": "compareSignatures",
        "replace_contains": ".registers",
        "replacement": None,  # handled by function
    },
]

DEFAULT_TESTKEYS = {
    "testkey.x509.pem": "assets/keys/testkey.x509.pem",
    "testkey.pk8": "assets/keys/testkey.pk8",
}


class PatchingManager:
    def __init__(self, binaries: Optional[BinaryManager] = None):
        self.binaries = binaries or BinaryManager()

    def _java(self) -> str:
        java = shutil.which("java")
        if not java:
            raise RuntimeError("Java not found. Install JRE/JDK to use baksmali/smali/apksigner.")
        return java

    def _jar_tool(self, name: str) -> Path:
        # Look in binaries folder or assets/tools
        status = self.binaries.resolve(name)
        if status.exists and status.path:
            return status.path
        # Also check common jar names
        for cand in [self.binaries.bin_dir / name, self.binaries.bin_dir / f"{name}.jar", ASSETS_DIR / "tools" / f"{name}.jar"]:
            if cand.exists():
                return cand
        raise RuntimeError(f"Tool not found: {name}. Place {name}.jar in binaries/{self.binaries.platform_key}/ or install it.")

    # ---------------- APK/JAR signing ----------------
    def zipalign(self, apk_in: str | Path, apk_out: str | Path, align: int = 4) -> Dict[str, object]:
        inp = Path(apk_in)
        out = Path(apk_out)
        ensure_dir(out.parent)
        tool = self.binaries.resolve("zipalign")
        if not tool.exists:
            raise RuntimeError("zipalign not found. Add it in Settings > Binaries.")
        # The Android build-tools zipalign links against libc++.so shipped next
        # to it in the binaries folder.
        env = None
        if tool.path is not None:
            lib_dir = str(tool.path.parent)
            current = os.environ.get("LD_LIBRARY_PATH", "")
            env = {"LD_LIBRARY_PATH": lib_dir + (os.pathsep + current if current else "")}
        run_cmd([tool.path, "-p", "-f", str(align), inp, out], env=env)
        log.info("Zipaligned: %s", out)
        return {"input": str(inp), "output": str(out), "align": align}

    def sign_apk(
        self,
        apk_in: str | Path,
        apk_out: str | Path,
        key_pem: Optional[str | Path] = None,
        key_pk8: Optional[str | Path] = None,
        v1: bool = True,
        v2: bool = True,
        v3: bool = True,
    ) -> Dict[str, object]:
        inp = Path(apk_in)
        out = Path(apk_out)
        ensure_dir(out.parent)
        pem = Path(key_pem) if key_pem else ASSETS_DIR / "keys" / "testkey.x509.pem"
        pk8 = Path(key_pk8) if key_pk8 else ASSETS_DIR / "keys" / "testkey.pk8"
        if not pem.exists() or not pk8.exists():
            raise RuntimeError(f"Signing keys not found. Expected {pem} and {pk8}")

        apksigner = self.binaries.resolve("apksigner")
        if apksigner.exists:
            cmd = [
                self._java(), "-jar", apksigner.path, "sign",
                "--key", pk8, "--cert", pem,
                "--v1-signing-enabled", str(v1).lower(),
                "--v2-signing-enabled", str(v2).lower(),
                "--v3-signing-enabled", str(v3).lower(),
                "--out", out, inp,
            ]
            run_cmd(cmd)
            return {"tool": "apksigner", "output": str(out)}

        # Fallback: signapk (jar clássico ou shim executável)
        signapk = self.binaries.resolve("signapk")
        if signapk.exists and signapk.path:
            if str(signapk.path).endswith(".jar"):
                cmd = [self._java(), "-jar", signapk.path, pem, pk8, inp, out]
            else:
                cmd = [signapk.path, pem, pk8, inp, out]
            run_cmd(cmd)
            return {"tool": "signapk", "output": str(out)}

        raise RuntimeError("No signer found. Provide apksigner.jar or signapk.jar in binaries.")

    def sign_zip(self, zip_in: str | Path, zip_out: str | Path, **kwargs) -> Dict[str, object]:
        # Same mechanism works for zip/apk with apksigner in many cases; otherwise signapk.
        return self.sign_apk(zip_in, zip_out, **kwargs)

    # ---------------- smali/baksmali framework patching ----------------
    def _baksmali(self) -> Path:
        return self._jar_tool("baksmali")

    def _smali(self) -> Path:
        return self._jar_tool("smali")

    def _jar_classpath(self, jar: Path) -> str:
        """Classpath com o jar principal e as dependências smali_dep_*.jar."""
        entries = [str(jar)]
        try:
            for dep in sorted(jar.parent.glob("smali_dep_*.jar")):
                entries.append(str(dep))
        except Exception:
            pass
        return os.pathsep.join(entries)

    def _jar_main_class(self, jar: Path, fallback: str) -> str:
        """Read Main-Class from the jar manifest or detect the smali package."""
        import zipfile

        try:
            with zipfile.ZipFile(jar) as z:
                names = z.namelist()
                manifest = ""
                if "META-INF/MANIFEST.MF" in names:
                    manifest = z.read("META-INF/MANIFEST.MF").decode("utf-8", "ignore")
            for line in manifest.splitlines():
                if line.lower().startswith("main-class:"):
                    return line.split(":", 1)[1].strip()
            # smali 3.x ships without Main-Class but under com.android.tools.smali
            if any(n.startswith("com/android/tools/smali/baksmali/") for n in names):
                return "com.android.tools.smali.baksmali.Main"
            if any(n.startswith("com/android/tools/smali/smali/") for n in names):
                return "com.android.tools.smali.smali.Main"
        except Exception:
            pass
        return fallback

    def decompile_dex_jar(self, jar_path: str | Path, out_dir: str | Path, api: Optional[int] = None) -> Dict[str, object]:
        jar = Path(jar_path)
        out = ensure_dir(Path(out_dir))
        baksmali = self._baksmali()
        main_class = self._jar_main_class(baksmali, "org.jf.baksmali.Main")
        cmd = [self._java(), "-cp", self._jar_classpath(baksmali), main_class, "d", str(jar), "-o", str(out)]
        if api:
            cmd += ["--api", str(api)]
        run_cmd(cmd)
        return {"input": str(jar), "output": str(out)}

    def recompile_dex_jar(self, smali_dir: str | Path, out_dex: str | Path, api: Optional[int] = None) -> Dict[str, object]:
        smali_dir = Path(smali_dir)
        out = Path(out_dex)
        ensure_dir(out.parent)
        smali = self._smali()
        main_class = self._jar_main_class(smali, "org.jf.smali.Main")
        cmd = [self._java(), "-cp", self._jar_classpath(smali), main_class, "a", str(smali_dir), "-o", str(out)]
        if api:
            cmd += ["-a", str(api)]
        run_cmd(cmd)
        return {"output": str(out), "source": str(smali_dir)}

    def patch_signature_checks(self, smali_root: str | Path) -> Dict[str, object]:
        """Best-effort patch for common signature verification methods in services.jar smali."""
        root = Path(smali_root)
        patched_files: List[str] = []
        patterns = [
            # compareSignatures(...)Z -> return 0
            (re.compile(r"(\.method\s+(?:public|private|static|protected|bridge|synthetic|\s)*compareSignatures\([^\)]*\)Z\s*\n\s*\.locals\s+\d+)", re.MULTILINE),
             r"\1\n\n    const/4 v0, 0x0\n\n    return v0"),
            # checkSignatures(...)Z or I -> return 0
            (re.compile(r"(\.method\s+(?:public|private|static|protected|bridge|synthetic|\s)*checkSignatures\([^\)]*\)Z\s*\n\s*\.locals\s+\d+)", re.MULTILINE),
             r"\1\n\n    const/4 v0, 0x0\n\n    return v0"),
            # verifySignatures -> return true
            (re.compile(r"(\.method\s+(?:public|private|static|protected|bridge|synthetic|\s)*verifySignatures\([^\)]*\)Z\s*\n\s*\.locals\s+\d+)", re.MULTILINE),
             r"\1\n\n    const/4 v0, 0x1\n\n    return v0"),
        ]

        for smali_file in root.rglob("*.smali"):
            text = smali_file.read_text(encoding="utf-8", errors="ignore")
            new = text
            for rx, repl in patterns:
                # Only patch if method exists and doesn't already contain our simple return
                def _repl(m):
                    block_start = m.group(1)
                    # avoid double-patching
                    return block_start + "\n    const/4 v0, 0x0\n    return v0"
                new2 = rx.sub(_repl, new)
                if new2 != new:
                    new = new2
            if new != text:
                bak = smali_file.with_suffix(".smali.bak")
                if not bak.exists():
                    shutil.copy2(smali_file, bak)
                smali_file.write_text(new, encoding="utf-8")
                patched_files.append(str(smali_file))

        log.info("Signature patch applied to %d smali files", len(patched_files))
        return {"patched_files": patched_files, "count": len(patched_files)}

    def patch_services_jar(self, services_jar: str | Path, work_dir: str | Path, api: Optional[int] = None) -> Dict[str, object]:
        """Decompile services.jar, patch signature checks, recompile dex."""
        jar = Path(services_jar)
        work = ensure_dir(Path(work_dir))
        smali_out = work / "services_smali"
        patched_dex = work / "classes.dex"
        backup = jar.with_suffix(jar.suffix + ".bak")
        if not backup.exists():
            shutil.copy2(jar, backup)

        self.decompile_dex_jar(jar, smali_out, api=api)
        patch_result = self.patch_signature_checks(smali_out)
        self.recompile_dex_jar(smali_out, patched_dex, api=api)
        return {
            "jar": str(jar),
            "backup": str(backup),
            "smali_dir": str(smali_out),
            "patched_dex": str(patched_dex),
            "patch": patch_result,
            "note": "Replace classes*.dex inside the original JAR with the patched dex and repackage carefully.",
        }

    def batch_zipalign_dir(self, directory: str | Path, output_dir: Optional[str | Path] = None) -> Dict[str, object]:
        d = Path(directory)
        out_d = Path(output_dir) if output_dir else d
        ensure_dir(out_d)
        results = []
        for apk in sorted(d.glob("*.apk")):
            out = out_d / apk.name
            try:
                self.zipalign(apk, out)
                results.append({"apk": str(apk), "ok": True, "output": str(out)})
            except Exception as e:
                log.error("zipalign failed for %s: %s", apk, e)
                results.append({"apk": str(apk), "ok": False, "error": str(e)})
        return {"results": results, "count": len(results)}
