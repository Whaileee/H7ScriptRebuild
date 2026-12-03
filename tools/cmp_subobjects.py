"""Compare subobject templates (Default__X.Name) between shipped and rebuilt packages, typed.
Usage: python -I cmp_subobjects.py <shipped CookedPC> <Build> <Src> <Pkg,...> [-v]"""
import os, re, sys, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h7types as H
from cdofix import CPF_CONFIG, CPF_GLOBALCONFIG, CPF_DEPRECATED, SKIP

def subs(w, pkg):
    k = w.pk[pkg]; out = {}
    for i in range(1, len(k.exports) + 1):
        o = k.exports[i - 1]['outer']
        if o > 0 and k.exports[o - 1]['outer'] == 0 and k.exports[o - 1]['name'].startswith('Default__'):
            out[(k.exports[o - 1]['name'][9:], k.exports[i - 1]['name'].lower())] = (pkg, i)
    return out

if __name__ == '__main__':
    shipped, rebuilt, src, pkgs = sys.argv[1:5]; v = '-v' in sys.argv
    allp = sorted(glob.glob(os.path.join(shipped, '*.u')))
    ws = H.World(allp, src); wr = H.World([os.path.join(rebuilt, os.path.basename(p)) if os.path.exists(os.path.join(rebuilt, os.path.basename(p))) else p for p in allp], src)
    for pkg in pkgs.split(','):
        a, b = subs(ws, pkg), subs(wr, pkg); n = 0; missing = [x for x in a if x not in b]; per = collections.Counter()
        for key, r in a.items():
            if key not in b: continue
            try: vs, vr = ws.decode_obj(*r), wr.decode_obj(*b[key])
            except Exception: per['<undecodable>'] += 1; continue
            own = ws.cdo_owner(*r)
            for k in sorted(set(vs) | set(vr)):
                if k[0].lower() in SKIP: continue
                pr = ws.find_prop(*own, k[0]) if own else None
                if pr and ws.propinfo(*pr)['flags'] & (CPF_CONFIG | CPF_GLOBALCONFIG | CPF_DEPRECATED): continue
                if H.norm(vs.get(k)) != H.norm(vr.get(k)):
                    n += 1; per[k[0]] += 1
                    if v: print('   %s.%s %s shipped=%s rebuilt=%s' % (key[0], key[1], k[0], str(vs.get(k))[:70], str(vr.get(k))[:70]))
        print('== %s: %d subobjects, %d missing in rebuilt, %d property differences' % (pkg, len(a), len(missing), n), dict(per.most_common(12)))
        if v and missing: print('   missing:', missing[:30])
