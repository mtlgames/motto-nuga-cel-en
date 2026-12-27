"""ART2 textures: magic, u32 bits-per-pixel, u32 width, u32 height, char name[16], pixels, palette (RGBA8888).

A 256-colour palette is stored in the PS2's order: in every 32 entries, 8-15 and 16-23 are swapped. Read plain, edges
get wrong colours and cleared pixels show in the game."""
import struct

import numpy as np
from PIL import Image

PS2_ORDER = np.arange(256).reshape(8, 4, 8)[:, [0, 2, 1, 3]].reshape(-1)   # its own inverse


def ordered(palette):
    """A stored palette (N, 4) in index order, or one in index order as it is stored."""
    return palette[PS2_ORDER] if len(palette) == 256 else palette


def header(b):
    _, bpp, w, h = struct.unpack_from("<4sIII", b)
    return bpp, w, h, b[16:32].split(b"\0")[0].decode("cp932", "replace")


def decode(b):
    """PIL RGBA image; raises ValueError when the size does not match the header."""
    bpp, w, h, _ = header(b)
    pixels = w * h * bpp // 8
    colours = {4: 16, 8: 256}.get(bpp, 0)
    if bpp not in (4, 8, 32) or 32 + pixels + colours * 4 > len(b):
        raise ValueError(f"ART2 {bpp}bpp {w}x{h}: {len(b)} bytes")
    data = np.frombuffer(b, np.uint8, pixels, 32)
    if bpp == 32:
        return Image.fromarray(data.reshape(h, w, 4).copy(), "RGBA")
    if bpp == 4:
        data = np.stack([data & 15, data >> 4], 1).reshape(-1)
    pal = np.frombuffer(b, np.uint8, colours * 4, 32 + pixels).reshape(colours, 4)
    return Image.fromarray(ordered(pal)[data.reshape(h, w)], "RGBA")
