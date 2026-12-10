from __future__ import annotations

import base64
import json
import struct

import pytest
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from tools import netease


def _pkcs7_pad(data: bytes, block: int = 16) -> bytes:
    pad = block - (len(data) % block)
    return data + bytes([pad] * pad)


def _aes_ecb_encrypt(key: bytes, data: bytes) -> bytes:
    enc = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return enc.update(_pkcs7_pad(data)) + enc.finalize()


def _make_synthetic_ncm(audio_plain: bytes, meta: dict | None = None, cover: bytes = b"") -> bytes:
    rc4_key = b"1234567890abcdef"
    key_plain = b"neteasecloudmusic" + rc4_key
    key_enc = bytes(b ^ 0x64 for b in _aes_ecb_encrypt(netease.CORE_KEY, key_plain))

    if meta is not None:
        meta_json = b"music:" + json.dumps(meta, ensure_ascii=False).encode("utf-8")
        meta_b64 = base64.b64encode(_aes_ecb_encrypt(netease.MODIFY_KEY, meta_json))
        meta_raw = bytes(b ^ 0x63 for b in (netease.META_PREFIX + meta_b64))
    else:
        meta_raw = b""

    t = netease.build_xor_table(netease.build_key_box(rc4_key))
    audio_enc = bytes(b ^ t[i & 0xFF] for i, b in enumerate(audio_plain))

    buf = bytearray()
    buf += netease.NCM_MAGIC
    buf += b"\x00\x00"
    buf += struct.pack("<I", len(key_enc)) + key_enc
    buf += struct.pack("<I", len(meta_raw)) + meta_raw
    buf += b"\x00" * 5  # CRC32(4) + image_ver(1)
    buf += struct.pack("<I", len(cover))
    buf += struct.pack("<I", len(cover))
    buf += cover
    buf += audio_enc
    return bytes(buf)


def test_decrypt_ncm_flac_roundtrip():
    plain = b"fLaC" + bytes(range(256)) * 2
    meta = {
        "musicName": "测试歌曲",
        "artist": [["歌手A", 1], ["歌手B", 2]],
        "album": "测试专辑",
        "bitrate": 960000,
        "duration": 215000,
    }
    cover = b"\xff\xd8\xff\xe0FAKEJPEG"
    ncm_bytes = _make_synthetic_ncm(plain, meta=meta, cover=cover)

    audio, parsed_meta, parsed_cover = netease.decrypt_ncm(ncm_bytes)
    assert audio == plain
    assert parsed_meta == meta
    assert parsed_cover == cover
    assert netease.sniff_ext(audio) == "flac"
    assert netease.format_meta(parsed_meta) == "测试歌曲 | 歌手A / 歌手B | 测试专辑 | 960kbps | 215s"


def test_decrypt_ncm_mp3_without_meta():
    plain = b"ID3\x03\x00" + b"\xaa" * 64
    ncm_bytes = _make_synthetic_ncm(plain, meta=None, cover=b"")

    audio, parsed_meta, parsed_cover = netease.decrypt_ncm(ncm_bytes)
    assert audio == plain
    assert parsed_meta is None
    assert parsed_cover is None
    assert netease.sniff_ext(audio) == "mp3"


def test_decrypt_ncm_invalid_magic():
    with pytest.raises(ValueError, match="magic"):
        netease.decrypt_ncm(b"NOT_NCM_FILE_DATA")


def test_decrypt_one_writes_output(tmp_path):
    plain = b"fLaC\x00\x00\x00\x22" + b"\x11" * 32
    src = tmp_path / "demo.ncm"
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    src.write_bytes(_make_synthetic_ncm(plain, meta={"musicName": "Demo"}))

    assert netease.decrypt_one(str(src), str(out_dir)) is True
    assert (out_dir / "demo.flac").read_bytes() == plain
