from __future__ import annotations

import base64
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

# requests is imported lazily inside download_tool(): importing it at startup
# costs ~0.6-0.7s and most app launches never download anything.
from .config import BINARIES_DIR, ROOT_DIR, ensure_app_dirs, get_platform_key
from .logger import get_logger

log = get_logger()

ProgressFn = Callable[[int, Optional[int]], None]
NamedProgressFn = Callable[[str, int, Optional[int]], None]

# Logical tool names used by the core, grouped by category (see TOOL_CATEGORIES).
TOOLS = [
    # Extração
    "7z",
    "payload-dumper-go",
    # Sparse / Dynamic partitions (super.img)
    "simg2img",
    "img2simg",
    "lpunpack",
    "lpmake",
    "lpdump",
    "lpadd",
    "lpflash",
    # Sistemas de arquivos
    "mkfs.erofs",
    "extract.erofs",
    "fsck.erofs",
    "make_ext4fs",
    "mke2fs",
    "e2fsdroid",
    "mkfs.f2fs",
    "sload.f2fs",
    # Boot / AVB
    "magiskboot",
    "avbtool",
    # Assinatura (Java/Android)
    "zipalign",
    "apksigner",
    "signapk",
    "baksmali",
    "smali",
]

TOOL_CATEGORIES: Dict[str, str] = {
    "7z": "extraction",
    "payload-dumper-go": "extraction",
    "simg2img": "dynamic",
    "img2simg": "dynamic",
    "lpunpack": "dynamic",
    "lpmake": "dynamic",
    "lpdump": "dynamic",
    "lpadd": "dynamic",
    "lpflash": "dynamic",
    "mkfs.erofs": "filesystem",
    "extract.erofs": "filesystem",
    "fsck.erofs": "filesystem",
    "make_ext4fs": "filesystem",
    "mke2fs": "filesystem",
    "e2fsdroid": "filesystem",
    "mkfs.f2fs": "filesystem",
    "sload.f2fs": "filesystem",
    "magiskboot": "boot",
    "avbtool": "avb",
    "zipalign": "signing",
    "apksigner": "signing",
    "signapk": "signing",
    "baksmali": "signing",
    "smali": "signing",
}

# Optional per-platform filename overrides.
NAME_OVERRIDES: Dict[str, Dict[str, str]] = {
    "windows": {
        "7z": "7z.exe",
        "simg2img": "simg2img.exe",
        "img2simg": "img2simg.exe",
        "lpunpack": "lpunpack.exe",
        "lpmake": "lpmake.exe",
        "lpdump": "lpdump.exe",
        "lpadd": "lpadd.exe",
        "lpflash": "lpflash.exe",
        "mkfs.erofs": "mkfs.erofs.exe",
        "extract.erofs": "extract.erofs.exe",
        "fsck.erofs": "fsck.erofs.exe",
        "make_ext4fs": "make_ext4fs.exe",
        "mke2fs": "mke2fs.exe",
        "e2fsdroid": "e2fsdroid.exe",
        "mkfs.f2fs": "mkfs.f2fs.exe",
        "sload.f2fs": "sload.f2fs.exe",
        "magiskboot": "magiskboot.exe",
        "payload-dumper-go": "payload-dumper-go.exe",
        "zipalign": "zipalign.exe",
        "apksigner": "apksigner.jar",
        "signapk": "signapk.jar",
        "baksmali": "baksmali.jar",
        "smali": "smali.jar",
    },
    "linux_x64": {
        "avbtool": "avbtool.py",
        "apksigner": "apksigner.jar",
        "signapk": "signapk",
        "baksmali": "baksmali.jar",
        "smali": "smali.jar",
    },
    "android_arm64": {
        "avbtool": "avbtool.py",
        "apksigner": "apksigner.jar",
        "signapk": "signapk",
        "baksmali": "baksmali.jar",
        "smali": "smali.jar",
    },
}

# avbtool is a Python script on every platform.
for _plat in NAME_OVERRIDES:
    NAME_OVERRIDES[_plat].setdefault("avbtool", "avbtool.py")

# Extra filenames accepted for a logical tool (e.g. upstream 7zz vs 7z).
TOOL_ALIASES: Dict[str, List[str]] = {
    "7z": ["7zz", "7zz.exe", "7zr.exe"],
    "avbtool": ["avbtool"],
}

PLATFORMS = ("windows", "linux_x64", "android_arm64")


def _logical_name(name: str) -> str:
    """Map a manifest filename (``payload-dumper-go.exe``) to the logical tool name."""
    base = name
    for suffix in (".exe", ".py"):
        if base.lower().endswith(suffix):
            base = base[: -len(suffix)]
            break
    return base


def _normalize_spec(spec) -> Optional[Dict]:
    """Normalize a manifest spec (string URL or dict) to a dict with at least ``url``."""
    if not spec:
        return None
    if isinstance(spec, str):
        return {"url": spec}
    if isinstance(spec, dict):
        out = dict(spec)
        # schema_version 1 (platforms/tools list) field aliases.
        if not out.get("archive") and out.get("archive_type"):
            out["archive"] = out["archive_type"]
        if not out.get("member"):
            files = out.get("extract_files") or []
            if out.get("apk_entry"):
                out["member"] = out["apk_entry"]
                out.setdefault("archive", "zip")
            elif len(files) == 1:
                out["member"] = files[0]
        if out.get("archive") == "apk_lib":
            out["archive"] = "zip"
            out.setdefault("member", out.get("apk_entry"))
        if out.get("url"):
            return out
    return None


def normalize_manifest(data: Dict) -> Dict[str, Dict[str, Dict]]:
    """Return ``{platform: {logical_name: spec}}`` for every supported manifest shape.

    Supported shapes:
      * v2 (current): ``{"tools": {name: {"platforms": {platform: spec}}}}``
      * v1: ``{"schema_version": 1, "platforms": {platform: {"tools": [...]}},
        "cross_platform_jars": [...]}``
      * legacy: ``{platform: {name: spec}}``
    """
    result: Dict[str, Dict[str, Dict]] = {p: {} for p in PLATFORMS}

    tools = data.get("tools")
    if isinstance(tools, dict):
        for name, entry in tools.items():
            if not isinstance(entry, dict):
                continue
            for plat, spec in (entry.get("platforms") or {}).items():
                norm = _normalize_spec(spec)
                if norm:
                    result.setdefault(plat, {})[_logical_name(str(name))] = norm
        return {p: m for p, m in result.items() if m}

    platforms = data.get("platforms")
    if isinstance(platforms, dict) and any(isinstance(v, dict) and "tools" in v for v in platforms.values()):
        for plat, pdata in platforms.items():
            if not isinstance(pdata, dict):
                continue
            for entry in pdata.get("tools") or []:
                if not isinstance(entry, dict):
                    continue
                norm = _normalize_spec(entry)
                if norm:
                    result.setdefault(plat, {})[_logical_name(str(entry.get("name") or ""))] = norm
        for entry in data.get("cross_platform_jars") or []:
            if not isinstance(entry, dict):
                continue
            norm = _normalize_spec(entry)
            if norm:
                lname = _logical_name(str(entry.get("name") or "avbtool"))
                for plat in PLATFORMS:
                    result[plat].setdefault(lname, norm)
        return {p: m for p, m in result.items() if m}

    # Legacy shape: {platform: {name: spec}}
    for plat, mapping in data.items():
        if plat.startswith("_") or not isinstance(mapping, dict):
            continue
        for name, spec in mapping.items():
            norm = _normalize_spec(spec)
            if norm:
                result.setdefault(plat, {})[_logical_name(str(name))] = norm
    return {p: m for p, m in result.items() if m}


@dataclass
class ToolStatus:
    name: str
    path: Optional[Path]
    exists: bool
    executable: bool
    source: str  # "bundled" | "system" | "missing"


class BinaryManager:
    def __init__(self, base_dir: Path = BINARIES_DIR, platform_key: Optional[str] = None):
        ensure_app_dirs()
        self.base_dir = Path(base_dir)
        self.platform_key = platform_key or get_platform_key()
        self.bin_dir = self.base_dir / self.platform_key

    def tool_filename(self, name: str) -> str:
        return NAME_OVERRIDES.get(self.platform_key, {}).get(name, name)

    def _system_dirs(self) -> List[Path]:
        """Diretórios padrão de ferramentas do sistema fora do PATH típico.

        Sessões gráficas (ex.: Linux Mint aberto pelo menu) podem ter um PATH
        sem ``/usr/sbin``/``/sbin``, onde vivem ``mke2fs``/``mkfs.f2fs`` etc.;
        no Windows o 7-Zip instalado não entra no PATH por padrão.
        """
        if self.platform_key == "windows":
            dirs = []
            for env_key, fallback in (
                ("ProgramFiles", r"C:\Program Files"),
                ("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            ):
                dirs.append(Path(os.environ.get(env_key, fallback)) / "7-Zip")
            return dirs
        return [
            Path("/usr/local/sbin"),
            Path("/usr/sbin"),
            Path("/sbin"),
            Path("/usr/local/bin"),
        ]

    def resolve(self, name: str) -> ToolStatus:
        filename = self.tool_filename(name)
        names = [filename]
        for alias in TOOL_ALIASES.get(name, []):
            if alias not in names:
                names.append(alias)
        if self.platform_key == "windows" and name not in names:
            names.append(name)
        candidates: List[Path] = []
        for cand_name in names:
            candidates += [
                self.bin_dir / cand_name,
                ROOT_DIR / "binaries" / self.platform_key / cand_name,
            ]
        for bundled in candidates:
            if bundled.exists():
                return ToolStatus(name, bundled, True, os.access(bundled, os.X_OK), "bundled")
        for cand_name in names:
            system = shutil.which(cand_name)
            if system:
                p = Path(system)
                return ToolStatus(name, p, True, os.access(p, os.X_OK), "system")
            for folder in self._system_dirs():
                p = folder / cand_name
                if p.is_file():
                    return ToolStatus(name, p, True, os.access(p, os.X_OK), "system")
        return ToolStatus(name, self.bin_dir / filename, False, False, "missing")

    def link_system_tools(self) -> List[Path]:
        """Cria symlinks em ``binaries/<plataforma>/`` para ferramentas do sistema.

        Linux/Android (POSIX): ferramentas já instaladas via pacotes
        (``simg2img``, ``mke2fs``, ...) passam a ser encontradas como
        empacotadas, mesmo com um PATH de sessão gráfica enxuto.
        Só age quando a plataforma alvo é a do host (nunca para cross-fetch).
        """
        created: List[Path] = []
        if platform.system().lower() == "windows" or os.name != "posix":
            return created
        if self.platform_key != get_platform_key():
            return created
        self.bin_dir.mkdir(parents=True, exist_ok=True)
        for name in TOOLS:
            status = self.resolve(name)
            if status.source != "system" or not status.path:
                continue
            link = self.bin_dir / self.tool_filename(name)
            if link.exists() or link.is_symlink():
                continue
            try:
                link.symlink_to(status.path)
                created.append(link)
                log.info("Symlink do sistema: %s -> %s", link, status.path)
            except OSError as exc:
                log.warning("Não foi possível criar symlink para %s: %s", name, exc)
        return created

    def install_signapk_shim(self) -> Optional[Path]:
        """Instala o shim ``signapk`` (script sobre o apksigner) em Linux/Android."""
        if self.platform_key == "windows":
            return None
        shim = ROOT_DIR / "scripts" / "shims" / "signapk"
        dest = self.bin_dir / "signapk"
        if not shim.exists() or dest.exists():
            return None
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(shim, dest)
        self.ensure_executable(dest)
        log.info("Shim signapk instalado: %s", dest)
        return dest

    def status_all(self) -> List[ToolStatus]:
        return [self.resolve(t) for t in TOOLS]

    def ensure_executable(self, path: Path) -> None:
        if platform.system().lower() == "windows":
            return
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # ---------------- manifest ----------------
    def load_manifest(self, manifest_path: Path) -> Dict:
        return json.loads(Path(manifest_path).read_text(encoding="utf-8"))

    def manifest_path(self) -> Path:
        """Manifest preferencial: o da pasta de dados ou o empacotado no app."""
        for cand in (self.base_dir / "manifest.json", ROOT_DIR / "binaries" / "manifest.json"):
            if cand.exists():
                return cand
        return self.base_dir / "manifest.json"

    def manifest_specs(
        self,
        manifest_path: Optional[Path] = None,
        platform_key: Optional[str] = None,
    ) -> Dict[str, Dict]:
        """Specs (com URL) disponíveis para a plataforma alvo."""
        path = Path(manifest_path) if manifest_path else self.manifest_path()
        if not path.exists():
            return {}
        data = self.load_manifest(path)
        normalized = normalize_manifest(data)
        return dict(normalized.get(platform_key or self.platform_key, {}))

    def download_available(self, name: str, manifest_path: Optional[Path] = None) -> bool:
        return name in self.manifest_specs(manifest_path)

    # ---------------- download ----------------
    @staticmethod
    def _sha256_file(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def _extract_member(raw: Path, archive: str, member: str, dest: Path) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if archive == "zip":
            import zipfile

            with zipfile.ZipFile(raw) as z:
                with z.open(str(member)) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
        elif archive in ("tar.gz", "tgz", "tar.xz", "tar.bz2", "tar"):
            import tarfile

            with tarfile.open(raw, "r:*") as t:
                src = t.extractfile(str(member))
                if src is None:
                    raise FileNotFoundError(f"{member} not found in archive {raw.name}")
                with src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
        else:
            raise ValueError(f"Unsupported archive type: {archive}")

    def download_tool(
        self,
        name: str,
        spec,
        timeout: int = 300,
        on_progress: Optional[ProgressFn] = None,
    ) -> Path:
        """Download/install a tool.

        ``spec`` is either a URL string or a dict:
            {"url": "...", "archive": "zip"|"tar.gz"|"tar.xz", "member": "path/inside",
             "sha256": "<hex esperado do arquivo instalado>" (opcional),
             "also": ["membro/extra", ...] (opcional, extraídos ao lado do destino),
             "encoding": "base64" (opcional)}
        ``on_progress(done_bytes, total_bytes|None)`` is called while downloading.
        """
        import requests  # lazy: avoid ~0.7s startup cost when no download is needed

        if isinstance(spec, dict):
            spec = _normalize_spec(spec) or {}
            url = str(spec.get("url") or "")
            archive = spec.get("archive")
            member = spec.get("member")
            also = list(spec.get("also") or [])
            expected_sha = (spec.get("sha256") or "").lower() or None
            encoding = spec.get("encoding")
        else:
            url, archive, member, also, expected_sha, encoding = str(spec), None, None, [], None, None
        if not url:
            raise ValueError(f"No download URL configured for {name}")

        dest = self.bin_dir / self.tool_filename(name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        log.info("Downloading %s -> %s", url, dest)

        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "download"
            # Alguns CDNs (ex.: dl.google.com) respondem 404 intermitente por
            # borda de rede mesmo para objetos existentes — tenta de novo.
            attempt = 0
            while True:
                attempt += 1
                try:
                    with requests.get(url, stream=True, timeout=timeout) as r:
                        r.raise_for_status()
                        total_header = r.headers.get("Content-Length")
                        total = int(total_header) if total_header and total_header.isdigit() else None
                        done = 0
                        with open(raw, "wb") as f:
                            for chunk in r.iter_content(chunk_size=1024 * 256):
                                if chunk:
                                    f.write(chunk)
                                    done += len(chunk)
                                    if on_progress:
                                        on_progress(done, total)
                        if on_progress:
                            on_progress(done, total)
                    break
                except requests.RequestException as e:
                    status = getattr(getattr(e, "response", None), "status_code", None)
                    retryable = status is None or status in (404, 408, 425, 429) or status >= 500
                    if not retryable or attempt >= 3:
                        raise
                    log.warning(
                        "Download falhou (%s) para %s; tentando de novo (%d/3)…",
                        e, url, attempt,
                    )
                    time.sleep(2 * attempt)

            if encoding == "base64":
                # googlesource ?format=TEXT payloads: decode the whole body.
                payload = base64.b64decode(raw.read_bytes())
                dest.write_bytes(payload)
            elif archive:
                if not member:
                    raise ValueError(f"Archive for {name} needs a 'member' entry")
                self._extract_member(raw, str(archive), str(member), dest)
                for extra in also:
                    extra_dest = self.bin_dir / Path(str(extra)).name
                    self._extract_member(raw, str(archive), str(extra), extra_dest)
                    if platform.system().lower() != "windows":
                        self.ensure_executable(extra_dest)
            else:
                # shutil.move handles cross-device moves (e.g. Windows temp on
                # C: while the workspace and binaries live on D:).
                shutil.move(str(raw), str(dest))

        if expected_sha:
            actual = self._sha256_file(dest)
            if actual.lower() != expected_sha:
                dest.unlink(missing_ok=True)
                raise ValueError(
                    f"SHA-256 mismatch for {name}: esperado {expected_sha}, obtido {actual}; arquivo removido."
                )
            log.info("Checksum OK: %s", name)

        self.ensure_executable(dest)
        log.info("Tool ready: %s", dest)
        return dest

    def install_from_manifest(
        self,
        manifest_path: Path,
        platform_key: Optional[str] = None,
        only: Optional[List[str]] = None,
        force: bool = False,
        on_progress: Optional[NamedProgressFn] = None,
    ) -> List[Path]:
        """Install missing tools for the target platform from a manifest."""
        manifest_path = Path(manifest_path)
        specs = self.manifest_specs(manifest_path, platform_key=platform_key)
        installed: List[Path] = []
        for name, spec in specs.items():
            if only is not None and name not in only:
                continue
            if not spec.get("url"):
                continue
            if not force and self.resolve(name).exists:
                log.info("Tool already available: %s", name)
                continue

            def _progress(done: int, total: Optional[int], _name: str = name) -> None:
                if on_progress:
                    on_progress(_name, done, total)

            try:
                installed.append(self.download_tool(name, spec, on_progress=_progress))
            except Exception as e:
                log.error("Failed to download %s: %s", name, e)
        return installed

    def ensure_tool(self, name: str, auto_download: bool = True) -> Optional[Path]:
        """Return the tool path, downloading it from the manifest when missing.

        Downloads only happen when the tool is actually needed.
        """
        status = self.resolve(name)
        if status.exists and status.path:
            return status.path
        if not auto_download:
            return None
        try:
            spec = self.manifest_specs().get(_logical_name(name))
            if not spec:
                return None
            return self.download_tool(name, spec)
        except Exception as e:
            log.error("Could not auto-install %s: %s", name, e)
            return None

    def summary(self) -> Dict[str, Dict[str, object]]:
        out: Dict[str, Dict[str, object]] = {}
        for s in self.status_all():
            out[s.name] = {
                "exists": s.exists,
                "path": str(s.path) if s.path else None,
                "source": s.source,
                "executable": s.executable,
            }
        return out
