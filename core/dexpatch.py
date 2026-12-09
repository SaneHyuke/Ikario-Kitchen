"""Dependency-free DEX signature-check patching.

Android 16 (dex 041) can store several dex files inside a single
``classes.dex`` ("dex container").  baksmali only disassembles the first entry
unless you ask for ``classes.dex/1``, so patching the smali tree and
recompiling it would silently miss the package manager code (and smali 3.0.10
cannot write dex containers back).

This module patches the target methods directly in the dex bytecode instead:
the method is changed to immediately return ``0`` (int) or ``true`` (boolean).
The dex/container layout is untouched, only the checksum and SHA-1 of each dex
part are refreshed.
"""

from __future__ import annotations

import hashlib
import struct
import zlib
from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional


class DexError(RuntimeError):
    pass


# Classes that contain the framework signature checks.  Older ROMs keep these
# methods in PackageManagerService, newer ones in PackageManagerServiceUtils.
TARGET_CLASS_NAMES = {
    "PackageManagerServiceUtils",
    "PackageManagerService",
}

TARGET_METHOD_NAMES = {
    "compareSignatures",
    "compareSignatureArrays",
    "comparePackageSignatures",
    "verifySignatures",
}


@dataclass(frozen=True)
class DexPart:
    offset: int
    size: int
    version: int


def _u16(data: bytes | bytearray, off: int) -> int:
    return struct.unpack_from("<H", data, off)[0]


def _u32(data: bytes | bytearray, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def _uleb128(data: bytes | bytearray, off: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while True:
        if off >= len(data):
            raise DexError("truncated uleb128")
        byte = data[off]
        off += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, off
        shift += 7
        if shift > 35:
            raise DexError("invalid uleb128")


def read_dex_parts(data: bytes | bytearray) -> List[DexPart]:
    """Return every dex stored in *data*.

    A normal dex file has one part; an Android 16 dex container has one part
    per embedded dex.  Parts are concatenated, each header's ``file_size``
    telling where the next header starts.
    """
    parts: List[DexPart] = []
    off = 0
    total = len(data)
    while off + 0x70 <= total and data[off : off + 4] == b"dex\n":
        header_size = _u32(data, off + 0x24)
        file_size = _u32(data, off + 0x20)
        if header_size < 0x70:
            raise DexError(f"invalid header_size {header_size:#x} at {off:#x}")
        if file_size < header_size or off + file_size > total:
            raise DexError(f"invalid file_size {file_size} at {off:#x}")
        try:
            version = int(data[off + 4 : off + 7])
        except ValueError as exc:
            raise DexError("invalid dex version") from exc
        parts.append(DexPart(off, file_size, version))
        off += file_size
    if not parts:
        raise DexError("not a dex file (missing dex magic)")
    if off != total:
        raise DexError(f"unexpected trailing {total - off} bytes after dex data")
    return parts


class _Dex:
    def __init__(self, data: bytearray, part: DexPart):
        self.data = data
        self.part = part
        self.base = part.offset
        self.size = part.size
        self.header_size = _u32(data, self.base + 0x24)
        self.string_ids_size = _u32(data, self.base + 0x38)
        raw_string_ids = _u32(data, self.base + 0x3C)
        # Container parts usually use offsets relative to the container start.
        # A dex that was extracted from a container can reference a shared
        # string table living in a later part, so its offsets are still
        # absolute (>= base).
        self.absolute_offsets = self.base == 0 or raw_string_ids >= self.base
        self.string_ids_off = self._abs(raw_string_ids)
        self.type_ids_size = _u32(data, self.base + 0x40)
        self.type_ids_off = self._abs(_u32(data, self.base + 0x44))
        self.proto_ids_size = _u32(data, self.base + 0x48)
        self.proto_ids_off = self._abs(_u32(data, self.base + 0x4C))
        self.method_ids_size = _u32(data, self.base + 0x58)
        self.method_ids_off = self._abs(_u32(data, self.base + 0x5C))
        self.class_defs_size = _u32(data, self.base + 0x60)
        self.class_defs_off = self._abs(_u32(data, self.base + 0x64))
        self._strings: List[Optional[str]] = [None] * self.string_ids_size
        self._types: List[Optional[str]] = [None] * self.type_ids_size
        self._protos: Dict[int, str] = {}

    def _abs(self, off: int) -> int:
        if not off:
            return 0
        return off if self.absolute_offsets else self.base + off

    def _require(self, off: int, length: int, what: str) -> None:
        # Strings and other shared data may live in another part of the
        # container, so validate against the whole buffer.
        if off < 0 or off + length > len(self.data):
            raise DexError(f"{what} outside container bounds at {off:#x}")

    def _require_part(self, off: int, length: int, what: str) -> None:
        if off < self.base or off + length > self.base + self.size:
            raise DexError(f"{what} outside dex bounds at {off:#x}")

    def string(self, idx: int) -> str:
        if idx < 0 or idx >= self.string_ids_size:
            raise DexError(f"string index out of range: {idx}")
        cached = self._strings[idx]
        if cached is not None:
            return cached
        off = self._abs(_u32(self.data, self.string_ids_off + idx * 4))
        self._require(off, 1, "string_data")
        _, pos = _uleb128(self.data, off)
        end = self.data.find(b"\x00", pos)
        if end < 0:
            raise DexError("unterminated string")
        raw = bytes(self.data[pos:end])
        try:
            value = raw.decode("utf-8")
        except UnicodeDecodeError:
            value = raw.decode("utf-8", "replace")
        self._strings[idx] = value
        return value

    def type_name(self, idx: int) -> str:
        if idx < 0 or idx >= self.type_ids_size:
            raise DexError(f"type index out of range: {idx}")
        cached = self._types[idx]
        if cached is None:
            cached = self.string(_u32(self.data, self.type_ids_off + idx * 4))
            self._types[idx] = cached
        return cached

    def proto(self, idx: int) -> str:
        cached = self._protos.get(idx)
        if cached is not None:
            return cached
        if idx < 0 or idx >= self.proto_ids_size:
            raise DexError(f"proto index out of range: {idx}")
        base = self.proto_ids_off + idx * 12
        ret = self.type_name(_u32(self.data, base + 4))
        params_off = self._abs(_u32(self.data, base + 8))
        if params_off:
            count = _u32(self.data, params_off)
            self._require(params_off + 4, count * 2, "type_list")
            params = "".join(
                self.type_name(_u16(self.data, params_off + 4 + i * 2))
                for i in range(count)
            )
        else:
            params = ""
        value = f"({params}){ret}"
        self._protos[idx] = value
        return value

    def method_info(self, idx: int) -> tuple[str, str, str]:
        if idx < 0 or idx >= self.method_ids_size:
            raise DexError(f"method index out of range: {idx}")
        base = self.method_ids_off + idx * 8
        class_idx = _u16(self.data, base)
        proto_idx = _u16(self.data, base + 2)
        name_idx = _u32(self.data, base + 4)
        return self.type_name(class_idx), self.string(name_idx), self.proto(proto_idx)

    def iter_methods(self, class_data_off: int) -> Iterator[tuple[int, int, int]]:
        """Yield ``(method_idx, access_flags, code_off)`` for a class."""
        data = self.data
        off = self._abs(class_data_off)
        sf, off = _uleb128(data, off)
        inf, off = _uleb128(data, off)
        dm, off = _uleb128(data, off)
        vm, off = _uleb128(data, off)

        idx = 0
        for _ in range(sf):
            diff, off = _uleb128(data, off)
            idx += diff
            _, off = _uleb128(data, off)
        idx = 0
        for _ in range(inf):
            diff, off = _uleb128(data, off)
            idx += diff
            _, off = _uleb128(data, off)

        for count in (dm, vm):
            idx = 0
            for _ in range(count):
                diff, off = _uleb128(data, off)
                idx += diff
                flags, off = _uleb128(data, off)
                code_off, off = _uleb128(data, off)
                yield idx, flags, code_off

    def emit_constant_return(self, code_off: int, value: int) -> None:
        """Replace a method body with ``const/4 v0, value; return v0``.

        The rest of the code item is filled with ``nop`` so the dead code stays
        structurally valid.  Methods with exception handlers are skipped by the
        caller; overwriting handler code would break verification.
        """
        off = self._abs(code_off)
        self._require_part(off, 16, "code_item")
        registers = _u16(self.data, off)
        tries_size = _u16(self.data, off + 6)
        insns_size = _u32(self.data, off + 12)
        if registers < 1:
            raise DexError("cannot patch method without registers")
        if tries_size:
            raise DexError("method has exception handlers")
        if insns_size < 2:
            raise DexError("method body is too small")
        insns = off + 16
        self._require_part(insns, insns_size * 2, "insns")
        # const/4 v0, #value  (format 11n)
        self.data[insns] = 0x12
        self.data[insns + 1] = ((value & 0x0F) << 4) | 0x00
        # return v0 (format 11x)
        self.data[insns + 2] = 0x0F
        self.data[insns + 3] = 0x00
        if insns_size > 2:
            self.data[insns + 4 : insns + insns_size * 2] = b"\x00" * (
                insns_size * 2 - 4
            )

    def fix_hashes(self) -> None:
        start = self.base
        end = start + self.size
        signature = hashlib.sha1(self.data[start + 32 : end]).digest()
        self.data[start + 12 : start + 32] = signature
        checksum = zlib.adler32(self.data[start + 12 : end]) & 0xFFFFFFFF
        struct.pack_into("<I", self.data, start + 8, checksum)


def _simple_class_name(name: str) -> str:
    return name.rstrip(";").rsplit("/", 1)[-1]


def _return_value_for_type(ret_type: str) -> Optional[int]:
    # compareSignatures/compareSignatureArrays return int (0 == match).
    if ret_type in ("I", "S", "B", "C", "J"):
        return 0
    # verifySignatures/comparePackageSignatures return boolean (true == match).
    if ret_type == "Z":
        return 1
    return None


def patch_dex_signature_checks(data: bytearray) -> List[dict]:
    """Patch signature checks inside all dex parts of *data* in place.

    Returns one entry per patched method.  The bytearray keeps the original
    container size, so it can be written back to ``classes.dex`` unchanged.
    """
    patched: List[dict] = []
    for part in read_dex_parts(data):
        dex = _Dex(data, part)
        for class_idx in range(dex.class_defs_size):
            class_def_off = dex.class_defs_off + class_idx * 32
            dex._require(class_def_off, 32, "class_def")
            class_name = dex.type_name(_u32(data, class_def_off))
            if _simple_class_name(class_name) not in TARGET_CLASS_NAMES:
                continue
            class_data_off = _u32(data, class_def_off + 24)
            if not class_data_off:
                continue
            for method_idx, _flags, code_off in dex.iter_methods(class_data_off):
                if not code_off:
                    continue
                _mclass, name, proto = dex.method_info(method_idx)
                if name not in TARGET_METHOD_NAMES:
                    continue
                ret_type = proto.rsplit(")", 1)[-1]
                value = _return_value_for_type(ret_type)
                if value is None:
                    continue
                try:
                    dex.emit_constant_return(code_off, value)
                except DexError:
                    # Leave unusual methods (e.g. with try/catch) untouched.
                    continue
                patched.append(
                    {
                        "class": class_name,
                        "method": f"{name}{proto}",
                        "returns": value,
                    }
                )
        dex.fix_hashes()
    return patched
