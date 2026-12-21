# -*- coding: utf-8 -*-
r"""세틀러 DS 한글 빌드(2026-12-22) — python tools/build.py [--install]
  입력: work/orig/Settlers.nds(원본 사본, md5 cdc5067f) · data/ko/*.tsv(번역) · data/charmap_v09.tsv(있으면 글자 순서 고정)
  ① 글자표: 번역의 한글 음절 → 번호 n · 부호 = 앞 0x80+n//64, 뒤 0x80+n%64(둘 다 0x80~0xBF — 0x2019838 변환·@ # % 서식과 안 겹침)
  ② 한글 글꼴 쪽: k11_pp(갈무리9, 몸 P2) · k09_pp(갈무리7 + 4방향 테두리, 몸 P0·테두리 S252) — 세틀러 형 3 글꼴 형식, 칸 0x80~0xBF 만 → RESOURCE.DAT·IDX 끝에 덧붙임
  ③ 글 파일: ONGAME·NAMES·MISS_000~010(.ENG, 머리+위치표 다시 쌓기) · HELP*.ENG(끝 \x1a\r\n)
  ④ ARM9: 언어 고정(0x204CF54 → 항상 0 = 영어 자리) · 다른 4개 언어 문자열 자리(실행 중 안 읽힘)에 훅 코드·쪽 표·한글 문구 · 훅 5곳
  ⑤ 검산: 훅 코드 역어셈블 대조 · unicorn 흉내(tools/simhook.py) · 바뀐 ARM9 바이트가 허용 구간 밖에 없는지
  ⛔F: 설치는 --install 일 때만(허락받고)"""
import collections, glob, hashlib, os, re, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import ndspy.rom, s2font
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
SRC = os.path.join(ROOT, 'work', 'orig', 'Settlers.nds'); OUT = os.path.join(ROOT, 'work', 'build', 'Settlers_kr.nds'); INST = r'F:\hospi\roms\nds roms\Settlers.nds'
GM = 'C:/claude/utils/font/Galmuri-v2.40.3/'; B = 0x2000000; A9LEN = 739808
PER = 64                                            # 쪽당 글자(뒤 바이트 0x80~0xBF)
CAVE_CODE = (0x20ABD08, 0x20ABFE9)                  # 다른 언어 문자열 자리(실행 중 안 읽힘, 표 밖 참조 0 — docs §5)
CAVE_CODE2 = (0x20AC64C, 0x20AC830)                 # 둘째 코드 구역(H_MAXW·H_TRUNC)
CAVE_STR = [(0x20AC30C, 0x20AC5EC), (0x20AAFE8, 0x20AB1C7), (0x20AB40C, 0x20AB5AD), (0x20B336C, 0x20B34D9), (0x20AB678, 0x20AB7DE), (0x20AB8D0, 0x20ABA23)]
F11G, F09G = 0x20BB9E8, 0x20BB9EC                   # 전역 글꼴 포인터(font11·font09)
A9P, A9M, A9E = 0x20AC8AC, 0x20ACA8C, 0x20912D8


# ---------- ① 글자표 ----------
def load_ko():
    K = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'data', 'ko', '*.tsv'))):
        for l in open(p, encoding='utf-8'):
            if l.strip(): i, t = l.rstrip('\n').split('\t', 1); assert i not in K, i; K[i] = t
    return K


def charmap(K):
    s = sorted({c for t in K.values() for c in t if '가' <= c <= '힣'}); base = os.path.join(ROOT, 'data', 'charmap_v09.tsv')
    if os.path.exists(base):                        # ★첫 배포 뒤 순서 고정(전프로젝트 규칙) — 새 글자만 뒤에
        old = [l.split('\t')[0] for l in list(open(base, encoding='utf-8'))[1:]]; s = old + [c for c in s if c not in old]
    return s


def encode(t, cm):
    """번역 → 바이트 — 한글 2바이트, ASCII 그대로, \\n \\r \\t \\\\ 풀기, ° 는 CP437 0xF8 — 표에 없는 글자 = 빌드 실패"""
    t = re.sub(r'\\(.)', lambda m: {'n': '\n', 'r': '\r', 't': '\t', '\\': '\\'}[m.group(1)], t); out = bytearray(); idx = {c: k for k, c in enumerate(cm)}
    for c in t:
        if '가' <= c <= '힣': n = idx[c]; out += bytes([0x80 + n // PER, 0x80 + n % PER])
        elif ord(c) < 0x80: out.append(ord(c))
        elif c == '°': out.append(0xF8)
        else: raise SystemExit('⛔글꼴 밖 글자 %r' % c)
    return bytes(out)


# ---------- ② 한글 글꼴 쪽 ----------
def bitmap(ch, font, size):
    im = Image.new('L', (32, 32)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((4, 4), ch, font=ImageFont.truetype(GM + font, size), fill=255)
    a = np.asarray(im) > 127; ys, xs = np.nonzero(a); return a, ys, xs


def rle(rows):
    data = bytearray(); pos = []
    for line in rows:
        pos.append(len(data)); x = 0
        while x < len(line):
            c = line[x]; n = 1
            while x + n < len(line) and line[x + n] == c and n < 63: n += 1
            data += bytes([n]) if c is None else (bytes([0x80 | n, c[1]]) if c[0] == 'P' else bytes([0xC0 | n, c[1]])); x += n
    h = len(rows); return struct.pack('<%dH' % h, *[2 * h + p for p in pos]) + bytes(data)


def rec(rows, w, h): body = rle(rows); return struct.pack('<HhhIHHHI', 4, 0, 0, 0, w, h, 1, len(body)) + body


# 줄 위치: 원본 글꼴 기준선에 맞춤 — font09 'A' 몸 줄 1~5(테두리 0~6), font11 'A' 몸 줄 0~9 → 한글 몸 = font09 1~7 · font11 0~9
def g09(ch):
    a, ys, xs = bitmap(ch, 'Galmuri7.ttf', 8); x0, y0 = xs.min(), ys.min(); hh = ys.max() - y0 + 1; ww = xs.max() - x0 + 1; assert hh <= 7, (ch, hh)
    W, H = ww + 2, 9; m = np.zeros((H, W), bool); m[1 + 7 - hh:8, 1:1 + ww] = a[y0:y0 + hh, x0:x0 + ww]
    o = np.zeros_like(m); o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]; o &= ~m
    return rec([[('P', 0) if m[y, x] else (('S', 252) if o[y, x] else None) for x in range(W)] for y in range(H)], W, H)


def g11(ch):
    a, ys, xs = bitmap(ch, 'Galmuri9.ttf', 10); x0, y0 = xs.min(), ys.min(); hh = ys.max() - y0 + 1; ww = xs.max() - x0 + 1; assert hh <= 10, (ch, hh)
    W, H = ww + 1, 11; m = np.zeros((H, W), bool); m[10 - hh:10, 0:ww] = a[y0:y0 + hh, x0:x0 + ww]
    return rec([[('P', 2) if m[y, x] else None for x in range(W)] for y in range(H)], W, H)


def page(chars, maker, w, h):
    """형 3 글꼴: 224칸 중 0x80~0xBF(번호 0x60~0x9F)에 chars"""
    out = bytearray(struct.pack('<HBB', 3, w, h))
    for k in range(224):
        j = k + 0x20 - 0x80; out += maker(chars[j]) if 0 <= j < len(chars) else b'\0\0'
    (ww, hh), G, end = s2font.parse(bytes(out)); assert end == len(out) and len(G) == 224
    for g in G:
        if g: assert all(len(r) == g['w'] for r in s2font.rows(g))           # 줄 폭 검산
    return bytes(out)


def resource(dat, idx, extra):
    """extra [(이름, 바이트)] → DAT 끝에 덧붙이고 IDX 에 항목(이름 16 · 위치 · 0×6 · 형 3)"""
    n = struct.unpack_from('<I', idx, 0)[0]; assert len(idx) == 4 + 28 * n; nd = bytearray(dat); ni = bytearray(idx)
    for nm, b in extra:
        while len(nd) % 4: nd.append(0)
        ni += nm.encode().ljust(16, b'\0') + struct.pack('<I6xH', len(nd), 3); nd += b
    struct.pack_into('<I', ni, 0, n + len(extra)); return bytes(nd), bytes(ni)


# ---------- ③ 글 파일 ----------
def retable(raw, tr):
    n = struct.unpack_from('<H', raw, 2)[0]; offs = struct.unpack_from('<%dI' % n, raw, 10); head = 10 + 4 * n
    text = bytearray(raw[head:offs[0] + 10]) if offs[0] else bytearray(); new = []
    for i, o in enumerate(offs):
        if not o: new.append(0); continue
        new.append(head - 10 + len(text)); text += tr[i] + b'\0'
    out = bytearray(raw[:10]) + struct.pack('<%dI' % n, *new) + text; struct.pack_into('<I', out, 6, len(out) - 10); return bytes(out)


# ---------- ④ ARM9 ----------
def asm(src, at):
    src = '\n'.join(l.split('@')[0].rstrip() for l in src.split('\n'))      # 주석(한글) 빼기 — keystone 은 ASCII 만
    enc, n = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(src, at); return bytes(enc)


def hook_code(NP, KTAB, NAMES, MAXW=0, TRUNC=0, KCHWA=0):
    """훅 코드(ARM) — KTAB = 쪽 글꼴 포인터 [가족 2][NP] · NAMES = 자원 이름 문자열들(각 8바이트)"""
    return f'''
    b H_DRAWCH                  @ +0  점프 표(주소 고정)
    b H_WIDTH                   @ +4
    b H_MAXW                    @ +8
    b {TRUNC:#x}                @ +12 (둘째 구역)
    b H_LOAD                    @ +16
    b KCHW                      @ +20
PAGEFONT:                       @ r0=글꼴 r1=앞 바이트 → r0=쪽 글꼴 또는 0 (r2 r3 망가짐)
    ldr r2, lit_f11
    ldr r3, [r2]
    cmp r0, r3
    moveq r2, #0
    beq pf_got
    ldr r3, [r2, #4]
    cmp r0, r3
    moveq r2, #1
    beq pf_got
    mov r0, #0
    bx lr
pf_got:
    and r1, r1, #0xff
    sub r1, r1, #0x80
    cmp r1, #{NP}
    movhs r0, #0
    bxhs lr
    mov r3, #{NP}
    mla r1, r2, r3, r1
    ldr r2, lit_ktab
    ldr r0, [r2, r1, lsl #2]
    bx lr

H_DRAWCH:                       @ 0x201E2E4 의 bl 0x201E4A4 자리 — r0=ctx r1=글자(부호 있음) · 부르는 쪽 r6 = 다음 바이트(한글이면 뒤 바이트를 먹고 r6 전진) · 글자색 [글꼴+6] 을 쪽 글꼴에 복사(12-22 하스피 «색 잘못 잡힌 듯» — 쪽 글꼴은 0 = 검정)
    and r2, r1, #0xff
    cmp r2, #0x80
    blo dc_orig
    cmp r2, #{0x80 + NP}
    bhs dc_orig
    push {{r4, r5, r7, lr}}
    mov r4, r0
    ldrb r5, [r6], #1
    cmp r5, #0
    subeq r6, r6, #1
    beq dc_done
    ldr r0, [r4, #8]
    mov r1, r2
    bl PAGEFONT
    cmp r0, #0
    beq dc_done
    ldr r3, [r4, #8]
    ldrb r2, [r3, #6]
    strb r2, [r0, #6]
    ldrsh r2, [r4, #0x16]
    push {{r2, r3}}             @ 원래 고정폭·원래 글꼴
    str r0, [r4, #8]
    cmp r2, #0                  @ 고정폭 모드(일지 font09 = 6, 영어 대문자용)면 한글은 max(고정폭, 글자 폭-1) — 12-22 일지 글자 겹침
    beq dc_draw
    mov r1, r5
    bl 0x2019970
    sub r0, r0, #1
    ldrsh r3, [r4, #0x16]
    cmp r3, r0
    strhlt r0, [r4, #0x16]
dc_draw:
    mov r0, r4
    mov r1, r5
    bl 0x201e4a4
    pop {{r2, r3}}
    strh r2, [r4, #0x16]
    str r3, [r4, #8]
    ldrsh r0, [r4, #0x16]       @ 고정폭이 아니고 간격 < -1 이면 x += (-1 - 간격) — 한글은 테두리 한 줄만 겹침(일지 font09 간격 -3 이 앞 글자 획을 덮음, 12-22)
    cmp r0, #0
    bne dc_done
    ldrsh r0, [r4, #0x12]
    cmn r0, #1
    bge dc_done
    ldrsh r1, [r4, #0xc]
    sub r1, r1, r0
    sub r1, r1, #1
    strh r1, [r4, #0xc]
dc_done:
    pop {{r4, r5, r7, pc}}
dc_orig:
    b 0x201e4a4

KCHW:                           @ r0=글꼴 r1=앞 r2=뒤 → r0=폭(쪽 없으면 0)
    push {{r4, lr}}
    mov r4, r2
    bl PAGEFONT
    cmp r0, #0
    popeq {{r4, pc}}
    mov r1, r4
    bl 0x2019970
    pop {{r4, pc}}

H_WIDTH:                        @ 0x201E548 대체 — r0=ctx r1=문자열 → 폭(s16) · 고정폭([ctx+16]≠0)이면 글자 수×폭(한글 1자 = 1)
    push {{r4, r5, r6, r7, r8, lr}}
    mov r4, r0
    mov r5, r1
    mov r6, #0
    ldrsh r7, [r4, #0x16]
w_loop:
    ldrb r0, [r5], #1
    cmp r0, #0
    beq w_end
    cmp r0, #0x80
    blo w_ascii
    cmp r0, #{0x80 + NP}
    bhs w_hi
    ldrb r8, [r5], #1
    cmp r8, #0
    beq w_end
    mov r1, r0
    ldr r0, [r4, #8]
    mov r2, r8
    bl KCHW
    cmp r7, #0
    beq w_kprop
    sub r0, r0, #1
    cmp r0, r7
    movlt r0, r7
    add r6, r6, r0
    b w_loop
w_kprop:
    ldrsh r1, [r4, #0x12]
    cmn r1, #1
    mvnlt r1, #0
    add r0, r0, r1
    add r6, r6, r0
    b w_loop
w_hi:
    cmp r7, #0
    addne r6, r6, r7
    b w_loop
w_ascii:
    cmp r7, #0
    addne r6, r6, r7
    bne w_loop
    cmp r0, #0x20
    blo w_loop
    mov r1, r0
    ldr r0, [r4, #8]
    bl 0x2019970
w_add:
    ldrsh r1, [r4, #0x12]
    add r0, r0, r1
    add r6, r6, r0
    b w_loop
w_end:
    lsl r0, r6, #16
    asr r0, r0, #16
    pop {{r4, r5, r6, r7, r8, pc}}

H_MAXW:                         @ 0x208FE34 대체 — r0=글꼴 r1=문자열 → 줄(\\n)마다 글자 폭 합 중 최대(간격 없음, 원본과 같음)
    push {{r4, r5, r6, r7, lr}}
    mov r4, r0
    mov r5, r1
    mov r6, #0
    mov r7, #0
m_loop:
    ldrb r0, [r5], #1
    cmp r0, #0
    beq m_end
    cmp r0, #0x0a
    bne m_ch
    cmp r6, r7
    movhi r7, r6
    mov r6, #0
    b m_loop
m_ch:
    cmp r0, #0x80
    blo m_one
    cmp r0, #{0x80 + NP}
    bhs m_one
    ldrb r2, [r5], #1
    cmp r2, #0
    beq m_end
    mov r1, r0
    mov r0, r4
    bl KCHW
    b m_add
m_one:
    mov r1, r0
    mov r0, r4
    bl 0x2019970
m_add:
    add r6, r6, r0
    lsl r6, r6, #16
    lsr r6, r6, #16
    b m_loop
m_end:
    cmp r6, r7
    movhi r7, r6
    mov r0, r7
    pop {{r4, r5, r6, r7, pc}}

H_LOAD:                         @ 0x2022E9C(글꼴 적재 함수 끝 pop) 자리 — 쪽 글꼴 2×NP 를 게임 적재기(0x201DB94)로 불러 KTAB 에
    mov r4, #0
l_loop:
    ldr r0, [r5]
    ldr r1, lit_names
    add r1, r1, r4, lsl #3
    bl 0x201db94
    ldr r1, lit_ktab
    str r0, [r1, r4, lsl #2]
    add r4, r4, #1
    cmp r4, #{2 * NP}
    blo l_loop
    pop {{r4, r5, r6, r7, r8, pc}}
lit_f11:
    .word {F11G:#x}
lit_ktab:
    .word {KTAB:#x}
lit_names:
    .word {NAMES:#x}
'''


def hook_code2(NP, KCHWA):
    return f'''
H_TRUNC:                        @ 0x201E0FC 대체 — r0=ctx r1=문자열 r2=최대 폭 → 넘치는 글자 자리에 "..." (한글 2바이트 가운데에서 안 자름, 남은 바이트 3 미만이면 글자 단위로 뒤로 · 문자열이 3바이트보다 짧으면 안 건드림 — 원본은 버퍼 앞을 덮어씀(원래 버그))
    push {{r4, r5, r6, r7, r8, r9, r10, r11, lr}}
    mov r4, r0
    mov r6, r1
    mov r5, r2
    ldrsh r0, [r4, #0x16]
    cmp r0, #0
    bne t_dot
    ldr r0, [r4, #8]
    mov r1, #0x2e
    bl 0x2019970
    ldrsh r1, [r4, #0x12]
    add r0, r1, r0
t_dot:
    add r0, r0, r0, lsl #1
    sub r5, r5, r0
    lsl r5, r5, #16
    lsr r5, r5, #16
    mov r7, #0
    mov r9, r6
    mov r10, r6
    mov r11, r6
t_loop:
    ldrb r0, [r6]
    cmp r0, #0
    beq t_stop
    mov r11, r10
    mov r10, r9
    mov r9, r6
    ldrsh r8, [r4, #0x16]
    cmp r0, #0x80
    blo t_ascii
    cmp r0, #{0x80 + NP}
    bhs t_hi
    ldrb r2, [r6, #1]
    cmp r2, #0
    beq t_stop
    add r6, r6, #2
    mov r1, r0
    ldr r0, [r4, #8]
    bl {KCHWA:#x}
    cmp r8, #0
    beq t_kprop
    sub r0, r0, #1
    cmp r0, r8
    movlt r0, r8
    b t_add
t_kprop:
    ldrsh r1, [r4, #0x12]
    cmn r1, #1
    mvnlt r1, #0
    add r0, r0, r1
    b t_add
t_hi:
    add r6, r6, #1
    cmp r8, #0
    movne r0, r8
    moveq r0, #0
    b t_add
t_ascii:
    add r6, r6, #1
    cmp r8, #0
    movne r0, r8
    bne t_add
    cmp r0, #0x20
    movlo r0, #0
    blo t_add
    mov r1, r0
    ldr r0, [r4, #8]
    bl 0x2019970
    ldrsh r1, [r4, #0x12]
    add r0, r0, r1
t_add:
    add r7, r7, r0
    lsl r7, r7, #16
    lsr r7, r7, #16
    cmp r7, r5
    movhs r6, r9
    bhs t_stop
    b t_loop
t_stop:
    mov r0, r6
    bl 0x200f21c
    cmp r0, #3
    bhs t_write
    mov r6, r9
    mov r0, r6
    bl 0x200f21c
    cmp r0, #3
    bhs t_write
    mov r6, r10
    mov r0, r6
    bl 0x200f21c
    cmp r0, #3
    bhs t_write
    mov r6, r11
    mov r0, r6
    bl 0x200f21c
    cmp r0, #3
    bhs t_write
    pop {{r4, r5, r6, r7, r8, r9, r10, r11, pc}}
t_write:
    mov r0, #0x2e
    strb r0, [r6]
    strb r0, [r6, #1]
    strb r0, [r6, #2]
    mov r0, #0
    strb r0, [r6, #3]
    pop {{r4, r5, r6, r7, r8, r9, r10, r11, pc}}
'''


def main():
    sys.stdout.reconfigure(encoding='utf-8'); r = ndspy.rom.NintendoDSRom.fromFile(SRC)
    assert hashlib.md5(open(SRC, 'rb').read()).hexdigest() == 'cdc5067fd113748f5279d8e4f1a32b50'
    K = load_ko(); cm = charmap(K); NP = -(-len(cm) // PER); assert 0x80 + NP <= 0x90, NP
    print('한글 음절 %d · 쪽 %d(쪽당 %d)' % (len(cm), NP, PER))
    # ② 글꼴 쪽
    extra = []
    for fam, (maker, w, h) in (('k11', (g11, 10, 11)), ('k09', (g09, 8, 9))):
        for p in range(NP): extra.append(('%s_%02d' % (fam, p), page(cm[p * PER:(p + 1) * PER], maker, w, h)))
    dat = bytes(r.getFileByName('data/RESOURCE.DAT')); idx = bytes(r.getFileByName('data/RESOURCE.IDX'))
    nd, ni = resource(dat, idx, extra)
    # ②-2 언어 선택 화면(12-22 하스피 «한국어 그건 넣어야지») — 언어 이름은 font11 로 찍힘(스테이트 확인: font14 객체 없음) → 문자열만 한글 부호로
    import langgfx, lst
    #   12-22 하스피 «다른 폰트랑 색상 디자인 비슷하게» → font11 빈 칸 { | } = 영어 font11 꾸밈(2칸 획, P0·P1 몸 + P2 오른쪽 음영)의 한·국·어 · font11 을 DAT 끝으로 옮기고 IDX 위치만(이름으로 적재 = 쪽 글꼴과 같은 길)
    nd = bytearray(nd); ni = bytearray(ni); kf = [k for k in range(struct.unpack_from('<I', ni, 0)[0]) if ni[4 + 28 * k:20 + 28 * k].split(b'\0')[0] == b'font11']; assert len(kf) == 1
    of = struct.unpack_from('<I', ni, 4 + 28 * kf[0] + 16)[0]; (fw, fh), GF, ef = s2font.parse(dat[of:0x2ff7]); assert of == 0 and len(GF) == 224
    f11 = bytearray(dat[of:of + 4])
    for k, g in enumerate(GF):
        c = k + 0x20
        if c in (0x7B, 0x7C, 0x7D): assert g is None; rows, W, H = langgfx.word11()[c - 0x7B]; f11 += rec(rows, W, H)      # 나눔명조 아주굵게(하스피 4번)
        else: f11 += dat[of + g['at']:of + g['at'] + 20 + len(g['data'])] if g else b'\0\0'
    assert len(s2font.parse(bytes(f11))[1]) == 224
    while len(nd) % 4: nd.append(0)
    struct.pack_into('<I', ni, 4 + 28 * kf[0] + 16, len(nd)); nd += f11
    r.setFileByName('data/RESOURCE.DAT', bytes(nd)); r.setFileByName('data/RESOURCE.IDX', bytes(ni))
    # 영국 국기 iocon_400 → 태극기(IO.DAT 끝에 새 기록, IDX 위치만 바꿈)
    iod = bytearray(r.getFileByName('data/io/IO.DAT')); iox = bytearray(r.getFileByName('data/io/IO.IDX')); nio = struct.unpack_from('<I', iox, 0)[0]
    k400 = [k for k in range(nio) if iox[4 + 28 * k:20 + 28 * k].split(b'\0')[0] == b'iocon_400']; assert len(k400) == 1
    o400 = struct.unpack_from('<I', iox, 4 + 28 * k400[0] + 16)[0]; ty, nx, ny, u1, w4, h4, u24, ln4 = struct.unpack_from('<HhhIHHHI', iod, o400); assert (ty, w4, h4) == (2, 32, 18)
    body = lst.encode(langgfx.flag_svg()); assert lst.pixels(dict(w=32, h=18, data=body)) == langgfx.flag_svg()
    while len(iod) % 4: iod.append(0)
    struct.pack_into('<I', iox, 4 + 28 * k400[0] + 16, len(iod)); iod += struct.pack('<HhhIHHHI', ty, nx, ny, u1, w4, h4, u24, len(body)) + body
    r.setFileByName('data/io/IO.DAT', bytes(iod)); r.setFileByName('data/io/IO.IDX', bytes(iox))
    # 오버레이 0 «English» → «{|}» = font11 의 굵은 한·국·어(같은 자리, 남는 바이트 0)
    ov0 = r.loadArm9Overlays()[0]; assert not ov0.compressed; ob = bytearray(r.files[ov0.fileID]); j = ob.find(b'Deutsch\0English\0'); assert j > 0 and ob.count(b'English\0') == 1
    ob[j + 8:j + 16] = b'{|}'.ljust(8, b'\0'); r.files[ov0.fileID] = bytes(ob)
    # ③ 글 파일
    nfile = 0
    for nm in ('ONGAME', 'NAMES') + tuple('MISS_%03d' % k for k in range(11)):
        p = 'data/txt/%s.ENG' % nm; raw = bytes(r.getFileByName(p)); n = struct.unpack_from('<H', raw, 2)[0]; offs = struct.unpack_from('<%dI' % n, raw, 10)
        tr = {i: encode(K['%s:%d' % (nm, i)], cm) for i, o in enumerate(offs) if o}; r.setFileByName(p, retable(raw, tr)); nfile += 1
    for p in sorted(x for x in (l.split('\t')[0] for l in open(os.path.join(ROOT, 'work', 'files.txt'), encoding='utf-8')) if x.startswith('data/online/') and x.endswith('.ENG')):
        k = os.path.basename(p)[:-4]; r.setFileByName(p, encode(K[k], cm) + b'\x1a\r\n'); nfile += 1
    # ③-2 지도 파일 머리 이름(20바이트, 원판부터 독일어 — 로딩 화면에 찍힘, 12-22 하스피 «Es geht los») = 지도 목록 이름표 A9M 번역
    MAPF = (['maps/MISS2%02d.WLD' % k for k in range(10)] + ['maps2/%s.WLD' % n for n in 'AFRICA AUSTRA EUROPE GREEN JAPAN NAMERICA NASIA SAMERICA SASIA'.split()]
            + ['maps3/AKARTE%s.WLD' % n for n in '00 01 03 05 07 08 - - 13 15 16 17'.split()] + ['maps4/KARTE%s.WLD' % n for n in '01 02 03 04 05 06 08 09 10 12'.split()]
            + ['flodder/%s.SWD' % n for n in ('3INSELN ABHANG ALASKA BANANE BERGKREU BLIZZARD BOESE BURNING COLDDAYS DERBOGEN DERFJORD DIEBUCHT DIEOASE FEINDE FLOINSEL '
                                               'FLUSSISL GRANCAN GROINSEL INSRING ISLAND ISLKETTE KLEINOD LANGELND LAVALND1 LAVALND2 LAVALND3 NORDMEER NORGE PCFEINDE RONDELL RUNDINSL THEWOOD - UFO WASSISL').split()])
    assert len(MAPF) == 76; nmap = 0
    for k, f in enumerate(MAPF):
        if '-' in f: continue                           # 이름표만 있고 파일 없음(Turtle·Lava Lake·Island Maze)
        p = 'data/' + f; raw = bytearray(r.getFileByName(p)); assert raw[:10] == b'WORLD_V1.0', p
        b = encode(K['A9M:%d' % k], cm); assert len(b) <= 20, (p, len(b))
        raw[10:30] = b.ljust(20, b'\0'); r.setFileByName(p, bytes(raw)); nmap += 1
    assert nmap == 73, nmap
    # ④ ARM9
    a9 = bytearray(r.arm9); orig = bytes(a9); allowed = []
    def put(addr, b, why): o = addr - B; a9[o:o + len(b)] = b; allowed.append((addr, addr + len(b), why))
    put(0x204CF54, asm('mov r1, #0', 0x204CF54), '언어 고정')
    assert orig[0x204CF54 - B:0x204CF58 - B] == asm('ldrh r1, [r0]', 0x204CF54)
    # 쪽 표·이름(문자열 굴 첫 구간 앞쪽)
    KTAB = CAVE_STR[0][0]; NAMES = KTAB + 4 * 2 * NP
    names = b''.join(('%s_%02d' % (f, p)).encode().ljust(8, b'\0') for f in ('k11', 'k09') for p in range(NP))
    put(KTAB, bytes(4 * 2 * NP) + names, '쪽 표·이름'); strp = NAMES + len(names)
    KCHWA = CAVE_CODE[0] + 20; B2 = CAVE_CODE2[0]
    code2 = asm(hook_code2(NP, KCHWA), B2); assert B2 + len(code2) <= CAVE_CODE2[1] + 1, len(code2)
    code = asm(hook_code(NP, KTAB, NAMES, TRUNC=B2, KCHWA=KCHWA), CAVE_CODE[0]); assert CAVE_CODE[0] + len(code) <= CAVE_CODE[1] + 1, len(code)
    put(B2, code2, '훅 코드 2')
    put(CAVE_CODE[0], code, '훅 코드')
    sym = {L: CAVE_CODE[0] + 4 * k for k, L in enumerate(('H_DRAWCH', 'H_WIDTH', 'H_MAXW', 'H_TRUNC', 'H_LOAD'))}   # 점프 표
    dis = list(Cs(CS_ARCH_ARM, CS_MODE_ARM).disasm(code, CAVE_CODE[0])) + list(Cs(CS_ARCH_ARM, CS_MODE_ARM).disasm(code2, B2)); assert sum(i.size for i in dis) >= len(code) + len(code2) - 12, '역어셈블 끊김'   # 끝 리터럴 3개 제외
    open(os.path.join(ROOT, 'work', 'build', 'hook.lst'), 'w', encoding='utf-8').write('\n'.join('%x: %-8s %s' % (i.address, i.mnemonic, i.op_str) for i in dis))
    # 훅 자리
    assert orig[0x201E2E4 - B:0x201E2E8 - B] == asm('bl 0x201e4a4', 0x201E2E4)
    put(0x201E2E4, asm('bl %#x' % sym['H_DRAWCH'], 0x201E2E4), '그리기 호출')
    for at, L in ((0x201E548, 'H_WIDTH'), (0x201E0FC, 'H_TRUNC'), (0x208FE34, 'H_MAXW')):
        put(at, asm('ldr pc, [pc, #-4]', at) + struct.pack('<I', sym[L]), L)
    assert orig[0x2022E9C - B:0x2022EA0 - B] == asm('pop {r4, r5, r6, r7, r8, pc}', 0x2022E9C)
    put(0x2022E9C, asm('b %#x' % sym['H_LOAD'], 0x2022E9C), '글꼴 적재 끝')
    # 실행 파일 영어 문구 → 한글(문자열 굴에 쓰고 영어 표 포인터만 바꿈)
    caves = [[strp, CAVE_STR[0][1] + 1]] + [[a, b + 1] for a, b in CAVE_STR[1:]]
    def alloc(b):
        for c in caves:
            if c[0] + len(b) + 1 <= c[1]: a = c[0]; c[0] += len(b) + 1; return a
        raise SystemExit('⛔문자열 굴 모자람')
    U = lambda a: struct.unpack_from('<I', orig, a - B)[0]; nstr = 0
    slots = [(A9P + 8 * k + 4, 'A9P:%d' % U(A9P + 8 * k)) for k in range(14)] + [(A9M + 4 * k, 'A9M:%d' % k) for k in range(76)] + [(A9E, 'A9E:0')]
    for slot, key in slots:
        b = encode(K[key], cm); a = alloc(b); put(a, b + b'\0', '문구 ' + key); put(slot, struct.pack('<I', a), '포인터 ' + key); nstr += 1
    # ⑤ 바뀐 바이트가 모두 허용 구간 안인지
    diff = [i for i in range(A9LEN) if a9[i] != orig[i]]
    stray = [hex(B + i) for i in diff if not any(a <= B + i < b for a, b, w in allowed)]; assert not stray, stray[:10]
    over = sorted(allowed); [None for k in range(len(over) - 1) if over[k][1] > over[k + 1][0] and (_ for _ in ()).throw(SystemExit('⛔겹침 %r %r' % (over[k], over[k + 1])))]
    r.arm9 = bytes(a9)
    os.makedirs(os.path.dirname(OUT), exist_ok=True); r.saveToFile(OUT); m = hashlib.md5(open(OUT, 'rb').read()).hexdigest()
    open(os.path.join(ROOT, 'data', 'charmap.tsv'), 'w', encoding='utf-8', newline='\n').write('글자\t번호\t부호\n' + ''.join('%s\t%d\t%02X%02X\n' % (c, n, 0x80 + n // PER, 0x80 + n % PER) for n, c in enumerate(cm)))
    print('지도 이름 %d · 글꼴 쪽 %d · 글 파일 %d · 실행 파일 문구 %d · 훅 코드 %d+%d B · ARM9 바뀐 바이트 %d · %s' % (nmap, len(extra), nfile, nstr, len(code), len(code2), len(diff), {k: hex(v) for k, v in sym.items()}))
    print('출력', OUT, m)
    if '--install' in sys.argv:
        open(INST, 'wb').write(open(OUT, 'rb').read()); assert hashlib.md5(open(INST, 'rb').read()).hexdigest() == m; print('✅ F:', INST, m)


if __name__ == '__main__': main()
