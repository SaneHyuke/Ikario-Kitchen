"""Leitor mínimo de AndroidManifest.xml (AXML binário).

Sem dependências externas: usado para descobrir o nome do pacote de um APK
durante a varredura do debloater.
"""
from __future__ import annotations

import struct
import zipfile
from pathlib import Path
from typing import Optional

RES_STRING_POOL_TYPE = 0x0001
RES_XML_TYPE = 0x0003
RES_XML_START_ELEMENT_TYPE = 0x0102
UTF8_FLAG = 0x100

TYPE_STRING = 0x03


def _read_string_pool(data: bytes, offset: int) -> list[str]:
    _typ, _header_size, _size = struct.unpack_from("<HHI", data, offset)
    string_count, _style_count, flags, strings_start, _styles_start = struct.unpack_from(
        "<IIIII", data, offset + 8
    )
    utf8 = bool(flags & UTF8_FLAG)
    offsets = struct.unpack_from(f"<{string_count}I", data, offset + 28)
    base = offset + strings_start
    strings: list[str] = []
    for off in offsets:
        pos = base + off
        try:
            if utf8:
                n = data[pos]
                pos += 1
                if n & 0x80:
                    n = ((n & 0x7F) << 8) | data[pos]
                    pos += 1
                pos += 1  # utf-16 length (ignored)
                strings.append(data[pos:pos + n].decode("utf-8", "replace"))
            else:
                n = struct.unpack_from("<H", data, pos)[0]
                pos += 2
                if n & 0x8000:
                    n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", data, pos)[0]
                    pos += 2
                strings.append(data[pos:pos + n * 2].decode("utf-16-le", "replace"))
        except Exception:
            strings.append("")
    return strings


def parse_manifest_package(data: bytes) -> Optional[str]:
    """Retorna o atributo ``package`` do elemento ``<manifest>``."""
    try:
        chunk_type, header_size, total = struct.unpack_from("<HHI", data, 0)
    except struct.error:
        return None
    if chunk_type != RES_XML_TYPE:
        return None

    strings: list[str] = []
    offset = header_size
    while offset + 8 <= total and offset + 8 <= len(data):
        chunk_type, _chunk_header, chunk_size = struct.unpack_from("<HHI", data, offset)
        if chunk_size <= 0:
            break
        if chunk_type == RES_STRING_POOL_TYPE:
            strings = _read_string_pool(data, offset)
        elif chunk_type == RES_XML_START_ELEMENT_TYPE:
            try:
                ns, name = struct.unpack_from("<II", data, offset + 16)
                attr_start, attr_size, attr_count = struct.unpack_from("<HHH", data, offset + 24)
            except struct.error:
                break
            element = strings[name] if name < len(strings) else ""
            if element == "manifest":
                attr_pos = offset + 16 + attr_start
                for i in range(attr_count):
                    a = attr_pos + i * (attr_size or 20)
                    try:
                        _a_ns, a_name, a_raw = struct.unpack_from("<III", data, a)
                        _a_size, _a_res0, a_type, a_data = struct.unpack_from("<HBBI", data, a + 12)
                    except struct.error:
                        break
                    attr_name = strings[a_name] if a_name < len(strings) else ""
                    if attr_name != "package":
                        continue
                    if a_raw and a_raw < len(strings) and strings[a_raw]:
                        return strings[a_raw]
                    if a_type == TYPE_STRING and a_data < len(strings):
                        return strings[a_data]
                    return None
        offset += chunk_size
    return None


def get_apk_package(apk: str | Path) -> Optional[str]:
    """Lê o pacote do AndroidManifest.xml dentro de um APK."""
    try:
        with zipfile.ZipFile(apk) as z:
            data = z.read("AndroidManifest.xml")
    except Exception:
        return None
    return parse_manifest_package(data)
