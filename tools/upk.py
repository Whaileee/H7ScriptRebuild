"""Minimal reader for Heroes VII (7HMM, v868/lic4) cooked packages: LZO-decompress, names/imports/exports.
Usage: python -I upk.py <pkg.u> [<substring to list exports whose path contains it>]"""
import struct, sys

def lzo1x(src, n):
    out = bytearray(); ip = 0
    def ext(ip, base):
        z = 0
        while src[ip] == 0: z += 1; ip += 1
        return base + z * 255 + src[ip], ip + 1
    def lit(ip, k):
        out.extend(src[ip:ip + k]); return ip + k
    def cp(dist, k):
        p = len(out) - dist
        if p < 0: raise ValueError('lzo: bad distance')
        for _ in range(k): out.append(out[p]); p += 1
    state = 0
    if src[0] > 17:
        t = src[0] - 17; ip = lit(1, t); state = t if t < 4 else 4
    while True:
        t = src[ip]; ip += 1
        if t < 16:
            if state == 0:
                if t == 0: t, ip = ext(ip, 15)
                ip = lit(ip, t + 3); state = 4; continue
            if state < 4: cp(1 + (t >> 2) + (src[ip] << 2), 2)
            else: cp(1 + 0x800 + (t >> 2) + (src[ip] << 2), 3)
            ip += 1; nxt = t & 3
        elif t >= 64:
            d = 1 + ((t >> 2) & 7) + (src[ip] << 3); ip += 1; nxt = t & 3; cp(d, (t >> 5) + 1)
        elif t >= 32:
            k = (t & 31) + 2
            if k == 2: k, ip = ext(ip, 31 + 2)
            v = src[ip] | src[ip + 1] << 8; ip += 2; cp(1 + (v >> 2), k); nxt = v & 3
        else:
            k = (t & 7) + 2
            if k == 2: k, ip = ext(ip, 7 + 2)
            v = src[ip] | src[ip + 1] << 8; ip += 2
            d = ((t & 8) << 11) + (v >> 2)
            if d == 0: break  # end marker
            cp(d + 0x4000, k); nxt = v & 3
        ip = lit(ip, nxt); state = nxt
    if len(out) != n: raise ValueError('lzo: size %d != %d' % (len(out), n))
    return bytes(out)

class Pkg:
    def __init__(self, path):
        f = open(path, 'rb').read(); self.raw = f
        u = lambda o: struct.unpack_from('<i', f, o)[0]
        assert f[:4] == b'7HMM', f[:4]
        self.ver, self.lic = struct.unpack_from('<HH', f, 4)
        o = 12; L = u(o); o += 4 + L
        self.flags = u(o); o += 4
        nc, no, ec, eo, ic, io = struct.unpack_from('<6i', f, o); o += 24 + 4 + 12 + 4 + 16
        g = u(o); o += 4 + 12 * g + 8
        comp, nch = u(o), u(o + 4); o += 8
        if comp:
            buf = bytearray(f)  # header stays in place; chunks fill the uncompressed image
            for i in range(nch):
                uo, us, co, cs = struct.unpack_from('<4i', f, o + 16 * i)
                tag, bs, csum, usum = struct.unpack_from('<4i', f, co); p = co + 16; blocks = []
                while sum(b[1] for b in blocks) < usum:
                    blocks.append(struct.unpack_from('<2i', f, p)); p += 8
                data = b''.join(lzo1x(f[p + sum(x[0] for x in blocks[:j]):], blocks[j][1]) for j in range(len(blocks)))
                if len(buf) < uo + us: buf.extend(b'\0' * (uo + us - len(buf)))
                buf[uo:uo + us] = data
            f = bytes(buf)
        self.d = f
        p = no; self.names = []
        for _ in range(nc):
            L = struct.unpack_from('<i', f, p)[0]; p += 4
            s = f[p:p + L - 1].decode('latin-1') if L > 0 else f[p:p - 2 * L - 2].decode('utf-16le')
            p += L if L > 0 else -2 * L; p += 8; self.names.append(s)
        p = io; self.imports = []
        for _ in range(ic):
            cp_, _, cn, _, outer, on, num = struct.unpack_from('<iiiiiii', f, p); p += 28
            self.imports.append((self.names[cn], outer, self.nm(on, num)))
        p = eo; self.exports = []
        for _ in range(ec):
            ci, si, oi, on, num, ai = struct.unpack_from('<6i', f, p); p += 24
            ofl = struct.unpack_from('<Q', f, p)[0]; p += 8
            ss, so, efl, nno = struct.unpack_from('<4i', f, p); p += 16 + 4 * nno + 16 + 4
            self.exports.append(dict(cls=ci, sup=si, outer=oi, name=self.nm(on, num), size=ss, off=so, flags=ofl, arch=ai))
    def nm(self, i, num): return self.names[i] + ('_%d' % (num - 1) if num else '')
    def obj(self, i):  # (name, classname, outer)
        if i > 0: e = self.exports[i - 1]; return e['name'], self.obj(e['cls'])[0] if e['cls'] else 'Class', e['outer']
        if i < 0: c, o, n = self.imports[-i - 1]; return n, c, o
        return 'None', '', 0
    def path(self, i):
        n, _, o = self.obj(i); return (self.path(o) + '.' if o else '') + n

if __name__ == '__main__':
    k = Pkg(sys.argv[1])
    print('ver', k.ver, 'lic', k.lic, 'names', len(k.names), 'imports', len(k.imports), 'exports', len(k.exports))
    if len(sys.argv) > 2:
        for i in range(1, len(k.exports) + 1):
            pth = k.path(i)
            if sys.argv[2] in pth: print(i, k.obj(i)[1], pth, k.exports[i - 1]['size'])
