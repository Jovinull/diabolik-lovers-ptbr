"""Pure-Python VCDIFF (RFC 3284) decoder, enough for deltas made by ``xdelta3 -e -S none``.

It exists so the installer needs no external binary on Windows or Linux. Supported: the default
code table, VCD_SOURCE windows, the xdelta3 application header and the Adler-32 window checksum.
Refused with a clear error: secondary compression (use ``-S none``), custom code tables, VCD_TARGET.
Standard library only.
"""
from __future__ import annotations

import hashlib
import struct
import zlib
from typing import BinaryIO, Callable

MAGIC = b"\xd6\xc3\xc4\x00"


class VCDiffError(ValueError):
    pass


def _varint(buf: memoryview | bytes, pos: int) -> tuple[int, int]:
    n = 0
    while True:
        if pos >= len(buf):
            raise VCDiffError("delta truncated")
        b = buf[pos]
        pos += 1
        n = (n << 7) | (b & 0x7F)
        if not b & 0x80:
            return n, pos
        if n > 1 << 62:
            raise VCDiffError("invalid integer in delta")


def _code_table() -> list[tuple[tuple[str, int, int], tuple[str, int, int]]]:
    """RFC 3284 section 5.6; each entry is two (type, size, mode) instructions, type '' = none."""
    none = ("", 0, 0)
    t: list = [(("R", 0, 0), none), (("A", 0, 0), none)]
    t += [(("A", s, 0), none) for s in range(1, 18)]
    for mode in range(9):
        t.append((("C", 0, mode), none))
        t += [(("C", s, mode), none) for s in range(4, 19)]
    for mode in range(6):
        for a in range(1, 5):
            for c in (4, 5, 6):
                t.append((("A", a, 0), ("C", c, mode)))
    for mode in range(6, 9):
        for a in range(1, 5):
            t.append((("A", a, 0), ("C", 4, mode)))
    for mode in range(9):
        t.append((("C", 4, mode), ("A", 1, 0)))
    if len(t) != 256:  # pragma: no cover
        raise AssertionError(len(t))
    return t


_TABLE = _code_table()


def decode(delta: bytes, source: BinaryIO, out: BinaryIO, *, expect_size: int | None = None,
           progress: Callable[[int], None] | None = None, check: Callable[[], None] | None = None) -> tuple[str, int]:
    """Apply ``delta`` against the file ``source`` and write the result to ``out``.

    Returns (sha256 of the output, output size). ``check`` is called once per window and may raise
    to cancel. The caller must still compare the hash with the manifest.
    """
    d = memoryview(delta)
    if bytes(d[:4]) != MAGIC:
        raise VCDiffError("not a VCDIFF file")
    pos = 4
    if pos >= len(d):
        raise VCDiffError("delta truncated")
    ind = d[pos]
    pos += 1
    if ind & 0x01:
        raise VCDiffError("delta uses secondary compression; rebuild it with -S none")
    if ind & 0x02:
        raise VCDiffError("custom code table is not supported")
    if ind & 0xF8:
        raise VCDiffError("unknown header flags")
    if ind & 0x04:
        n, pos = _varint(d, pos)
        pos += n
    sha = hashlib.sha256()
    total = 0
    while pos < len(d):
        win = d[pos]
        pos += 1
        if win & 0x02:
            raise VCDiffError("VCD_TARGET windows are not supported")
        if win & 0xF8:
            raise VCDiffError("unknown window flags")
        seg = b""
        if win & 0x01:
            ssize, pos = _varint(d, pos)
            spos, pos = _varint(d, pos)
            source.seek(spos)
            seg = source.read(ssize)
            if len(seg) != ssize:
                raise VCDiffError("source file shorter than the delta expects")
        seglen = len(seg)
        enc_len, pos = _varint(d, pos)
        end = pos + enc_len
        if end > len(d):
            raise VCDiffError("delta truncated")
        tlen, pos = _varint(d, pos)
        dind = d[pos]
        pos += 1
        if dind & 0x07:
            raise VCDiffError("delta uses secondary compression; rebuild it with -S none")
        dlen, pos = _varint(d, pos)
        ilen, pos = _varint(d, pos)
        alen, pos = _varint(d, pos)
        adler = None
        if win & 0x04:
            adler = struct.unpack(">I", bytes(d[pos:pos + 4]))[0]
            pos += 4
        if pos + dlen + ilen + alen != end:
            raise VCDiffError("window sections do not add up")
        data = d[pos:pos + dlen]
        inst = d[pos + dlen:pos + dlen + ilen]
        addr = d[pos + dlen + ilen:end]
        pos = end
        target = _run_window(seg, seglen, tlen, data, inst, addr)
        if adler is not None and (zlib.adler32(target) & 0xFFFFFFFF) != adler:
            raise VCDiffError("window checksum mismatch (corrupted delta or wrong source file)")
        out.write(target)
        sha.update(target)
        total += len(target)
        if progress:
            progress(total)
        if check:
            check()
    if expect_size is not None and total != expect_size:
        raise VCDiffError(f"output has {total} bytes, expected {expect_size}")
    return sha.hexdigest(), total


def _run_window(seg: bytes, seglen: int, tlen: int, data: memoryview, inst: memoryview, addr: memoryview) -> bytearray:
    out = bytearray()
    near = [0, 0, 0, 0]
    nxt = 0
    same = [0] * 768
    dp = ip = ap = 0
    table = _TABLE
    while ip < len(inst):
        code = inst[ip]
        ip += 1
        for typ, size, mode in table[code]:
            if not typ:
                continue
            if size == 0:
                size, ip = _varint(inst, ip)
            if typ == "A":
                if dp + size > len(data):
                    raise VCDiffError("ADD runs past the data section")
                out += data[dp:dp + size]
                dp += size
            elif typ == "R":
                if dp >= len(data):
                    raise VCDiffError("RUN runs past the data section")
                out += bytes((data[dp],)) * size
                dp += 1
            else:
                here = seglen + len(out)
                if mode == 0:
                    a, ap = _varint(addr, ap)
                elif mode == 1:
                    v, ap = _varint(addr, ap)
                    a = here - v
                elif mode < 6:
                    v, ap = _varint(addr, ap)
                    a = near[mode - 2] + v
                else:
                    if ap >= len(addr):
                        raise VCDiffError("address section truncated")
                    a = same[(mode - 6) * 256 + addr[ap]]
                    ap += 1
                if a < 0 or a >= here:
                    raise VCDiffError("COPY address out of range")
                near[nxt] = a
                nxt = (nxt + 1) % 4
                same[a % 768] = a
                if a + size <= seglen:
                    out += seg[a:a + size]
                elif a >= seglen:
                    s = a - seglen
                    if s + size <= len(out):
                        out += out[s:s + size]
                    else:  # overlapping copy: repeat byte by byte, as the RFC defines it
                        for _ in range(size):
                            out.append(out[s])
                            s += 1
                else:  # starts in the source segment and continues into the target window
                    first = seglen - a
                    out += seg[a:]
                    s = 0
                    for _ in range(size - first):
                        out.append(out[s])
                        s += 1
    if len(out) != tlen:
        raise VCDiffError("window has the wrong size")
    if dp != len(data) or ap != len(addr):
        raise VCDiffError("window sections were not fully used")
    return out
