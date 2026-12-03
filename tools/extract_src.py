"""Extract original UnrealScript (ScriptText TextBuffers) from H7 cooked .u packages.
Usage: python -I extract_src.py <CookedPC dir> <out Src dir>"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import upk

src, out = sys.argv[1], sys.argv[2]
for fn in sorted(os.listdir(src)):
    if not fn.lower().endswith('.u'): continue
    pkg = fn[:-2]; k = upk.Pkg(os.path.join(src, fn)); n = 0; missing = []
    texts = {k.exports[j - 1]['outer']: j for j in range(1, len(k.exports) + 1) if k.exports[j - 1]['name'] == 'ScriptText' and k.obj(j)[1] == 'TextBuffer'}
    for i in range(1, len(k.exports) + 1):
        name, cls, outer = k.obj(i)
        if cls != 'Class' or outer != 0: continue
        j = texts.get(i)
        if not j: missing.append(name); continue
        e = k.exports[j - 1]; d = k.d[e['off']:e['off'] + e['size']]
        L = struct.unpack_from('<i', d, 20)[0]
        txt = d[24:24 + L - 1].decode('latin-1') if L > 0 else d[24:24 - 2 * L - 2].decode('utf-16le')
        p = os.path.join(out, pkg, 'Classes', name + '.uc'); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', encoding='utf-8' if L < 0 else 'latin-1', newline='').write(txt); n += 1
    print('%-28s %5d classes extracted, %d without ScriptText%s' % (pkg, n, len(missing), (': ' + ', '.join(missing[:8])) if missing else ''))
