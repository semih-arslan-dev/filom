# -*- coding: utf-8 -*-
"""filom.ico dosyasini uretir (arac). Calistirma: python araclar/ikon_uret.py"""
import os
import struct
import zlib

NAVY = (31, 70, 135)
WHITE = (255, 255, 255)
CAM = (31, 70, 135)
TEKER = (110, 166, 255)


def rrect(x, y, x0, y0, x1, y1, r):
    if x < x0 or x > x1 or y < y0 or y > y1:
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def color(x, y):
    for cx in (0.32, 0.68):
        r = ((x - cx) ** 2 + (y - 0.68) ** 2) ** 0.5
        if r < 0.055:
            return WHITE
        if r < 0.105:
            return TEKER
        if r < 0.135:
            return NAVY
    if 0.36 <= y <= 0.47 and 0.33 - (y - 0.36) * 0.5 <= x <= 0.67 + (y - 0.36) * 0.5 and abs(x - 0.5) > 0.02:
        return CAM
    if 0.29 <= y <= 0.5 and 0.29 - (y - 0.29) * 0.5 <= x <= 0.71 + (y - 0.29) * 0.5:
        return WHITE
    if rrect(x, y, 0.13, 0.47, 0.87, 0.69, 0.06):
        return WHITE
    if rrect(x, y, 0.03, 0.03, 0.97, 0.97, 0.20):
        return NAVY
    return None


def render(n, ss=4):
    rows = []
    for py in range(n):
        row = bytearray()
        for px in range(n):
            acc = [0, 0, 0, 0]
            for sy in range(ss):
                for sx in range(ss):
                    c = color((px + (sx + .5) / ss) / n, (py + (sy + .5) / ss) / n)
                    if c:
                        acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]; acc[3] += 1
            k = ss * ss
            if acc[3]:
                row += bytes((acc[0] // acc[3], acc[1] // acc[3], acc[2] // acc[3], 255 * acc[3] // k))
            else:
                row += b"\0\0\0\0"
        rows.append(bytes(row))
    return rows


def png(n, rows):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\0" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    sizes = [16, 24, 32, 48, 64, 256]
    imgs = [png(n, render(n, 4 if n < 128 else 2)) for n in sizes]
    head = struct.pack("<HHH", 0, 1, len(sizes))
    off = 6 + 16 * len(sizes)
    ent = b""
    for n, d in zip(sizes, imgs):
        ent += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(d), off)
        off += len(d)
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "filom.ico")
    with open(out, "wb") as f:
        f.write(head + ent + b"".join(imgs))
    print(out)


if __name__ == "__main__":
    main()
