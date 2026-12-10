import os

import pytest

from tests.test_netease import _make_synthetic_ncm
from tools import cli, decrypt, kugou


def test_platform_and_helpers():
    assert decrypt.platform_of("a.mflac") == "qq"
    assert decrypt.platform_of("a.MGG") == "qq"
    assert decrypt.platform_of("a.kgg") == "kugou"
    assert decrypt.platform_of("a.ncm") == "netease"
    assert decrypt.platform_of("a.mp3") is None
    assert decrypt.is_supported("song.ncm") is True
    assert decrypt.is_supported("song.wav") is False
    assert decrypt.qq_output_ext("a.mflac") == ".flac"
    assert decrypt.qq_output_ext("a.mgg") == ".ogg"


def test_parse_inputs_and_collect_tasks(tmp_path):
    in_dir = tmp_path / "music"
    sub_dir = in_dir / "nested"
    skip_dir = in_dir / "old_decoded"
    sub_dir.mkdir(parents=True)
    skip_dir.mkdir(parents=True)

    f1 = in_dir / "one.ncm"
    f2 = sub_dir / "two.kgg"
    f3 = skip_dir / "ignored.ncm"
    f4 = in_dir / "readme.txt"
    for f in (f1, f2, f3, f4):
        f.write_bytes(b"placeholder")

    parsed = decrypt.parse_inputs(f'"{f1}"; {f2}\n\n')
    assert parsed == [str(f1), str(f2)]

    non_rec = decrypt.collect_tasks([str(in_dir)], recursive=False)
    assert [os.path.basename(t[0]) for t in non_rec] == ["one.ncm"]

    rec = decrypt.collect_tasks([str(in_dir)], recursive=True)
    assert sorted(os.path.basename(t[0]) for t in rec) == ["one.ncm", "two.kgg"]


def test_kugou_sniff_and_invalid_header():
    assert kugou.sniff_ext(b"fLaC0000") == "flac"
    assert kugou.sniff_ext(b"ID3\x03") == "mp3"
    assert kugou.sniff_ext(b"OggS") == "ogg"
    assert kugou.sniff_ext(b"xxxx") == "bin"
    assert kugou.parse_header(b"short") is None


def test_cli_version_info_and_decrypt_ncm(tmp_path, capsys):
    plain = b"fLaC" + b"\x55" * 128
    ncm_file = tmp_path / "sample.ncm"
    out_dir = tmp_path / "decoded"
    ncm_file.write_bytes(_make_synthetic_ncm(plain, meta={"musicName": "Sample"}))

    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert "tunelock" in capsys.readouterr().out.lower()

    assert cli.main(["info", str(ncm_file)]) == 0
    info_out = capsys.readouterr().out
    assert "sample.ncm" in info_out

    assert cli.main(["decrypt", str(ncm_file), "-o", str(out_dir)]) == 0
    assert (out_dir / "sample.flac").read_bytes() == plain
