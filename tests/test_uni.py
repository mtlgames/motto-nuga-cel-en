"""tools/uni.py rebuild: identity, and a member that grows."""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import uni


def archive():
    head = bytearray(0xA000)
    struct.pack_into("<4H", head, 0, 3, 1, 7, 2)
    return bytes(head) + b"a" * uni.SECTOR + b"b" * 2 * uni.SECTOR


def members(data, tmp_path):
    path = tmp_path / "a.uni"
    path.write_bytes(data)
    return {i: b for i, _, b in uni.members(path)}


def test_rebuild_nothing_is_identity():
    assert uni.rebuild(archive(), {}) == archive()


def test_rebuild_grows_a_member_and_keeps_the_next(tmp_path):
    got = members(uni.rebuild(archive(), {3: b"z" * (uni.SECTOR + 1)}), tmp_path)
    assert got[3] == (b"z" * (uni.SECTOR + 1)).ljust(2 * uni.SECTOR, b"\0")
    assert got[7] == b"b" * 2 * uni.SECTOR
