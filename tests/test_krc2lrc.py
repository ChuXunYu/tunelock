import zlib

import pytest

from tools import fix_ncm_lrc, krc2lrc


def _make_synthetic_krc(text: str) -> bytes:
    compressed = zlib.compress(text.encode("utf-8"))
    xored = bytes(b ^ krc2lrc.KRC_KEY[i % 16] for i, b in enumerate(compressed))
    return b"krc1" + xored


def test_krc_decrypt_and_convert_to_lrc():
    krc_text = (
        "[ti:测试歌名]\n"
        "[ar:测试歌手]\n"
        "[id:$00000000]\n"
        "[offset:500]\n"
        "[1000,2000]<0,500,0>你<500,500,0>好\n"
        "[65000,1000]<250,500,0>世界\n"
    )
    decrypted = krc2lrc.decrypt_krc(_make_synthetic_krc(krc_text))
    assert "[ti:测试歌名]" in decrypted

    lrc = krc2lrc.krc_to_lrc(decrypted)
    assert "[ti:测试歌名]" in lrc
    assert "[ar:测试歌手]" in lrc
    assert "[id:" not in lrc
    assert "[00:01.50]你好" in lrc
    assert "[01:05.75]世界" in lrc


def test_krc_invalid_magic():
    with pytest.raises(ValueError, match="krc1"):
        krc2lrc.decrypt_krc(b"bad0payload")


def test_krc_clean_name():
    raw = "周杰伦 - 晴天-0123456789abcdef0123456789abcdef-1234ab-00000000.krc"
    assert krc2lrc.clean_name(raw) == "周杰伦 - 晴天.lrc"
    assert krc2lrc.clean_name("plain_song.krc") == "plain_song.lrc"


def test_fix_ncm_lrc_file(tmp_path):
    lrc_file = tmp_path / "song.lrc"
    lrc_file.write_text(
        '{"t":0,"c":[{"tx":"作词: "},{"tx":"方文山"}]}\n'
        '{"t":1250,"c":[{"tx":"作曲: 周杰伦"}]}\n'
        "[00:10.356]第一句歌词\n"
        "[01:02.5]第二句歌词\n",
        encoding="utf-8-sig",
    )
    fix_ncm_lrc.fix_file(str(lrc_file))
    lines = lrc_file.read_text(encoding="utf-8").splitlines()
    assert lines == [
        "[00:00.00]作词: 方文山",
        "[00:01.25]作曲: 周杰伦",
        "[00:10.35]第一句歌词",
        "[01:02.50]第二句歌词",
    ]
