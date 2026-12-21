# -*- coding: utf-8 -*-
r"""세틀러 DS 글꼴(RESOURCE.DAT font09/11/14) 읽기(2026-12-22 조사) — 머리 u16 형 3 · u8 폭 · u8 높이 → 글자 기록 나열
  글자 기록: u16 형(0 = 빈 칸, 4 = 플레이어 비트맵) · i16 nx · i16 ny · u32 ? · u16 폭 · u16 높이 · u16 ? · u32 자료 크기 · 줄 위치 u16×높이 · 줄 자료"""
import struct


def parse(f):
    t, w, h = struct.unpack_from('<HBB', f, 0); assert t == 3, t
    p = 4; G = []
    while p + 2 <= len(f):
        typ, = struct.unpack_from('<H', f, p)
        if typ == 0: G.append(None); p += 2; continue
        assert typ == 4, ('형', typ, hex(p))
        nx, ny, u1, gw, gh, u2, sz = struct.unpack_from('<hhIHHHI', f, p + 2)
        base = p + 2 + 18; rows = struct.unpack_from('<%dH' % gh, f, base); G.append(dict(at=p, nx=nx, ny=ny, w=gw, h=gh, u1=u1, u2=u2, rows=rows, data=f[base:base + sz]))
        p = base + sz
    return (w, h), G, p


def rows(g):
    """글자 → [[색 또는 None …] …] — 줄 자료(세틀러 2 플레이어 비트맵): 0x00~3F 투명 n · 0x40~7F 색 n개 · 0x80~BF 글자색 n칸+색 1바이트 · 0xC0~ 테두리색 n칸+색 1바이트"""
    out = []
    for y in range(g['h']):
        a = g['rows'][y]; end = g['rows'][y + 1] if y + 1 < g['h'] else len(g['data']); line = []     # 위치 = 위치표 포함 자료 기준
        while a < end:
            b = g['data'][a]; a += 1
            k = b >> 6; n = b & 0x3f
            if k == 0: line += [None] * n                                   # 투명
            elif k == 1: line += list(g['data'][a:a + n]); a += n           # 색 n개
            elif k == 2: line += [('P', g['data'][a])] * n; a += 1           # 플레이어(글자)색 n칸 + 색 1바이트
            else: line += [('S', g['data'][a])] * n; a += 1                  # 둘째 색(테두리) n칸 + 색 1바이트(12-22 폭 검산: 세 글꼴 어긋남 0)
        out.append(line)
    return out
