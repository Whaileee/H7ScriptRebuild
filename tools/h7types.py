"""Typed decoding of H7 (7HMM v868/lic4) default objects, using the property/struct/enum objects in the packages.
World(paths): loads packages; decode_cdo(pkgname, classname) -> {(prop, index): value}; text(value) for defaultproperties.
Values: int/float/bool/str ('S', s) / name ('N', s) / enum ('E', s) / object ('O', fullpath or None) /
struct ('T', structpath, {field: value}) / array ('A', [values])."""
import os, re, struct, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import upk

CPF_NET = 0x20
OBJ_TYPES = ('ObjectProperty', 'ComponentProperty', 'ClassProperty', 'InterfaceProperty')

class World:
    def __init__(self, paths, src=None):
        self.pk = {}; self.byfull = {}; self.fields = {}
        for p in paths:
            n = os.path.splitext(os.path.basename(p))[0]; k = upk.Pkg(p); self.pk[n] = k
            for i in range(1, len(k.exports) + 1):
                self.byfull[(n + '.' + k.path(i)).lower()] = (n, i)
        self.immutable = set()
        if src:  # immutable / immutablewhencooked structs are serialized as raw binary in cooked packages
            for f in glob.glob(os.path.join(src, '*', 'Classes', '*.uc')):
                for m in re.finditer(r'^\s*struct\s+((?:\w+\s+)*?)(\w+)\s*(?:extends\s+[\w.]+\s*)?\{', open(f, encoding='latin-1').read(), re.M):
                    if re.search(r'\bimmutable(whencooked)?\b', m.group(1), re.I): self.immutable.add(m.group(2).lower())

    # --- object helpers -------------------------------------------------------------------------------------
    def full(self, n, i):
        k = self.pk[n]
        if i > 0: return n + '.' + k.path(i)
        if i < 0: return k.path(i)
        return None
    def resolve(self, n, i):  # (pkg, export) for an index that may be an import into another loaded package
        if i > 0: return n, i
        return self.byfull.get((self.full(n, i) or '').lower())
    def data(self, n, i):
        k = self.pk[n]; e = k.exports[i - 1]; return k.d[e['off']:e['off'] + e['size']]
    def cls(self, n, i): return self.pk[n].obj(i)[1]
    def i32(self, d, o): return struct.unpack_from('<i', d, o)[0]

    # --- type info -----------------------------------------------------------------------------------------
    def propinfo(self, n, i):
        d = self.data(n, i); c = self.cls(n, i); dim = self.i32(d, 16); fl = struct.unpack_from('<Q', d, 20)[0]
        o = 40 + (2 if fl & CPF_NET else 0); ref = lambda j: self.resolve(n, self.i32(d, o + 4 * j)) if len(d) >= o + 4 * (j + 1) else None
        info = {'type': c, 'dim': dim, 'flags': fl, 'name': self.pk[n].obj(i)[0], 'pkg': n}
        if c in ('StructProperty', 'ArrayProperty', 'ByteProperty', 'ObjectProperty', 'ComponentProperty', 'ClassProperty', 'InterfaceProperty'):
            info['ref'] = ref(0)
        return info
    def children(self, n, i):  # ordered properties of a struct/class (own only)
        if (n, i) in self.fields: return self.fields[(n, i)]
        d = self.data(n, i); out = []; j = self.i32(d, 16 if self.cls(n, i) == 'Class' else 24)  # classes carry no tagged-props None
        while j:
            r = self.resolve(n, j)
            if not r: break
            out.append(r); dj = self.data(*r); j = self.i32(dj, 12); n2 = r[0]
            if n2 != n: break  # should not happen
        self.fields[(n, i)] = out; return out
    def super_of(self, n, i):
        k = self.pk[n]; s = k.exports[i - 1]['sup'] if self.cls(n, i) == 'Class' else self.i32(self.data(n, i), 16)
        return self.resolve(n, s) if s else None
    def find_prop(self, n, i, name):
        while (n, i) != (None, None):
            for r in self.children(n, i):
                if self.pk[r[0]].obj(r[1])[0].lower() == name.lower(): return r
            s = self.super_of(n, i)
            if not s: return None
            n, i = s
    def all_fields(self, n, i):  # binary order of an immutable struct: its own fields, then the parent struct's
        s = self.super_of(n, i)  # (e.g. Plane extends Vector is saved as W, X, Y, Z)
        return [r for r in self.children(n, i) if self.cls(*r).endswith('Property')] + (self.all_fields(*s) if s else [])
    def enumval(self, eref, name):
        # values past the last real entry are saved as the name None; in the sources that is the enum's _MAX entry
        if name == 'None' and eref: return ('E', self.enum_names(*eref)[-1])
        return ('E', name)
    def enum_names(self, n, i):
        d = self.data(n, i); c = self.i32(d, 16); k = self.pk[n]
        return [k.nm(*struct.unpack_from('<ii', d, 20 + 8 * j)) for j in range(c)]

    # --- decoding ------------------------------------------------------------------------------------------
    def fname(self, n, d, o): return self.pk[n].nm(*struct.unpack_from('<ii', d, o))
    def obj(self, n, d, o):
        i = self.i32(d, o); return ('O', self.full(n, i), self.pk[n].obj(i)[1]) if i else ('O', None, None)
    def fstring(self, d, o):
        L = self.i32(d, o)
        if L >= 0: return d[o + 4:o + 4 + max(L - 1, 0)].decode('latin-1'), o + 4 + L
        return d[o + 4:o + 4 - 2 * L - 2].decode('utf-16le'), o + 4 - 2 * L

    def item(self, n, pi, d, o):
        """Untagged value (array element / immutable struct field)."""
        t = pi['type']
        if t == 'IntProperty': return self.i32(d, o), o + 4
        if t == 'FloatProperty': return struct.unpack_from('<f', d, o)[0], o + 4
        if t == 'BoolProperty': return bool(d[o]), o + 1
        if t == 'ByteProperty':
            if pi.get('ref'): return self.enumval(pi['ref'], self.fname(n, d, o)), o + 8  # enum bytes are stored as FNames (v868)
            return d[o], o + 1
        if t == 'NameProperty': return ('N', self.fname(n, d, o)), o + 8
        if t == 'StrProperty': s, o = self.fstring(d, o); return ('S', s), o
        if t in OBJ_TYPES: return self.obj(n, d, o), o + 4
        if t == 'DelegateProperty': return ('D', self.full(n, self.i32(d, o)), self.fname(n, d, o + 4)), o + 12
        if t == 'StructProperty': return self.structval(n, pi['ref'], d, o)
        if t == 'ArrayProperty':
            c = self.i32(d, o); o += 4; inner = self.propinfo(*pi['ref']); out = []
            for _ in range(c):
                v, o = self.item(n, inner, d, o); out.append(v)
            return ('A', out), o
        raise ValueError('unsupported item type ' + t)

    def structval(self, n, sref, d, o):
        sn, si = sref; sname = self.pk[sn].obj(si)[0]; path = self.full(sn, si)
        if sname.lower() in self.immutable:
            vals = {}
            for r in self.all_fields(sn, si):
                pi = self.propinfo(*r)
                for j in range(pi['dim']):
                    v, o = self.item(n, pi, d, o); vals[(pi['name'], j)] = v
            return ('T', path, vals), o
        vals, o = self.tagged(n, sref, d, o); return ('T', path, vals), o

    def tagged(self, n, owner, d, o):
        vals = {}
        while True:
            name = self.fname(n, d, o); o += 8
            if name == 'None': return vals, o
            typ = self.fname(n, d, o); o += 8; size, idx = struct.unpack_from('<ii', d, o); o += 8
            if typ == 'StructProperty': o += 8
            elif typ == 'ByteProperty': enum = self.fname(n, d, o); o += 8
            if typ == 'BoolProperty': vals[(name, idx)] = bool(d[o]); o += 1; continue
            end = o + size; pr = self.find_prop(*owner, name) if owner else None
            if pr is None: vals[(name, idx)] = ('?', typ, d[o:end].hex()); o = end; continue
            pi = self.propinfo(*pr)
            if typ == 'ByteProperty' and size == 8: v = self.enumval(pi.get('ref'), self.fname(n, d, o))
            else:
                try: v, _ = self.item(n, pi, d, o)
                except Exception as ex: v = ('?', typ, str(ex))
            vals[(name, idx)] = v; o = end

    def cdo_owner(self, n, i):  # class of a default object / subobject template
        k = self.pk[n]; return self.resolve(n, k.exports[i - 1]['cls'])

    def decode_obj(self, n, i):
        d = self.data(n, i); own = self.cdo_owner(n, i)
        # plain object: NetIndex first (4); component template: TemplateOwnerClass + TemplateName first (16);
        # dominant light components carry 4 more native bytes (20)
        best = None
        for start in (4, 16, 20):
            try: v, o = self.tagged(n, own, d, start)
            except Exception: continue
            if not any(isinstance(x, tuple) and x[0] == '?' for x in v.values()): return v
            best = best or v
        if best is None: raise ValueError('cannot decode ' + self.full(n, i))
        return best

    def find_cdo(self, pkg, cls):
        return self.byfull.get(('%s.Default__%s' % (pkg, cls)).lower())

# --- text output ------------------------------------------------------------------------------------------
def objtext(w, path, owner_path, cls=None):
    if path is None: return 'none'
    if owner_path and path.lower().startswith(owner_path.lower() + '.'):
        return path[len(owner_path) + 1:].split('.')[-1]  # own subobject: bare name (keep _0: H7 templates really are named Mesh_0 etc.)
    r = w.byfull.get(path.lower()); c = w.cls(*r) if r else cls or 'Object'  # imports carry their class name
    return "%s'%s'" % (c, path)

def text(w, v, owner_path):
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, int): return str(v)
    if isinstance(v, float): return ('%.9g' % v) if v == v else '0'
    tag = v[0]
    if tag == 'S': return '"%s"' % v[1].replace('\\', '\\\\').replace('"', '\\"')
    if tag == 'N': return '"%s"' % v[1] if re.search(r'[^\w]', v[1]) else v[1]
    if tag == 'E': return '255' if v[1] == 'None' else v[1]  # out-of-range enum values are saved as name None
    if tag == 'O': return objtext(w, v[1], owner_path, v[2] if len(v) > 2 else None)
    if tag == 'T':
        parts = []
        for (f, j), x in v[2].items():
            parts.append('%s%s=%s' % (f, '[%d]' % j if j else '', text(w, x, owner_path)))
        return '(' + ','.join(parts) + ')'
    if tag == 'A': return '(' + ','.join(text(w, x, owner_path) for x in v[1]) + ')'
    if tag == 'D': return 'none'
    raise ValueError('cannot write %r' % (v,))

def norm(v):
    """Comparable form: round floats, ignore object class names."""
    if isinstance(v, float): return round(v, 4)
    if isinstance(v, tuple):
        if v[0] == 'O': return ('O', v[1].lower() if v[1] else None)  # class name not compared
        if v[0] == 'T': return ('T', v[1].lower(), {k: norm(x) for k, x in v[2].items()})
        if v[0] == 'A': return ('A', [norm(x) for x in v[1]])
    if isinstance(v, dict): return {k: norm(x) for k, x in v.items()}
    return v
