"""Synthetic data for the tests and the ``demo`` command: a tiny VCDIFF encoder and a fake game folder.

Nothing here is, or derives from, real game data: the "game" is random bytes with a made-up Title ID."""
from __future__ import annotations

import hashlib
import json
import os
import struct
import zlib
from pathlib import Path

TITLE = "PCSG99999"
BLOCK = 4096


def varint(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def encode(src: bytes, tgt: bytes, window: int = 1 << 20, adler: bool = True) -> bytes:
    """Minimal VCDIFF encoder (default code table): ADD (code 1), COPY SELF (code 19), RUN (code 0).
    Block-aligned matches against the same offset of the source; good enough for synthetic data."""
    out = bytearray(b"\xd6\xc3\xc4\x00\x00")
    for w0 in range(0, len(tgt), window):
        t = tgt[w0:w0 + window]
        data, inst, addr = bytearray(), bytearray(), bytearray()
        i = 0
        while i < len(t):
            a = w0 + i
            blk = t[i:i + BLOCK]
            if len(blk) >= 16 and src[a:a + len(blk)] == blk:
                j = i + len(blk)
                while j < len(t) and src[w0 + j:w0 + j + BLOCK] == t[j:j + BLOCK] and len(src[w0 + j:w0 + j + BLOCK]) == len(t[j:j + BLOCK]):
                    j += BLOCK
                inst += b"\x13" + varint(j - i)
                addr += varint(a)
                i = j
            elif blk and blk.count(blk[0:1]) == len(blk) and len(blk) >= 16:
                data += blk[0:1]
                inst += b"\x00" + varint(len(blk))
                i += len(blk)
            else:
                j = i + BLOCK
                data += t[i:j]
                inst += b"\x01" + varint(len(t[i:j]))
                i = j
        body = varint(len(t)) + b"\x00" + varint(len(data)) + varint(len(inst)) + varint(len(addr))
        flags = 0x01  # VCD_SOURCE
        if adler:
            flags |= 0x04
            body += struct.pack(">I", zlib.adler32(t) & 0xFFFFFFFF)
        body += bytes(data) + bytes(inst) + bytes(addr)
        out += bytes([flags]) + varint(len(src)) + varint(0) + varint(len(body)) + body
    return bytes(out)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def make_world(tmp: Path, sizes=(300_000, 80_000, 30_000), identity=True):
    """Returns (game_dir, package_dir, backup_dir, info). The package is a schema-2 manifest + deltas."""
    game, pkgd, backup = tmp / "game" / TITLE, tmp / "pkg", tmp / "backup"
    paths = ["data/GAME.cpk", "data/SYSTEM.cpk", "sce_sys/trophy/NPWR00000_00/TROPHY.TRP"]
    groups = ["core", "core", "trophy"]
    pkgd.mkdir(parents=True)
    files = []
    info = {}
    rng = os.urandom
    for rel, size, grp in zip(paths, sizes, groups):
        orig = rng(size)
        new = orig[: size // 3] + (b"PT-BR traduzido " * 300) + orig[size // 3 + 2000:]
        (game / rel).parent.mkdir(parents=True, exist_ok=True)
        (game / rel).write_bytes(orig)
        name = Path(rel).name + ".vcdiff"
        d = encode(orig, new, window=64 * 1024)
        (pkgd / name).write_bytes(d)
        files.append({"path": rel, "group": grp, "required": grp == "core", "base_sha256": sha(orig), "base_size": len(orig),
                      "output_sha256": sha(new), "output_size": len(new), "delta": name, "delta_sha256": sha(d), "delta_size": len(d)})
        info[rel] = (orig, new)
    if identity:
        (game / "sce_sys").mkdir(exist_ok=True)
        (game / "sce_sys/param.sfo").write_bytes(b"\0PSF" + TITLE.encode() + b"\0" * 20)
    manifest = {"schema": 2, "name": "synthetic", "version": "0.0.0-test", "title_id": TITLE, "language": "pt-BR", "files": files}
    if identity:
        manifest["identity"] = {"file": "sce_sys/param.sfo", "contains": TITLE}
    (pkgd / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return game, pkgd, backup, info


def read(game: Path, rel: str) -> bytes:
    return (game / rel).read_bytes()
