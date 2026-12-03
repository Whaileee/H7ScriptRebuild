"""Compare rebuilt class default objects (Default__X) against the shipped ones, as typed values.
Usage: python -I cdofix.py <shipped CookedPC> <rebuilt Build dir> <Src> <Pkg>[,<Pkg>...] [-v]"""
import os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h7types as H

CPF_CONFIG, CPF_GLOBALCONFIG, CPF_DEPRECATED = 0x4000, 0x40000, 0x20000000
SKIP = {'collisiontype', 'blockrigidbody'}  # re-derived by the engine from components on load

def diffs(ws, wr, pkg):
    out = collections.defaultdict(list)
    for key, (n, i) in sorted(ws.byfull.items()):
        if n != pkg or not key.startswith(pkg.lower() + '.default__') or key.count('.') != 1: continue
        if ws.pk[n].exports[i - 1]['outer'] != 0: continue
        cls = ws.pk[n].exports[i - 1]['name'][9:]; r = wr.find_cdo(pkg, cls)
        if not r: out[cls].append(('<missing CDO>', 0, None, None)); continue
        try: vs, vr = ws.decode_obj(n, i), wr.decode_obj(*r)
        except Exception as ex: print('   cannot decode', cls, ex.__class__.__name__); continue  # only Engine CoverLink so far
        owner = ws.cdo_owner(n, i)
        for k in sorted(set(vs) | set(vr)):
            if k[0].lower() in SKIP: continue
            pr = ws.find_prop(*owner, k[0])
            if pr:
                fl = ws.propinfo(*pr)['flags']
                if fl & (CPF_CONFIG | CPF_GLOBALCONFIG | CPF_DEPRECATED): continue  # loaded from ini / ignored on load
            a, b = vs.get(k), vr.get(k)
            if H.norm(a) != H.norm(b): out[cls].append((k[0], k[1], a, b))
    return out

if __name__ == '__main__':
    shipped, rebuilt, src, pkgs = sys.argv[1:5]; verbose = '-v' in sys.argv
    allp = sorted(glob.glob(os.path.join(shipped, '*.u')))
    ws = H.World(allp, src)
    # rebuilt world: rebuilt packages override shipped ones by name (types/imports resolve the same way)
    rb = {os.path.basename(p).lower(): p for p in glob.glob(os.path.join(rebuilt, '*.u'))}
    wr = H.World([rb.get(os.path.basename(p).lower(), p) for p in allp], src)
    total = 0
    for pkg in pkgs.split(','):
        d = diffs(ws, wr, pkg); n = sum(len(v) for v in d.values()); total += n
        print('== %s: %d classes, %d property differences' % (pkg, len(d), n))
        for cls, items in d.items():
            if verbose:
                for p, idx, a, b in items: print('   %-36s %-30s shipped=%s rebuilt=%s' % (cls, '%s[%d]' % (p, idx), str(a)[:70], str(b)[:70]))
    print('total differences:', total)
