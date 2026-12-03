"""Turn compiled (uncooked) script packages into the shipped "cooked" form: package flags and CookedContentVersion
copied from the shipped package of the same name, body LZO-compressed in chunks exactly like the shipped files.
This is NOT a full cooker (nothing is stripped or re-serialized): object data stays byte-identical.

Layout (7HMM v868): the summary stays uncompressed; [NameOffset, EOF) of the uncompressed file is split at export
boundaries into chunks of <= 1 MiB (the header tables form the first chunk); each chunk = 16-byte header
('7HMM' tag, block size 0x20000, compressed total, uncompressed total), block size table, LZO1X blocks of 128 KiB.
Offsets inside the package keep referring to the uncompressed layout, so no table is rewritten.
Usage: python -I cook.py <Build dir> <shipped dir> <out dir>"""
import glob, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lzo, upk

PKG_COOKED, PKG_STORE_COMPRESSED, COMPRESS_LZO = 0x8, 0x02000000, 2
# PKG_Cooked is NOT copied: with it the engine reads immutablewhencooked structs (AimComponent, PolyReference, ... 31
# types) as raw binary, but `make` saved them as tagged properties -> "Bad name index" at startup. Setting it would need
# those values re-serialized, i.e. a real cooker.
CHUNK_MAX, BLOCK = 0x100000, 0x20000
TAG = 0x4D4D4837  # '7HMM': H7 uses its package magic as the chunk tag


def summary(f):
    """Offsets of the summary fields this tool rewrites."""
    u = lambda o: struct.unpack_from('<i', f, o)[0]
    assert f[:4] == b'7HMM', 'not a Heroes VII package'
    r = {}; o = 12; o += 4 + u(o)                      # FolderName
    r['flags'] = o; o += 4
    r['names'] = u(o + 4); o += 24 + 4 + 12 + 4 + 16  # name/export/import tables, depends, guids, thumbnails, Guid
    o += 4 + 12 * u(o)                                 # generations
    r['cookver'] = o + 4; o += 8                       # EngineVersion, CookedContentVersion
    r['comp'] = o; r['nchunks'] = u(o + 4); r['after'] = o + 8 + 16 * u(o + 4)
    return r


def chunks(k, start, end, header_end):
    """[start, end) split at export boundaries (and the header end) into pieces of at most CHUNK_MAX bytes."""
    cuts = sorted({e['off'] for e in k.exports if e['size'] > 0 and start < e['off'] < end} | {header_end, end})
    out = []; a = b = start
    for c in cuts:
        if c - a > CHUNK_MAX and b > a: out.append((a, b)); a = b
        b = c
    out.append((a, end)); return out


def compress_chunk(data):
    blocks = [lzo.compress(data[i:i + BLOCK]) for i in range(0, len(data), BLOCK)]
    sizes = [min(BLOCK, len(data) - i) for i in range(0, len(data), BLOCK)]
    head = struct.pack('<Ii2i', TAG, BLOCK, sum(map(len, blocks)), len(data))
    head += b''.join(struct.pack('<2i', len(z), n) for z, n in zip(blocks, sizes))
    return head + b''.join(blocks)


def cook(src, shipped, dst):
    f = open(src, 'rb').read(); s = open(shipped, 'rb').read(); a, b = summary(f), summary(s)
    if a['nchunks']: raise ValueError('%s is already compressed' % src)
    flags = struct.unpack_from('<I', s, b['flags'])[0] & ~PKG_COOKED; cookver = struct.unpack_from('<i', s, b['cookver'])[0]
    hdr = bytearray(f[:a['comp']]); struct.pack_into('<I', hdr, a['flags'], flags); struct.pack_into('<i', hdr, a['cookver'], cookver)
    tail = f[a['after']:a['names']]                    # PackageSource, AdditionalPackagesToCook, TextureAllocations
    if not flags & PKG_STORE_COMPRESSED:                # shipped uncompressed (OnlineSubsystemPC/Steamworks): flags only
        out = bytes(hdr) + struct.pack('<2i', 0, 0) + f[a['after']:]
    else:
        parts = chunks(upk.Pkg(src), a['names'], len(f), struct.unpack_from('<i', f, 8)[0])  # [8] = TotalHeaderSize
        bodies = [compress_chunk(f[x:y]) for x, y in parts]
        base = len(hdr) + 8 + 16 * len(parts) + len(tail); table = b''; co = base
        for (x, y), body in zip(parts, bodies):
            table += struct.pack('<4i', x, y - x, co, len(body)); co += len(body)
        out = bytes(hdr) + struct.pack('<2i', COMPRESS_LZO, len(parts)) + table + tail + b''.join(bodies)
    open(dst, 'wb').write(out)
    # self-check: the reader must rebuild the original uncompressed body exactly
    k2 = upk.Pkg(dst)
    if k2.d[a['names']:len(f)] != f[a['names']:]: os.remove(dst); raise ValueError('round-trip mismatch in ' + dst)
    return flags, len(f), len(out)


if __name__ == '__main__':
    if len(sys.argv) != 4: sys.exit(__doc__)
    build, ship, out = sys.argv[1:]
    os.makedirs(out, exist_ok=True); files = sorted(glob.glob(os.path.join(build, '*.u')))
    if not files: sys.exit('no .u files in ' + build)
    for p in files:
        n = os.path.basename(p); sp = os.path.join(ship, n)
        if not os.path.exists(sp): sys.exit('no shipped package for ' + n)
        fl, u, c = cook(p, sp, os.path.join(out, n))
        print('%-28s flags=%08x %10d -> %10d bytes%s' % (n, fl, u, c, '' if fl & PKG_STORE_COMPRESSED else '  (uncompressed, like shipped)'))
