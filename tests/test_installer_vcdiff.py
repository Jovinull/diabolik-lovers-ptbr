"""The pure-Python VCDIFF decoder, on synthetic data and (when available) against real xdelta3 output."""
import hashlib
import io
import os
import shutil
import subprocess
import zlib
from pathlib import Path

import pytest

from dlptbr_installer import vcdiff
from installer_helpers import encode, varint

# Optional cross-check against the real xdelta3 (used only by tests, never shipped): found on PATH, or set XDELTA3=/path
XDELTA = Path(os.environ.get("XDELTA3") or shutil.which("xdelta3") or "/nonexistent")


def run(delta, src):
    out = io.BytesIO()
    sha, n = vcdiff.decode(delta, io.BytesIO(src), out)
    assert hashlib.sha256(out.getvalue()).hexdigest() == sha and n == len(out.getvalue())
    return out.getvalue()


def test_roundtrip_multi_window():
    src = os.urandom(300_000)
    tgt = src[:100_000] + b"X" * 50_000 + b"novo texto " * 1000 + src[130_000:]
    assert run(encode(src, tgt, window=64 * 1024), src) == tgt


def test_handmade_run_add_and_overlapping_copy():
    # ADD 'ab' ; COPY 6 bytes from target offset 0 (overlap, pattern repeats) ; RUN 5 x 'z'
    src = b""
    data = b"ab" + b"z"
    inst = bytes([3]) + bytes([19]) + varint(6) + bytes([0]) + varint(5)  # code 3 = ADD size 2
    addr = varint(0)
    body = varint(13) + b"\x00" + varint(len(data)) + varint(len(inst)) + varint(len(addr)) + data + inst + addr
    delta = b"\xd6\xc3\xc4\x00\x00" + b"\x00" + varint(len(body)) + body
    assert run(delta, src) == b"abababab" + b"zzzzz"


def test_checksum_mismatch_is_detected():
    src = os.urandom(5000)
    tgt = src[:100] + b"Q" * 10 + src[110:]
    d = bytearray(encode(src, tgt))
    d[-1] ^= 0xFF  # corrupt the addr/data tail
    with pytest.raises(vcdiff.VCDiffError):
        run(bytes(d), src)


def test_wrong_source_is_detected():
    src = os.urandom(20_000)
    tgt = src[:5000] + b"N" * 100 + src[5100:]
    d = encode(src, tgt)
    with pytest.raises(vcdiff.VCDiffError):
        run(d, os.urandom(20_000))


def test_truncated_and_garbage():
    src = os.urandom(8000)
    d = encode(src, src[:10] + b"zz" + src[12:])
    for bad in (d[:4], d[:-5], b"not a vcdiff", b""):
        with pytest.raises(vcdiff.VCDiffError):
            run(bad, src)


def test_secondary_compression_refused():
    with pytest.raises(vcdiff.VCDiffError, match="secondary"):
        run(b"\xd6\xc3\xc4\x00\x01\x02", b"")


@pytest.mark.skipif(not XDELTA.is_file(), reason="xdelta3 not installed (optional cross-check)")
def test_matches_real_xdelta3(tmp_path):
    src = os.urandom(2_000_000)
    tgt = bytearray(src)
    for pos in (1000, 500_000, 1_500_000):
        tgt[pos:pos + 3000] = os.urandom(3000)
    tgt = bytes(tgt[:1_900_000]) + b"fim" * 5000 + bytes(tgt[1_900_000:])
    (tmp_path / "s").write_bytes(src)
    (tmp_path / "t").write_bytes(tgt)
    subprocess.run([str(XDELTA), "-e", "-S", "none", "-f", "-s", str(tmp_path / "s"), str(tmp_path / "t"), str(tmp_path / "d")], check=True, capture_output=True)
    assert run((tmp_path / "d").read_bytes(), src) == tgt
