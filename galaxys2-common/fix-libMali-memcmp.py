#!/usr/bin/env python3
#
# Fixes an out-of-bounds read in libMali.so (r3p2): bs_lookup_uniform_location
# compares a uniform name it looks up with each stored symbol name using
# memcmp() over the length of the looked-up name, and only afterwards checks
# that the stored name ends there. A shorter stored name at the end of a
# mapped page is read past its end: SurfaceFlinger crashed with SIGSEGV in
# glGetUniformLocation while it primed its shader cache. Both such memcmp()
# calls (plain and struct-member symbols) now run only when the stored name
# has the looked-up length; the match result is the same.
#
# Usage: fix-libMali-memcmp.py <original libMali.so> <output>
#   original sha1 43d11a1265fb59bed0e2ce8ff9285049586b6901
#   output   sha1 5c2391a536a9ef2ceb9b11e4c2fa1cc635bf4ac8
import struct, sys
src, dst = sys.argv[1], sys.argv[2]
d = bytearray(open(src, "rb").read())
MEMCMP = 0xb5ec
def br(cond, addr, target, link=False):
    off = ((target - (addr + 8)) >> 2) & 0xffffff
    return (cond << 28) | ((0xB if link else 0xA) << 24) | off
AL, EQ, NE = 0xE, 0x0, 0x1
def site(start, nomatch, match, eq_regs):
    # eq_regs: the two register loads the original code leaves for the match path
    words = [
        0xe59d2014,                      # ldr   r2, [sp, #0x14]   requested length
        0xe1570002,                      # cmp   r7, r2            strlen(stored) == length?
        None,                            # bne   nomatch
        0xe59d0018,                      # ldr   r0, [sp, #0x18]   requested name
        0xe1a01005,                      # mov   r1, r5            stored name
        None,                            # bl    memcmp
        0xe3500000,                      # cmp   r0, #0
        eq_regs[0], eq_regs[1],          # as the original match path
        None,                            # beq   match
    ]
    a = start
    for i, w in enumerate(words):
        addr = start + 4 * i
        if i == 2: w = br(NE, addr, nomatch)
        if i == 5: w = br(AL, addr, MEMCMP, link=True)
        if i == 9: w = br(EQ, addr, match)
        d[addr:addr + 4] = struct.pack("<I", w)
# expected original bytes guard
assert struct.unpack_from("<I", d, 0x68878)[0] == 0xebfe8b5b
assert struct.unpack_from("<I", d, 0x6896c)[0] == 0xebfe8b1e
site(0x6886c, 0x68894, 0x689cc, (0x059de014, 0x03a03000))  # ldreq lr,[sp,#0x14]; moveq r3,#0
site(0x68960, 0x68988, 0x689d8, (0x059d1014, 0x03a02000))  # ldreq r1,[sp,#0x14]; moveq r2,#0
open(dst, "wb").write(d)
