# -*- coding: utf-8 -*-
r"""PoC 1(2026-12-22) — 한글 글자 크기·가독성 확인: 글꼴의 안 쓰는 악센트 칸(0x80~)에 한글을 그려 넣고 ONGAME 두 줄을 그 칸으로
  font09 = 갈무리7 + 4방향 테두리 1칸(몸 P0 · 테두리 S252, 원본 'A' 와 같은 값) · font11 = 갈무리9(몸 P2, 원본에서 가장 많이 쓰는 음영)
  533 «No ships available» → «배가 없습니다»(font09 창 글씨) · 187 «Ship register» → «선박 목록»
  ⚠문자열 폭 함수(0x201E548)는 0x80 이상 글자를 안 세서 가운데 맞춤이 어긋날 수 있음 — PoC 1 은 글자 모양만 봄
  python tools/poc1.py [--install]"""
import hashlib, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import ndspy.rom, s2font
SRC = os.path.join(ROOT, 'work', 'orig', 'Settlers.nds')   # 원본 사본(md5 cdc5067f, F: 설치 전 떠 둠 — C:\claude\roms\nds 원본은 12-22 사라짐)
OUT = os.path.join(ROOT, 'work', 'build', 'Settlers_poc1.nds'); INST = r'F:\hospi\roms\nds roms\Settlers.nds'
GM = 'C:/claude/utils/font/Galmuri-v2.40.3/'


def glyph_bitmap(ch, font, size):
    im = Image.new('L', (32, 32)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((4, 4), ch, font=ImageFont.truetype(GM + font, size), fill=255)
    a = np.asarray(im) > 127; ys, xs = np.nonzero(a); return a, ys, xs


def encode_rows(rows):
    """[[None | ('P', v) | ('S', v)] …] → 줄 위치표 + 줄 자료(세틀러 2 플레이어 비트맵)"""
    data = bytearray(); pos = []
    for line in rows:
        pos.append(len(data)); x = 0
        while x < len(line):
            c = line[x]; n = 1
            while x + n < len(line) and line[x + n] == c and n < 63: n += 1
            if c is None: data.append(n)
            elif c[0] == 'P': data += bytes([0x80 | n, c[1]])
            else: data += bytes([0xC0 | n, c[1]])
            x += n
    h = len(rows); tbl = struct.pack('<%dH' % h, *[2 * h + p for p in pos]); return tbl + bytes(data)


def record(rows, w, h):
    body = encode_rows(rows); return struct.pack('<HhhIHHHI', 4, 0, 0, 0, w, h, 1, len(body)) + body


def make09(ch):
    a, ys, xs = glyph_bitmap(ch, 'Galmuri7.ttf', 8); x0, y0 = xs.min(), ys.min(); hh = ys.max() - y0 + 1; ww = xs.max() - x0 + 1
    assert hh <= 7, (ch, hh)
    W, H = ww + 2, 9; m = np.zeros((H, W), bool); m[1 + (7 - hh):1 + 7, 1:1 + ww] = a[y0:y0 + hh, x0:x0 + ww]
    o = np.zeros_like(m); o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]; o &= ~m
    return record([[('P', 0) if m[y, x] else (('S', 252) if o[y, x] else None) for x in range(W)] for y in range(H)], W, H)


def make11(ch):
    a, ys, xs = glyph_bitmap(ch, 'Galmuri9.ttf', 10); x0, y0 = xs.min(), ys.min(); hh = ys.max() - y0 + 1; ww = xs.max() - x0 + 1
    assert hh <= 10, (ch, hh)
    W, H = ww + 1, 11; m = np.zeros((H, W), bool); m[(10 - hh):10, 0:ww] = a[y0:y0 + hh, x0:x0 + ww]
    return record([[('P', 2) if m[y, x] else None for x in range(W)] for y in range(H)], W, H)


def refont(raw, chars, maker):
    """원본 글꼴 자원 → 0x80 부터 chars 칸을 새 글자로 바꾼 자원(나머지 칸 바이트 그대로)"""
    (w, h), G, end = s2font.parse(raw); assert end == len(raw); out = bytearray(raw[:4]); slot = {0x80 + k: c for k, c in enumerate(chars)}
    for k, g in enumerate(G):
        code = 0x20 + k
        if code in slot: out += maker(slot[code]); continue
        if g is None: out += b'\0\0'; continue
        nxt = G[k + 1]['at'] if k + 1 < len(G) and G[k + 1] else None
        a = g['at']; b = a + 2 + 18 + len(g['data']); out += raw[a:b]
    return bytes(out)


def rebuild_resource(dat, idx, repl):
    """repl {이름: 새 바이트} → (새 DAT, 새 IDX) — 자원 순서 그대로, 뒤 위치만 밀기"""
    n = struct.unpack_from('<I', idx, 0)[0]; E = [(idx[4 + k * 28:4 + k * 28 + 16].split(b'\0')[0].decode(), struct.unpack_from('<I', idx, 4 + k * 28 + 16)[0]) for k in range(n)]
    order = sorted(range(n), key=lambda k: E[k][1]); out = bytearray(); newoff = {}
    for j, k in enumerate(order):
        nm, o = E[k]; end = E[order[j + 1]][1] if j + 1 < n else len(dat)
        newoff[k] = len(out); out += repl.get(nm, dat[o:end])
    ix = bytearray(idx)
    for k in range(n): struct.pack_into('<I', ix, 4 + k * 28 + 16, newoff[k])
    return bytes(out), bytes(ix)


def ongame(raw, edits):
    """ONGAME 형식(머리 10 B + u32 위치표 + 0 종단 글) 다시 쌓기 — edits {번호: 바이트}"""
    n = struct.unpack_from('<H', raw, 2)[0]; offs = struct.unpack_from('<%dI' % n, raw, 10); text = bytearray(); new = []
    head = 10 + 4 * n; text += raw[head:offs[0] + 10] if offs[0] else b''
    for i, o in enumerate(offs):
        if not o: new.append(0); continue
        s = edits.get(i, raw[o + 10:raw.index(b'\0', o + 10)]); new.append(head - 10 + len(text)); text += s + b'\0'
    out = bytearray(raw[:10]) + struct.pack('<%dI' % n, *new) + text + raw[raw.rindex(b'\0') + 1:] if False else bytearray(raw[:10]) + struct.pack('<%dI' % n, *new) + text
    struct.pack_into('<I', out, 6, len(out) - 10); return bytes(out)


def main():
    sys.stdout.reconfigure(encoding='utf-8'); r = ndspy.rom.NintendoDSRom.fromFile(SRC)
    dat = bytes(r.getFileByName('data/RESOURCE.DAT')); idx = bytes(r.getFileByName('data/RESOURCE.IDX'))
    n = struct.unpack_from('<I', idx, 0)[0]; E = {idx[4 + k * 28:4 + k * 28 + 16].split(b'\0')[0].decode(): struct.unpack_from('<I', idx, 4 + k * 28 + 16)[0] for k in range(n)}
    srt = sorted(E.values()); span = lambda nm: dat[E[nm]:srt[srt.index(E[nm]) + 1]]
    K09 = '배가없습니다'; K11 = '선박목록'
    f09 = refont(span('font09'), K09, make09); f11 = refont(span('font11'), K11, make11)
    for nm, b in (('font09', f09), ('font11', f11)): (w, h), G, end = s2font.parse(b); assert end == len(b) and len(G) == 224, nm
    nd, ni = rebuild_resource(dat, idx, {'font09': f09, 'font11': f11})
    code = lambda s, K: bytes(0x20 if c == ' ' else 0x80 + K.index(c) for c in s)
    og = bytes(r.getFileByName('data/txt/ONGAME.ENG')); og2 = ongame(og, {533: code('배가 없습니다', K09), 187: code('선박 목록', K11)})
    r.setFileByName('data/RESOURCE.DAT', nd); r.setFileByName('data/RESOURCE.IDX', ni); r.setFileByName('data/txt/ONGAME.ENG', og2)
    os.makedirs(os.path.dirname(OUT), exist_ok=True); r.saveToFile(OUT); m = hashlib.md5(open(OUT, 'rb').read()).hexdigest()
    print('RESOURCE.DAT', len(dat), '→', len(nd), '· ONGAME', len(og), '→', len(og2), '·', OUT, m)
    if '--install' in sys.argv:
        open(INST, 'wb').write(open(OUT, 'rb').read()); assert hashlib.md5(open(INST, 'rb').read()).hexdigest() == m; print('✅ F:', INST, m)


if __name__ == '__main__': main()
