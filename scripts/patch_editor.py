"""Create MMH7Editor-make.exe: a patched COPY of the official Heroes VII editor that can compile all script packages
with `make` while the shipped script packages are moved away. The original exe is never modified.
Usage: python -I patch_editor.py <GameDir>"""
import hashlib, os, sys

ORIGINAL_SHA256 = '2e4306d48d65157f12fe314616afd486cedf67409d8b53cf580ab5a49783b1c7'  # MMH7Editor-Win64-Shipping.exe v2.2.1 (CL 40632)
PATCHED_SHA256 = '5769480e8c37b6d91fc29fe2bfff9c11ab52c4e8b8d1357066cd4bb1b705023a'
# (file offset, original bytes, new bytes, why)
PATCHES = [
    (0x0117ad48, '74', 'eb', 'je -> jmp: "Missing shipping script package" is no longer fatal'),
    (0x0117adca, '7506', '6690', 'jne -> nop: do not force-load the shipped script packages before compiling'),
    (0x0117ae44, '0f853e120000', '660f1f440000', 'jne -> nop: skip "Could not load existing package file"'),
    (0x001e8424, '4c8bc7488d', 'e948020000', 'jmp over the async preload of a package that no longer exists'),
]

def main(game):
    d = os.path.join(game, 'Binaries', 'Win64'); src = os.path.join(d, 'MMH7Editor-Win64-Shipping.exe'); dst = os.path.join(d, 'MMH7Editor-make.exe')
    data = bytearray(open(src, 'rb').read())
    if hashlib.sha256(data).hexdigest() != ORIGINAL_SHA256:
        sys.exit('unexpected editor build (sha256 mismatch): %s\nThe patches are only verified for game v2.2.1.' % src)
    for off, old, new, why in PATCHES:
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        assert data[off:off + len(old)] == old, 'bytes at 0x%x differ' % off
        data[off:off + len(old)] = new; print('patched 0x%08x: %s' % (off, why))
    assert hashlib.sha256(data).hexdigest() == PATCHED_SHA256
    open(dst, 'wb').write(data)
    cfg = src + '.config'
    if os.path.exists(cfg): open(dst + '.config', 'wb').write(open(cfg, 'rb').read())  # .NET config the editor loads by exe name
    print('written', dst)

if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
