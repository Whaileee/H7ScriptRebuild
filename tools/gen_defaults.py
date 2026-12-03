"""Write the defaultproperties block of every class from the shipped packages' default objects.
The shipped ScriptText has no defaultproperties. The values are still in each class's default object (Default__X:
tagged properties, saved as differences from the parent class) and in its subobject templates (Default__X.Name,
saved as differences from their archetype), so the block is regenerated from them. Nothing comes from other sources.
Usage: python -I gen_defaults.py <shipped CookedPC> <Src root>"""
import collections, glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h7types as H

# config / localized values come from .ini / .int files: the compiler refuses them in defaultproperties
NOT_WRITTEN = 0x4000 | 0x8000 | 0x40000 | 0x20000000  # CPF_Config, CPF_Localized, CPF_GlobalConfig, CPF_Deprecated


def not_written(w, owner, prop):
    r = w.find_prop(*owner, prop) if owner else None
    return bool(r and w.propinfo(*r)['flags'] & NOT_WRITTEN)


def clean(w, v):
    """Drop struct fields that cannot be written (a localized field makes the compiler drop the rest of the struct)."""
    if not isinstance(v, tuple): return v
    if v[0] == 'A': return ('A', [clean(w, x) for x in v[1]])
    if v[0] == 'T':
        s = w.byfull.get(v[1].lower())
        return ('T', v[1], {k: clean(w, x) for k, x in v[2].items() if not (s and not_written(w, s, k[0]))})
    return v


def value(w, v, owner_path):
    if isinstance(v, tuple) and v[0] == 'D':  # delegate: the function name it is bound to
        return v[2] if v[2] and v[2] != 'None' else 'none'
    return H.text(w, clean(w, v), owner_path)


def prop_lines(w, n, i, owner_path, ind, bad, skip):
    owner = w.cdo_owner(n, i); out = []
    for (p, idx), v in w.decode_obj(n, i).items():
        if not_written(w, owner, p): continue
        if isinstance(v, tuple) and v[0] == 'O' and (v[1] or '').lower() in skip: continue
        if isinstance(v, tuple) and v[0] == '?':
            out.append('%s// %s: shipped value could not be decoded' % (ind, p)); bad.append((owner_path, p)); continue
        if isinstance(v, tuple) and v[0] == 'A':  # arrays are stored whole: clear the inherited one first
            out.append('%s%s.Empty' % (ind, p))
            out += ['%s%s(%d)=%s' % (ind, p, j, value(w, x, owner_path)) for j, x in enumerate(v[1])]
        else:
            out.append('%s%s%s=%s' % (ind, p, '(%d)' % idx if idx else '', value(w, v, owner_path)))
    return out


def sub_block(w, n, i, kids, owner_path, ind, bad, skip):
    k = w.pk[n]; e = k.exports[i - 1]; name = e['name']; cls = w.cls(n, i)
    arch = (w.full(n, e['arch']) or '').split('.')
    # override of a template inherited from the parent class (same name) -> no class=
    inherited = len(arch) >= 3 and arch[-2].startswith('Default__') and arch[-1].lower() == name.lower()
    if inherited and len(ind) > 4:
        # nested copy of a parent's template (e.g. SkeletalMeshComponent0.AnimNodeSeq0): the compiler does not accept
        # an override without Class= here and instances the copy by itself, so neither it nor references to it are written
        skip.add(w.full(n, i).lower()); return []
    body = []
    for j in kids.get(i, ()): body += sub_block(w, n, j, kids, owner_path, ind + '    ', bad, skip)
    body += prop_lines(w, n, i, owner_path, ind + '    ', bad, skip)
    return ['%sBegin Object %sName=%s' % (ind, '' if inherited else 'Class=%s ' % cls, name)] + body + [ind + 'End Object']


def ordered(subs):
    """Template blocks with every block after the sibling templates it references (the compiler needs them defined first).
    An empty override of an inherited template is kept only when another block references it: without it such a
    reference compiles to none, and an unneeded one makes the compiler re-point the template's own references."""
    refs = lambda L: {r.lower() for r in re.findall(r'=(\w+)\s*$', '\n'.join(L[1:-1]), re.M)}
    empty = lambda L: len(L) == 2 and 'Class=' not in L[0]
    used = set().union(*[refs(L) for _, L in subs if L and not empty(L)])
    subs = [(n, L) for n, L in subs if L and (not empty(L) or n.lower() in used)]
    names = {n.lower(): (n, L) for n, L in subs}; done = []; seen = set()
    def visit(key):
        if key in seen: return
        seen.add(key); n, L = names[key]
        for ref in refs(L):
            if ref in names: visit(ref)
        done.extend(L)
    for n, L in subs: visit(n.lower())
    return done


def generate(w, pkg, bad):
    k = w.pk[pkg]; kids = collections.defaultdict(list); blocks = {}
    for j in range(1, len(k.exports) + 1):
        o = k.exports[j - 1]['outer']
        if o: kids[o].append(j)
    for i in range(1, len(k.exports) + 1):
        e = k.exports[i - 1]
        if e['outer'] or w.cls(pkg, i) != 'Class': continue
        c = w.find_cdo(pkg, e['name'])
        if not c: continue
        owner_path = w.full(*c); body = []; skip = set()
        subs = [(k.exports[j - 1]['name'], sub_block(w, pkg, j, kids, owner_path, '    ', bad, skip)) for j in kids.get(c[1], ())]
        body += ordered(subs)
        body += prop_lines(w, pkg, c[1], owner_path, '    ', bad, skip)
        if body: blocks[e['name']] = body  # an empty block adds nothing (and is a syntax error in a few classes)
    return blocks


def write(path, body):
    raw = open(path, 'rb').read(); enc = 'utf-8' if raw[:3] == b'\xef\xbb\xbf' else 'latin-1'
    t = raw.decode(enc); nl = '\r\n' if '\r\n' in t else '\n'
    t = t.rstrip() + nl + nl + nl.join(['defaultproperties', '{'] + body + ['}']) + nl
    try: data = t.encode(enc)
    except UnicodeEncodeError: data = b'\xef\xbb\xbf' + t.encode('utf-8')  # a default string outside Latin-1
    open(path, 'wb').write(data)


if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    cooked, src = sys.argv[1:]
    w = H.World(sorted(glob.glob(os.path.join(cooked, '*.u'))), src); bad = []
    for pkg in sorted(w.pk):
        blocks = generate(w, pkg, bad); n = 0
        for cls, body in blocks.items():
            p = os.path.join(src, pkg, 'Classes', cls + '.uc')
            if not os.path.exists(p): sys.exit('no source file for %s.%s' % (pkg, cls))
            write(p, body); n += 1
        print('%-28s %5d classes, %6d lines' % (pkg, n, sum(map(len, blocks.values()))))
    for o, p in bad: print('   undecodable:', o, p)
    print('%d undecodable values' % len(bad))
