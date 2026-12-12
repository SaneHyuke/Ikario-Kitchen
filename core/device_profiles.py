"""Perfis de dispositivo: limites e flags por modelo para validação pré-build.

Perfis embutidos vivem em ``assets/profiles/*.json``; perfis do usuário
(importados de JSON, ``lpdump`` ou ``build.prop``) ficam em
``<dados>/profiles/*.json`` e têm prioridade sobre os embutidos com a
mesma codename.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .config import BUILTIN_PROFILES_DIR, USER_PROFILES_DIR, ensure_app_dirs
from .logger import get_logger

log = get_logger()

PARTITION_SCHEMES = ("a_only", "a_b", "virtual_ab")

DEFAULT_DYNAMIC_PARTITIONS = ["system", "vendor", "product", "system_ext", "odm"]

# Flags específicas por fabricante (documentadas nos perfis embutidos).
FLAG_DESCRIPTIONS = {
    "tar_md5": "Empacotar saída em .tar.md5 (Odin/Samsung)",
    "vbmeta_patch": "Gerar vbmeta com verificação desabilitada (flags=3)",
    "samsung_tar": "Partições em formato TAR (Samsung)",
    "force_erofs": "Preferir EROFS ao reconstruir partições",
}


@dataclass
class DeviceProfile:
    codename: str
    name: str = ""
    manufacturer: str = ""
    abi: str = "arm64-v8a"
    partition_scheme: str = "a_b"
    super_size: Optional[int] = None  # bytes; None = desconhecido (sem validação de limite)
    super_name: str = "super"
    metadata_size: int = 65536
    metadata_slots: int = 2
    group_name: str = "main"
    dynamic_partitions: List[str] = field(default_factory=lambda: list(DEFAULT_DYNAMIC_PARTITIONS))
    preferred_fs: Dict[str, str] = field(default_factory=dict)
    flags: Dict[str, bool] = field(default_factory=dict)
    notes: str = ""

    # ---------------- (de)serialização/validação ----------------
    def to_dict(self) -> Dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "DeviceProfile":
        if not isinstance(data, dict):
            raise ValueError("perfil inválido: esperado objeto JSON")
        codename = str(data.get("codename") or "").strip()
        if not codename:
            raise ValueError("perfil inválido: campo 'codename' é obrigatório")
        scheme = str(data.get("partition_scheme") or "a_b").strip()
        if scheme not in PARTITION_SCHEMES:
            raise ValueError(
                f"perfil inválido: partition_scheme '{scheme}' não é um de {PARTITION_SCHEMES}"
            )
        super_size = data.get("super_size")
        if super_size is not None:
            super_size = int(super_size)
            if super_size <= 0:
                raise ValueError("perfil inválido: super_size deve ser positivo")
        dyn = data.get("dynamic_partitions") or list(DEFAULT_DYNAMIC_PARTITIONS)
        return cls(
            codename=codename,
            name=str(data.get("name") or codename),
            manufacturer=str(data.get("manufacturer") or ""),
            abi=str(data.get("abi") or "arm64-v8a"),
            partition_scheme=scheme,
            super_size=super_size,
            super_name=str(data.get("super_name") or "super"),
            metadata_size=int(data.get("metadata_size") or 65536),
            metadata_slots=int(data.get("metadata_slots") or 2),
            group_name=str(data.get("group_name") or "main"),
            dynamic_partitions=[str(p).strip() for p in dyn if str(p).strip()],
            preferred_fs={str(k): str(v) for k, v in (data.get("preferred_fs") or {}).items()},
            flags={str(k): bool(v) for k, v in (data.get("flags") or {}).items()},
            notes=str(data.get("notes") or ""),
        )

    def display_name(self) -> str:
        label = self.name or self.codename
        parts = [p for p in (self.manufacturer, label, f"({self.codename})") if p]
        return " ".join(parts)


@dataclass
class ProfileValidation:
    profile: DeviceProfile
    fits: bool
    used_bytes: Optional[int] = None
    super_limit: Optional[int] = None
    excess_bytes: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        data = asdict(self)
        data["profile"] = self.profile.codename
        data["ok"] = not self.errors
        return data


class DeviceProfileManager:
    def __init__(
        self,
        builtin_dir: Path = BUILTIN_PROFILES_DIR,
        user_dir: Path = USER_PROFILES_DIR,
    ):
        self.builtin_dir = Path(builtin_dir)
        self.user_dir = Path(user_dir)

    # ---------------- descoberta ----------------
    def _load_dir(self, folder: Path) -> Dict[str, DeviceProfile]:
        out: Dict[str, DeviceProfile] = {}
        if not folder.is_dir():
            return out
        for path in sorted(folder.glob("*.json")):
            try:
                profile = DeviceProfile.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except Exception as exc:  # noqa: BLE001 - perfil quebrado não deve travar o app
                log.warning("Perfil ignorado (%s): %s", path, exc)
                continue
            out[profile.codename] = profile
        return out

    def list_profiles(self) -> List[DeviceProfile]:
        merged = self._load_dir(self.builtin_dir)
        merged.update(self._load_dir(self.user_dir))  # usuário sobrescreve embutido
        return sorted(merged.values(), key=lambda p: (p.manufacturer.lower(), p.display_name().lower()))

    def get_profile(self, codename: str) -> Optional[DeviceProfile]:
        for profile in self.list_profiles():
            if profile.codename == codename:
                return profile
        return None

    def save_profile(self, profile: DeviceProfile, overwrite: bool = True) -> Path:
        ensure_app_dirs()
        self.user_dir.mkdir(parents=True, exist_ok=True)
        dest = self.user_dir / f"{profile.codename}.json"
        if dest.exists() and not overwrite:
            raise FileExistsError(f"perfil já existe: {dest}")
        dest.write_text(json.dumps(profile.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        log.info("Perfil de dispositivo salvo: %s", dest)
        return dest

    def import_json_file(self, path: str | Path) -> DeviceProfile:
        """Importa um ``*.json`` de perfil para a pasta do usuário."""
        src = Path(path)
        profile = DeviceProfile.from_dict(json.loads(src.read_text(encoding="utf-8")))
        self.save_profile(profile)
        return profile

    # ---------------- validação pré-build ----------------
    def validate_sizes(
        self,
        profile: DeviceProfile,
        partition_sizes: Dict[str, int],
    ) -> ProfileValidation:
        """Valida tamanhos de partição contra o limite de ``super`` do perfil."""
        result = ProfileValidation(profile=profile, fits=True, super_limit=profile.super_size)
        if partition_sizes:
            result.used_bytes = sum(int(v) for v in partition_sizes.values())
        if result.used_bytes is not None and profile.super_size is not None:
            result.excess_bytes = max(result.used_bytes - profile.super_size, 0)
            result.fits = result.used_bytes <= profile.super_size
            if not result.fits:
                result.errors.append(
                    f"Soma das partições ({result.used_bytes} bytes) excede o super "
                    f"do perfil {profile.codename} ({profile.super_size} bytes) "
                    f"em {result.excess_bytes} bytes."
                )
        elif profile.super_size is None and result.used_bytes is not None:
            result.warnings.append(
                "Perfil sem super_size definido: validação de limite indisponível. "
                "Importe um perfil a partir de um lpdump para preencher."
            )
        return result

    def validate_partitions(
        self,
        profile: DeviceProfile,
        partition_names: List[str],
    ) -> ProfileValidation:
        """Confere se as partições presentes batem com as dinâmicas esperadas."""
        result = ProfileValidation(profile=profile, fits=True, super_limit=profile.super_size)
        present = {re.sub(r"_[ab]$", "", str(n)) for n in partition_names}
        expected = set(profile.dynamic_partitions)
        missing = sorted(expected - present)
        extra = sorted(present - expected)
        if missing:
            result.warnings.append(
                "Partições dinâmicas esperadas ausentes no build: " + ", ".join(missing)
            )
        if extra:
            result.warnings.append(
                "Partições fora da lista dinâmica do perfil (verifique se pertencem ao super): "
                + ", ".join(extra)
            )
        return result

    def validate(
        self,
        profile: DeviceProfile,
        partition_sizes: Optional[Dict[str, int]] = None,
    ) -> ProfileValidation:
        """Validação completa (tamanhos + conjunto de partições)."""
        merged = self.validate_sizes(profile, partition_sizes or {})
        if partition_sizes:
            parts = self.validate_partitions(profile, list(partition_sizes.keys()))
            merged.warnings.extend(parts.warnings)
            merged.errors.extend(parts.errors)
        return merged

    @staticmethod
    def total_size(partition_sizes: Dict[str, int]) -> int:
        return sum(int(v) for v in partition_sizes.values())

    @staticmethod
    def sizes_of_paths(partition_images: Dict[str, str | Path]) -> Dict[str, int]:
        sizes: Dict[str, int] = {}
        for name, path in partition_images.items():
            p = Path(path)
            if p.is_file():
                sizes[str(name)] = p.stat().st_size
        return sizes

    # ---------------- importação a partir de dumps ----------------
    def profile_from_inspect(
        self,
        info: Dict,
        codename: str = "custom",
        name: str = "Dispositivo personalizado",
        manufacturer: str = "",
    ) -> DeviceProfile:
        """Cria perfil a partir do retorno de ``SuperManager.inspect()`` (lpdump)."""
        partitions = info.get("partitions") or []
        raw_names = [str(p.get("name")) for p in partitions if p.get("name")]
        dynamic = sorted({re.sub(r"_[ab]$", "", n) for n in raw_names})
        has_ab = any(n.endswith(("_a", "_b")) for n in raw_names)
        slots = None
        try:
            slots = int((info.get("metadata") or {}).get("slot_count"))
        except (TypeError, ValueError):
            slots = None
        if slots == 3:
            scheme = "virtual_ab"
        elif has_ab:
            scheme = "a_b"
        else:
            scheme = "a_only"
        groups = info.get("groups") or []
        group_name = str(groups[0].get("name")) if groups and groups[0].get("name") else "main"
        return DeviceProfile(
            codename=codename,
            name=name,
            manufacturer=manufacturer,
            partition_scheme=scheme,
            super_size=int(info["size"]) if info.get("size") else None,
            metadata_slots=slots or (3 if scheme == "virtual_ab" else 2),
            group_name=group_name,
            dynamic_partitions=dynamic or list(DEFAULT_DYNAMIC_PARTITIONS),
            notes="Gerado a partir de lpdump. Revise fabricante/flags antes de usar como referência.",
        )

    def profile_from_lpdump_text(self, text: str, codename: str = "custom") -> DeviceProfile:
        """Cria perfil a partir da saída textual de ``lpdump super.img``."""
        names: List[str] = []
        section = None
        super_size: Optional[int] = None
        slots: Optional[int] = None
        group_name = "main"
        for line in text.splitlines():
            if line.startswith("Partition table:"):
                section = "part"
                continue
            if line.startswith("Group table:"):
                section = "group"
                continue
            if line.startswith("Block device table:"):
                section = "block"
                continue
            m = re.match(r"\s*Metadata slot count:\s*(\d+)", line)
            if m:
                slots = int(m.group(1))
                continue
            m = re.match(r"\s*Name:\s*(.+)", line)
            if m:
                val = m.group(1).strip()
                if section == "part":
                    names.append(val)
                elif section == "group" and group_name == "main":
                    group_name = val
                continue
            m = re.match(r"\s*Size:\s*(\d+)", line)
            if m and section == "block":
                super_size = int(m.group(1))
        info = {
            "size": super_size,
            "partitions": [{"name": n} for n in names],
            "groups": [{"name": group_name}] if names else [],
            "metadata": {"slot_count": slots},
        }
        return self.profile_from_inspect(info, codename=codename)

    def profile_from_build_prop(
        self,
        source: str | Path,
        codename: str = "",
    ) -> DeviceProfile:
        """Cria perfil a partir de um ``build.prop`` (arquivo ou texto).

        ``super_size`` fica desconhecido (build.prop não carrega esse dado);
        importe também um ``lpdump`` para preencher o limite.
        """
        path = Path(source)
        text = path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else str(source)
        props: Dict[str, str] = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            props[key.strip()] = value.strip()
        device = codename or props.get("ro.product.device") or props.get("ro.build.product") or "custom"
        manufacturer = (
            props.get("ro.product.manufacturer")
            or props.get("ro.product.brand")
            or ""
        ).capitalize() if (props.get("ro.product.manufacturer") or props.get("ro.product.brand")) else ""
        return DeviceProfile(
            codename=device,
            name=props.get("ro.product.model") or device,
            manufacturer=manufacturer,
            abi=props.get("ro.product.cpu.abi") or "arm64-v8a",
            partition_scheme="virtual_ab" if props.get("ro.build.ab_update") == "true" else "a_b",
            super_size=None,
            notes="Gerado a partir de build.prop; super_size desconhecido — importe um lpdump para preencher.",
        )

    def import_dump_file(self, path: str | Path, codename: str = "") -> DeviceProfile:
        """Importa perfil de um arquivo ``.json``, ``build.prop`` ou dump do lpdump.

        Salva na pasta do usuário e retorna o perfil criado.
        """
        src = Path(path)
        if not src.is_file():
            raise FileNotFoundError(f"arquivo não encontrado: {src}")
        if src.suffix.lower() == ".json":
            return self.import_json_file(src)
        text = src.read_text(encoding="utf-8", errors="ignore")
        if "ro.product." in text or "ro.build." in text:
            profile = self.profile_from_build_prop(text, codename=codename)
        elif "Partition table" in text or "Metadata slot count" in text:
            profile = self.profile_from_lpdump_text(text, codename=codename or "custom")
        else:
            raise ValueError(
                "Não foi possível identificar o arquivo como perfil JSON, build.prop ou dump do lpdump."
            )
        self.save_profile(profile)
        return profile
