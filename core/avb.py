"""Assinatura AVB 2.0 / vbmeta via ``avbtool`` (script Python oficial do AOSP).

O ``avbtool`` é resolvido pelo :class:`~core.binary_manager.BinaryManager`
(``binaries/<plataforma>/avbtool.py`` ou PATH) e executado com o próprio
interpretador Python do UKA-Kitchen — nenhum binário nativo extra é
necessário, apenas ``openssl`` no PATH para assinar/verificar RSA.

Flags do vbmeta (``--flags``): bit 0 (1) = verification disabled,
bit 1 (2) = hashtree (dm-verity) disabled. Logo ``flags=3`` desabilita os dois;
``flags=2`` sozinho NÃO desabilita a verificação.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Union

from .binary_manager import BinaryManager
from .config import ASSETS_DIR
from .logger import get_logger
from .utils import ensure_dir, run_cmd

log = get_logger()

AVB_ALGORITHMS = (
    "SHA256_RSA2048",
    "SHA256_RSA4096",
    "SHA512_RSA2048",
    "SHA512_RSA4096",
    "NONE",
)

FLAG_VERIFICATION_DISABLED = 1
FLAG_HASHTREE_DISABLED = 2


def avb_flags(disable_verification: bool = True, disable_hashtree: bool = False) -> int:
    """Monta o inteiro de ``--flags`` do vbmeta a partir dos dois toggles."""
    flags = 0
    if disable_verification:
        flags |= FLAG_VERIFICATION_DISABLED
    if disable_hashtree:
        flags |= FLAG_HASHTREE_DISABLED
    return flags


def _align_up(size: int, alignment: int = 4096) -> int:
    return ((size + alignment - 1) // alignment) * alignment


class AvbManager:
    """Wrapper do avbtool para inspecionar imagens, gerar vbmeta e assinar partições."""

    def __init__(
        self,
        binaries: Optional[BinaryManager] = None,
        tool_path: Optional[str | Path] = None,
        keys_dir: Optional[str | Path] = None,
    ):
        self.binaries = binaries or BinaryManager()
        self._tool_path: Optional[Path] = Path(tool_path) if tool_path else None
        self.keys_dir = Path(keys_dir) if keys_dir else (ASSETS_DIR / "keys")

    # ---------------- resolução/execução ----------------
    def _resolve_tool(self) -> Path:
        if self._tool_path is not None:
            if not self._tool_path.exists():
                raise FileNotFoundError(f"avbtool não encontrado: {self._tool_path}")
            return self._tool_path
        tool = self.binaries.resolve("avbtool")
        if not tool.exists or not tool.path:
            downloaded = self.binaries.ensure_tool("avbtool")
            if downloaded:
                return downloaded
            raise RuntimeError(
                "avbtool não encontrado. Baixe-o em Configurações > Gerenciar Binários."
            )
        return tool.path

    def _tool_prefix(self) -> List[str]:
        tool = self._resolve_tool()
        if tool.suffix == ".py":
            return [sys.executable, str(tool)]
        return [str(tool)]

    def _run(self, args: Sequence[Union[str, int, Path]], check: bool = True):
        cmd = self._tool_prefix() + [str(a) for a in args]
        return run_cmd(cmd, check=check)

    # ---------------- chaves ----------------
    def available_keys(self) -> List[Path]:
        """Chaves PEM privadas utilizáveis como ``--key`` do avbtool."""
        if not self.keys_dir.is_dir():
            return []
        keys = [
            p for p in sorted(self.keys_dir.glob("*.pem"))
            if not p.name.endswith(".x509.pem")
        ]
        return keys

    def default_key(self, algorithm: str = "SHA256_RSA2048") -> Optional[Path]:
        """Chave de teste padrão (AOSP) para o algoritmo informado."""
        preferred = (
            self.keys_dir / "testkey_rsa4096.pem"
            if "4096" in algorithm
            else self.keys_dir / "testkey_rsa2048.pem"
        )
        if preferred.is_file():
            return preferred
        keys = self.available_keys()
        return keys[0] if keys else None

    @staticmethod
    def algorithm_for_key(key: Optional[str | Path]) -> str:
        if key and "4096" in Path(str(key)).name:
            return "SHA256_RSA4096"
        return "SHA256_RSA2048"

    # ---------------- inspeção ----------------
    def info_image(self, image: str | Path) -> Dict[str, object]:
        """Inspeciona uma imagem AVB/vbmeta (``avbtool info_image``)."""
        img = Path(image)
        if not img.exists():
            raise FileNotFoundError(f"imagem não encontrada: {img}")
        proc = self._run(["info_image", "--image", img], check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"avbtool info_image falhou para {img.name}:\n{proc.stdout}")
        return self._parse_info(proc.stdout, img)

    @staticmethod
    def _parse_info(text: str, img: Path) -> Dict[str, object]:
        fields: Dict[str, str] = {}
        descriptors: List[str] = []
        in_descriptors = False
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.lower().startswith("descriptors"):
                in_descriptors = True
                continue
            if in_descriptors:
                if stripped:
                    descriptors.append(stripped)
                continue
            m = re.match(r"^([^:]+):\s*(.*)$", line)
            if m:
                fields[m.group(1).strip()] = m.group(2).strip()
        return {
            "image": str(img),
            "fields": fields,
            "algorithm": fields.get("Algorithm", ""),
            "flags": int(fields["Flags"]) if fields.get("Flags", "").isdigit() else None,
            "rollback_index": (
                int(fields["Rollback Index"]) if fields.get("Rollback Index", "").isdigit() else None
            ),
            "partition_name": fields.get("Partition Name", ""),
            "descriptors": descriptors,
            "raw": text,
        }

    def verify_image(self, image: str | Path) -> Dict[str, object]:
        """``avbtool verify_image`` — retorna ok/output em vez de levantar exceção."""
        img = Path(image)
        if not img.exists():
            raise FileNotFoundError(f"imagem não encontrada: {img}")
        proc = self._run(["verify_image", "--image", img], check=False)
        return {"image": str(img), "ok": proc.returncode == 0, "output": proc.stdout}

    # ---------------- vbmeta ----------------
    def build_make_vbmeta_command(
        self,
        output: str | Path,
        descriptor_images: Optional[Sequence[str | Path]] = None,
        key: Optional[str | Path] = None,
        algorithm: Optional[str] = None,
        rollback_index: int = 0,
        disable_verification: bool = True,
        disable_hashtree: bool = False,
        padding_size: int = 4096,
    ) -> List[str]:
        """Monta (sem executar) o comando ``make_vbmeta_image``."""
        algo = algorithm or self.algorithm_for_key(key)
        key_path = Path(key) if key else (self.default_key(algo) if algo != "NONE" else None)
        cmd: List[str] = [
            "make_vbmeta_image",
            "--output", str(output),
            "--rollback_index", str(int(rollback_index)),
        ]
        if padding_size:
            cmd += ["--padding_size", str(int(padding_size))]
        flags = avb_flags(disable_verification, disable_hashtree)
        if flags:
            cmd += ["--flags", str(flags)]
        for img in descriptor_images or []:
            cmd += ["--include_descriptors_from_image", str(img)]
        if algo != "NONE":
            cmd += ["--algorithm", algo]
            if key_path is not None:
                cmd += ["--key", str(key_path)]
        return cmd

    def make_vbmeta(self, output: str | Path, **kwargs) -> Dict[str, object]:
        """Gera um ``vbmeta.img`` (com ou sem descritores das imagens informadas)."""
        out = Path(output)
        ensure_dir(out.parent)
        cmd = self.build_make_vbmeta_command(out, **kwargs)
        self._run(cmd)
        flags = avb_flags(kwargs.get("disable_verification", True), kwargs.get("disable_hashtree", False))
        log.info("vbmeta gerado: %s (flags=%d)", out, flags)
        return {"output": str(out), "command": cmd, "flags": flags}

    def make_disabled_vbmeta(
        self,
        output: str | Path,
        algorithm: str = "SHA256_RSA4096",
        key: Optional[str | Path] = None,
        descriptor_images: Optional[Sequence[str | Path]] = None,
        rollback_index: int = 0,
        padding_size: int = 4096,
    ) -> Dict[str, object]:
        """Atalho: vbmeta com verificação E hashtree desabilitados (flags=3)."""
        return self.make_vbmeta(
            output,
            descriptor_images=descriptor_images,
            key=key,
            algorithm=algorithm,
            rollback_index=rollback_index,
            disable_verification=True,
            disable_hashtree=True,
            padding_size=padding_size,
        )

    # ---------------- footers ----------------
    def build_add_hash_footer_command(
        self,
        image: str | Path,
        partition_name: str,
        partition_size: Optional[int] = None,
        key: Optional[str | Path] = None,
        algorithm: Optional[str] = None,
        rollback_index: int = 0,
        hash_algorithm: str = "sha256",
        disable_verification: bool = False,
        disable_hashtree: bool = False,
        salt: Optional[str] = None,
    ) -> List[str]:
        """Monta (sem executar) o comando ``add_hash_footer``."""
        img = Path(image)
        algo = algorithm or self.algorithm_for_key(key)
        key_path = Path(key) if key else (self.default_key(algo) if algo != "NONE" else None)
        size = int(partition_size) if partition_size else _align_up(img.stat().st_size)
        cmd: List[str] = [
            "add_hash_footer",
            "--image", str(img),
            "--partition_name", str(partition_name),
            "--partition_size", str(size),
            "--hash_algorithm", hash_algorithm,
            "--rollback_index", str(int(rollback_index)),
        ]
        if salt:
            cmd += ["--salt", salt]
        flags = avb_flags(disable_verification, disable_hashtree)
        if flags:
            cmd += ["--flags", str(flags)]
        if algo != "NONE":
            cmd += ["--algorithm", algo]
            if key_path is not None:
                cmd += ["--key", str(key_path)]
        return cmd

    def add_hash_footer(self, image: str | Path, partition_name: str, **kwargs) -> Dict[str, object]:
        """Assina ``image`` no lugar com rodapé hash AVB (boot/vendor_boot/dtbo/...).

        A imagem precisa ter espaço livre dentro de ``partition_size`` para o
        rodapé; em caso de dúvida passe ``partition_size`` alinhado (4096) ou
        use o tamanho real da partição do dispositivo.
        """
        cmd = self.build_add_hash_footer_command(image, partition_name, **kwargs)
        self._run(cmd)
        log.info("Hash footer aplicado: %s (%s)", image, partition_name)
        return {"image": str(image), "command": cmd}

    def build_add_hashtree_footer_command(
        self,
        image: str | Path,
        partition_name: str,
        partition_size: Optional[int] = None,
        key: Optional[str | Path] = None,
        algorithm: Optional[str] = None,
        rollback_index: int = 0,
        hash_algorithm: str = "sha256",
        block_size: int = 4096,
        disable_verification: bool = False,
        disable_hashtree: bool = False,
        salt: Optional[str] = None,
        do_not_generate_fec: bool = False,
    ) -> List[str]:
        """Monta (sem executar) o comando ``add_hashtree_footer``."""
        img = Path(image)
        algo = algorithm or self.algorithm_for_key(key)
        key_path = Path(key) if key else (self.default_key(algo) if algo != "NONE" else None)
        size = int(partition_size) if partition_size else _align_up(img.stat().st_size)
        cmd: List[str] = [
            "add_hashtree_footer",
            "--image", str(img),
            "--partition_name", str(partition_name),
            "--partition_size", str(size),
            "--hash_algorithm", hash_algorithm,
            "--block_size", str(int(block_size)),
            "--rollback_index", str(int(rollback_index)),
        ]
        if salt:
            cmd += ["--salt", salt]
        flags = avb_flags(disable_verification, disable_hashtree)
        if flags:
            cmd += ["--flags", str(flags)]
        if do_not_generate_fec:
            cmd.append("--do_not_generate_fec")
        if algo != "NONE":
            cmd += ["--algorithm", algo]
            if key_path is not None:
                cmd += ["--key", str(key_path)]
        return cmd

    def add_hashtree_footer(self, image: str | Path, partition_name: str, **kwargs) -> Dict[str, object]:
        """Recalcula hashtree + rodapé em partições dinâmicas (system/vendor/product/...)."""
        cmd = self.build_add_hashtree_footer_command(image, partition_name, **kwargs)
        self._run(cmd)
        log.info("Hashtree footer aplicado: %s (%s)", image, partition_name)
        return {"image": str(image), "command": cmd}

    # ---------------- utilidades ----------------
    def erase_footer(self, image: str | Path) -> Dict[str, object]:
        """Remove o rodapé AVB existente (``avbtool erase_footer``)."""
        cmd = ["erase_footer", "--image", str(image)]
        self._run(cmd)
        return {"image": str(image), "command": cmd}

    def extract_public_key(self, key: str | Path, output: str | Path) -> Dict[str, object]:
        """Extrai a chave pública (``avbtool extract_public_key``) para encadeamento."""
        out = Path(output)
        ensure_dir(out.parent)
        cmd = ["extract_public_key", "--key", str(key), "--output", str(out)]
        self._run(cmd)
        return {"output": str(out), "command": cmd}
