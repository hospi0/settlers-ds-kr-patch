# -*- coding: utf-8 -*-
"""세틀러 DS .LST(세틀러 2 묶음) — 머리 u16 0x4E20 · u32 개수 · 항목: u16 사용(0=빈칸) · u16 형
  형 2(RLE 그림): nx ny(s16) · u32 0 · w h(u16) · u16 · u32 길이 · 자료(줄 위치표 u16×h + 줄마다 [칠한 수, 색…, 빈칸 수]… 0xFF)"""
import struct
def parse(b):
    assert struct.unpack_from('<H', b, 0)[0] == 0x4E20; n = struct.unpack_from('<I', b, 2)[0]; p = 6; out = []
    for k in range(n):
        used = struct.unpack_from('<H', b, p)[0]; p += 2
        if not used: out.append(None); continue
        t = struct.unpack_from('<H', b, p)[0]; p += 2
        if t not in (2, 4, 7, 14): raise ValueError('형 %d (%d번 @%#x)' % (t, k, p))
        nx, ny, u1, w, h, u2, ln = struct.unpack_from('<hhIHHHI', b, p); hp = p; p += 18
        out.append(dict(i=k, t=t, at=hp - 4, nx=nx, ny=ny, u1=u1, w=w, h=h, u2=u2, data=b[p:p + ln])); p += ln
    return out, p
def pixels(g):
    d = g['data']; w, h = g['w'], g['h']; offs = struct.unpack_from('<%dH' % h, d); px = [[None] * w for _ in range(h)]
    for y in range(h):
        q = offs[y]; x = 0
        while d[q] != 0xFF:
            n = d[q]; q += 1
            for i in range(n): px[y][x + i] = d[q + i]
            q += n; x += n; m = d[q]; q += 1; x += m
    return px
def encode(px):
    h = len(px); w = len(px[0]); rows = []
    for line in px:
        o = bytearray(); x = 0
        while x < w:
            s = x
            while x < w and line[x] is not None and x - s < 255: x += 1
            col = bytes(line[s:x]); t = x
            while x < w and line[x] is None and x - t < 255: x += 1
            o += bytes([len(col)]) + col + bytes([x - t])
        rows.append(bytes(o) + b'\xff')
    tab = []; pos = 2 * h
    for r in rows: tab.append(pos); pos += len(r)
    return struct.pack('<%dH' % h, *tab) + b''.join(rows)
