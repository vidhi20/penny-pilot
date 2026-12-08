#!/usr/bin/env python3
"""Tiny QR code generator (version 3, error level M, byte mode, mask 0) -> SVG.
Stdlib only. Enough for URLs up to 42 bytes.  Usage: python3 qr.py URL OUT.svg"""
import sys

SIZE = 29  # version 3
DATA_CW, ECC_CW = 44, 26

# GF(256) tables
EXP, LOG = [0] * 512, [0] * 256
x = 1
for i in range(255):
    EXP[i] = x; LOG[x] = i
    x <<= 1
    if x & 0x100: x ^= 0x11D
for i in range(255, 512): EXP[i] = EXP[i - 255]
mul = lambda a, b: 0 if a == 0 or b == 0 else EXP[LOG[a] + LOG[b]]

def rs_ecc(data, n):
    gen = [1]
    for i in range(n):  # multiply by (x - a^i)
        ng = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            ng[j] ^= g
            ng[j + 1] ^= mul(g, EXP[i])
        gen = ng
    rem = list(data) + [0] * n
    for i in range(len(data)):
        c = rem[i]
        if c:
            for j in range(1, len(gen)):
                rem[i + j] ^= mul(gen[j], c)
    return rem[len(data):]

def codewords(text):
    b = text.encode()
    assert len(b) <= DATA_CW - 2, "too long for version 3-M"
    bits = "0100" + format(len(b), "08b") + "".join(format(c, "08b") for c in b)
    bits += "0" * min(4, DATA_CW * 8 - len(bits))
    bits += "0" * (-len(bits) % 8)
    data = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    k = 0
    while len(data) < DATA_CW:
        data.append((0xEC, 0x11)[k % 2]); k += 1
    return data + rs_ecc(data, ECC_CW)

def build(text):
    m = [[0] * SIZE for _ in range(SIZE)]
    fn = [[False] * SIZE for _ in range(SIZE)]
    def setf(r, c, v): m[r][c] = v; fn[r][c] = True
    # timing
    for i in range(SIZE):
        setf(6, i, int(i % 2 == 0)); setf(i, 6, int(i % 2 == 0))
    # finders + separators
    for (r0, c0) in [(3, 3), (3, SIZE - 4), (SIZE - 4, 3)]:
        for dr in range(-4, 5):
            for dc in range(-4, 5):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < SIZE and 0 <= c < SIZE:
                    d = max(abs(dr), abs(dc))
                    setf(r, c, int(d not in (2, 4)))
    # alignment at (22,22)
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            setf(22 + dr, 22 + dc, int(max(abs(dr), abs(dc)) != 1))
    # format info (level M=00, mask 0)
    data = (0 << 3) | 0
    rem = data
    for _ in range(10): rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    fbits = ((data << 10) | rem) ^ 0x5412
    bit = lambda i: (fbits >> i) & 1
    for i in range(6): setf(i, 8, bit(i))
    setf(7, 8, bit(6)); setf(8, 8, bit(7)); setf(8, 7, bit(8))
    for i in range(9, 15): setf(8, 14 - i, bit(i))
    for i in range(8): setf(8, SIZE - 1 - i, bit(i))
    for i in range(8, 15): setf(SIZE - 15 + i, 8, bit(i))
    setf(SIZE - 8, 8, 1)  # dark module
    # data
    cw = codewords(text)
    allbits = "".join(format(c, "08b") for c in cw)
    i = 0
    right = SIZE - 1
    while right >= 1:
        if right == 6: right = 5
        for vert in range(SIZE):
            for j in range(2):
                c = right - j
                upward = ((right + 1) & 2) == 0
                r = SIZE - 1 - vert if upward else vert
                if not fn[r][c]:
                    v = int(allbits[i]) if i < len(allbits) else 0
                    i += 1
                    m[r][c] = v ^ int((r + c) % 2 == 0)  # mask 0
        right -= 2
    return m

def svg(m, fg="#14201e"):
    q = 4; n = len(m) + 2 * q
    rects = "".join(f'<rect x="{c+q}" y="{r+q}" width="1.02" height="1.02"/>'
                    for r, row in enumerate(m) for c, v in enumerate(row) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
            f'<rect width="{n}" height="{n}" fill="#fff"/><g fill="{fg}">{rects}</g></svg>')

if __name__ == "__main__":
    open(sys.argv[2], "w").write(svg(build(sys.argv[1])))
