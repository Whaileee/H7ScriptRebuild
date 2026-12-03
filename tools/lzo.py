"""LZO1X compressor (pure Python, greedy, single hash probe) producing streams any LZO1X decompressor accepts.
Heroes VII stores package blocks as LZO1X (CompressionFlags=2). Decoder: upk.lzo1x.
Usage: python -I lzo.py   (round-trip self-test)"""
M2_MAX_LEN, M2_MAX_OFFSET, M3_MAX_OFFSET, M4_MAX_OFFSET = 8, 0x0800, 0x4000, 0xbfff


def _ext(out, x):  # length extension: zero bytes count 255 each, then the remainder (>0)
    while x > 255: out.append(0); x -= 255
    out.append(x)


def _literals(out, src, a, b):
    t = b - a
    if not t: return
    if not out and t <= 238: out.append(17 + t)        # stream start: one-byte literal header
    elif t <= 3: out[-2] |= t                          # up to 3 literals ride in the previous match's spare bits
    elif t <= 18: out.append(t - 3)
    else: out.append(0); _ext(out, t - 18)
    out += src[a:b]


def _match(out, m, d):
    if m <= M2_MAX_LEN and d <= M2_MAX_OFFSET:
        d -= 1; out.append(((m - 1) << 5) | ((d & 7) << 2)); out.append(d >> 3)
        return
    if d <= M3_MAX_OFFSET:
        d -= 1
        if m <= 33: out.append(32 | (m - 2))
        else: out.append(32); _ext(out, m - 33)
    else:
        d -= 0x4000
        if m <= 9: out.append(16 | ((d >> 11) & 8) | (m - 2))
        else: out.append(16 | ((d >> 11) & 8)); _ext(out, m - 9)
    out.append((d << 2) & 0xff); out.append((d >> 6) & 0xff)


def compress(src):
    src = bytes(src); n = len(src); out = bytearray(); table = {}; ip = lit = 0; end = n - 3
    while ip <= end:
        key = src[ip] | src[ip + 1] << 8 | src[ip + 2] << 16
        cand = table.get(key); table[key] = ip
        if cand is None or ip - cand > M4_MAX_OFFSET: ip += 1; continue
        m = 3
        while ip + m + 32 <= n and src[cand + m:cand + m + 32] == src[ip + m:ip + m + 32]: m += 32
        while ip + m < n and src[cand + m] == src[ip + m]: m += 1
        _literals(out, src, lit, ip); _match(out, m, ip - cand)
        ip += m; lit = ip
    _literals(out, src, lit, n)
    out += b'\x11\x00\x00'  # end of stream (M4 with distance 0x4000)
    return bytes(out)


if __name__ == '__main__':
    import os, random, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from upk import lzo1x
    rnd = random.Random(7)
    cases = [b'a', b'abc', b'abcd' * 3, bytes(300), bytes(range(256)) * 600, os.urandom(5000),
             b''.join(rnd.choice([b'Mesh_0', b'ParticleSystem', b'\0\0\0\0', bytes([rnd.randrange(256)])]) for _ in range(40000)),
             (b'x' * 70000) + os.urandom(20) + (b'y' * 20000) + b'x' * 50000]
    cases += [bytes(rnd.randrange(4) for _ in range(rnd.randrange(1, 3000))) for _ in range(200)]
    for c in cases:
        z = compress(c); assert lzo1x(z, len(c)) == c, 'round-trip failed (%d bytes)' % len(c)
    print('lzo self-test ok: %d cases' % len(cases))
