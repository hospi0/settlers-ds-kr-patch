# -*- coding: utf-8 -*-
"""세틀러 DS LBM(IFF PBM 256색) 풀기·싸기 — decode(b) → (w,h,pal[768],pix bytes, chunks) · encode(...)"""
import struct
def chunks(b):
    assert b[:4] == b'FORM' and b[8:12] == b'PBM '; p = 12; out = []
    while p + 8 <= len(b):
        t = b[p:p + 4]; n = struct.unpack('>I', b[p + 4:p + 8])[0]; out.append((t, b[p + 8:p + 8 + n])); p += 8 + n + (n & 1)
    return out
def unpack(d, size):
    o = bytearray(); i = 0
    while len(o) < size:
        c = d[i]; i += 1
        if c < 128: o += d[i:i + c + 1]; i += c + 1
        elif c > 128: o += bytes([d[i]]) * (257 - c); i += 1
    return bytes(o[:size])
def decode(b):
    C = dict(chunks(b)); w, h, x, y, planes, mask, comp = struct.unpack('>HHhhBBB', C[b'BMHD'][:11])
    pix = unpack(C[b'BODY'], w * h) if comp else C[b'BODY'][:w * h]; return w, h, C[b'CMAP'], pix, chunks(b), comp
def pack_row(r):
    o = bytearray(); i = 0; n = len(r)
    while i < n:
        j = i
        while j + 1 < n and r[j + 1] == r[i] and j - i < 127: j += 1
        if j - i >= 2: o += bytes([257 - (j - i + 1), r[i]]); i = j + 1; continue
        k = i
        while k < n and k - i < 128 and not (k + 2 < n and r[k] == r[k + 1] == r[k + 2]): k += 1
        o += bytes([k - i - 1]) + r[i:k]; i = k
    return bytes(o)
def encode(orig, pix):
    w, h, pal, _, ch, comp = decode(orig); body = b''.join(pack_row(pix[y * w:(y + 1) * w]) for y in range(h)) if comp else pix
    out = b''
    for t, d in ch:
        if t == b'BODY': d = body
        out += t + struct.pack('>I', len(d)) + d + (b'\0' if len(d) & 1 else b'')
    out = b'PBM ' + out; return b'FORM' + struct.pack('>I', len(out)) + out
