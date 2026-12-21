# -*- coding: utf-8 -*-
r"""훅 흉내 검산(2026-12-22) — 하스피 스테이트(work/states/Settlers.ml5, 글꼴 적재된 상태)의 메인 RAM 에 빌드 ARM9 차이를 얹어 unicorn 으로 실행
  ① 폭(0x201E548)·자르기(0x201E0FC)·최대 폭(0x208FE34): ASCII 문자열은 원본 함수와 결과(반환값·문자열) 같아야 함 — 같은 RAM 에 원본 ARM9 를 얹은 판과 비교
  ② 한글 2바이트: KTAB 에 «쪽 = 원래 글꼴 객체»를 넣어 두고, 폭 = 원본 글자 폭(뒤 바이트) 합과 같은지
  ③ 그리기 루프(0x201E238): 0x201E4A4 를 가로채 (글꼴, 글자) 기록 — 한글은 쪽 글꼴·뒤 바이트로, ASCII 는 원래 글꼴로, 끝나면 원래 글꼴 복원
  ④ 적재(0x2022E00 끝): 0x201DB94 를 가로채 이름별 값 → KTAB 20칸이 이름 순서대로 차는지, 레지스터·스택 복원
  python tools/simhook.py"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
import ndspy.rom, mlstate, build
B = 0x2000000; STACK = 0x23F0000; RET = 0x23FFF00; SCR = 0x23E0000


def ram_with(a9):
    R = bytearray(mlstate.main(os.path.join(ROOT, 'work', 'states', 'Settlers.ml5'))); orig = bytes(ndspy.rom.NintendoDSRom.fromFile(build.SRC).arm9)[:build.A9LEN]
    for i in range(build.A9LEN):
        if a9[i] != orig[i]: R[i] = a9[i]                       # 실행 중 바뀐 .data 는 스테이트 값 그대로, 우리 패치만 얹음
    return R


class Emu:
    def __init__(s, R, intercept=None):
        s.u = Uc(UC_ARCH_ARM, UC_MODE_ARM); s.u.mem_map(B, 0x400000); s.u.mem_write(B, bytes(R)); s.calls = []; s.icpt = intercept or {}
        s.u.hook_add(UC_HOOK_CODE, s._hook)

    def _hook(s, u, addr, size, ud):
        if addr in s.icpt:
            r = s.icpt[addr](s); u.reg_write(UC_ARM_REG_R0, r if r is not None else u.reg_read(UC_ARM_REG_R0)); u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    def call(s, fn, *args, regs=None):
        u = s.u
        for k, v in enumerate(args): u.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][k], v)
        for k, v in (regs or {}).items(): u.reg_write(k, v)
        u.reg_write(UC_ARM_REG_SP, STACK); u.reg_write(UC_ARM_REG_LR, RET); u.emu_start(fn, RET, count=2_000_000); return u.reg_read(UC_ARM_REG_R0)

    def w(s, a, b): s.u.mem_write(a, b)
    def r32(s, a): return struct.unpack('<I', s.u.mem_read(a, 4))[0]
    def cstr(s, a): b = bytes(s.u.mem_read(a, 256)); return b[:b.index(b'\0')]


def ctx(e, font, sp=0, fixed=0):
    c = SCR; e.w(c, bytes(0x20)); e.w(c + 8, struct.pack('<I', font)); e.w(c + 0x12, struct.pack('<h', sp)); e.w(c + 0x16, struct.pack('<h', fixed)); return c


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a9 = bytes(ndspy.rom.NintendoDSRom.fromFile(build.OUT).arm9); org = bytes(ndspy.rom.NintendoDSRom.fromFile(build.SRC).arm9)
    Rn, Ro = ram_with(a9), ram_with(org); s16 = lambda v: (v & 0xffff) - 0x10000 if v & 0x8000 else v & 0xffff; fails = 0; n = 0
    F11 = struct.unpack_from('<I', Rn, build.F11G - B)[0]; F09 = struct.unpack_from('<I', Rn, build.F09G - B)[0]
    KTAB = build.CAVE_STR[0][0]; NP = 10
    def setk(e):                                                  # 쪽 = 원래 글꼴(흉내용)
        for f, F in enumerate((F11, F09)):
            for p in range(NP): e.w(KTAB + 4 * (f * NP + p), struct.pack('<I', F))
    tests = [b'No ships available', b'Ship register', b'A', b'', b'Hello World 123 ()!?', b'Military building manned', b'\xf8 Blue Byte', b'tab\there']
    for font in (F11, F09):
        for sp, fx in ((0, 0), (1, 0), (-1, 0), (0, 6)):
            for t in tests:
                en, eo = Emu(Rn), Emu(Ro)
                for e in (en, eo): e.w(SCR + 0x100, t + b'\0')
                a = s16(en.call(0x201E548, ctx(en, font, sp, fx), SCR + 0x100)); b = s16(eo.call(0x201E548, ctx(eo, font, sp, fx), SCR + 0x100)); n += 1
                if a != b: fails += 1; print('✗ 폭', hex(font), sp, fx, t, a, b)
                for mw in (10, 40, 70, 200):
                    en, eo = Emu(Rn), Emu(Ro)
                    for e in (en, eo): e.w(SCR + 0x100, t + b'\0' + b'\xaa' * 8)
                    if len(t) < 3: continue                     # 원본은 3바이트 미만이면 버퍼 앞을 덮어씀(원래 버그) — 우리 판은 안 건드림
                    en.call(0x201E0FC, ctx(en, font, sp, fx), SCR + 0x100, mw); eo.call(0x201E0FC, ctx(eo, font, sp, fx), SCR + 0x100, mw); n += 1
                    if bytes(en.u.mem_read(SCR + 0x100, len(t) + 8)) != bytes(eo.u.mem_read(SCR + 0x100, len(t) + 8)): fails += 1; print('✗ 자르기', hex(font), sp, fx, mw, t, en.cstr(SCR + 0x100), eo.cstr(SCR + 0x100))
            for t in (b'No ships\navailable', b'a\nlonger line\nx', b'', b'\n\n'):
                en, eo = Emu(Rn), Emu(Ro)
                for e in (en, eo): e.w(SCR + 0x100, t + b'\0')
                a = en.call(0x208FE34, font, SCR + 0x100); b = eo.call(0x208FE34, font, SCR + 0x100); n += 1
                if a != b: fails += 1; print('✗ 최대 폭', t, a, b)
    print('① ASCII 원본 대조 %d 건 · 어긋남 %d' % (n, fails))
    # ② 한글 폭
    f2 = 0; m = 0
    for font in (F11, F09):
        for sp in (0, 1, -1, -3):
            for t in (b'\x80\x80\x80\x81', b'Ab\x83\x90 \x89\xbf!', b'\x85\xa0\x85'):
                e = Emu(Rn); setk(e); e.w(SCR + 0x100, t + b'\0'); a = s16(e.call(0x201E548, ctx(e, font, sp), SCR + 0x100))
                eo = Emu(Ro); want = 0; i = 0
                while i < len(t):
                    c = t[i]
                    if 0x80 <= c < 0x80 + NP:
                        if i + 1 >= len(t): break
                        want += eo.call(0x2019970, font, t[i + 1]) + max(sp, -1); i += 2
                    else:
                        if 0x20 <= c < 0x80: want += eo.call(0x2019970, font, c) + sp
                        i += 1
                m += 1
                if a != want: f2 += 1; print('✗ 한글 폭', t, a, want)
    print('② 한글 폭 %d 건 · 어긋남 %d' % (m, f2))
    # ②-2 한글 자르기: 2바이트 가운데에서 안 끊기는지(«...» 앞이 글자 경계)
    f3 = 0
    for font in (F11, F09):
        for mw in range(10, 120, 7):
            t = b'\x80\x81\x82\x83\x84\x85\x86\x87\x88\x89AB\x80\x90\x81\xa0'
            e = Emu(Rn); setk(e); e.w(SCR + 0x100, t + b'\0' + b'\xaa' * 8); e.call(0x201E0FC, ctx(e, font), SCR + 0x100, mw); out = e.cstr(SCR + 0x100)
            if out.endswith(b'...'):
                head = out[:-3]; i = 0; okb = True
                while i < len(head):
                    if 0x80 <= head[i] < 0x80 + NP: i += 2
                    else: i += 1
                if i != len(head) or head != t[:len(head)]: okb = False
            else: okb = out == t
            if not okb: f3 += 1; print('✗ 한글 자르기', mw, out)
    print('②-2 한글 자르기 · 어긋남 %d' % f3); f2 += f3
    # ③ 그리기 루프
    log = []
    def rec(e):
        c = e.u.reg_read(UC_ARM_REG_R0); log.append((e.r32(c + 8), e.u.reg_read(UC_ARM_REG_R1) & 0xff)); return 0
    e = Emu(Rn, {0x201E4A4: rec}); setk(e); KTAB_P = 0x2300000; e.w(KTAB_P, bytes(4))
    for f, F in enumerate((F11, F09)):
        for p in range(NP): e.w(KTAB + 4 * (f * NP + p), struct.pack('<I', 0x22000000 + f * 0x100 + p))
    e.u.mem_map(0x22000000, 0x1000)                                                 # 가짜 쪽 글꼴 자리(색 바이트 받을 곳)
    for f in range(2):
        for p in range(NP): e.w(0x22000000 + f * 0x100 + p * 8, bytes(8))
    for f, F in enumerate((F11, F09)):
        for p in range(NP): e.w(KTAB + 4 * (f * NP + p), struct.pack('<I', 0x22000000 + f * 0x100 + p * 8))
    e.w(F09 + 6, b'\x07')
    t = b'A\x82\x91B\x80\x80\xf8'; e.w(SCR + 0x100, t + b'\0'); c = ctx(e, F09); e.call(0x201E238, c, SCR + 0x100)
    colok = bytes(e.u.mem_read(0x22000100 + 2 * 8 + 6, 1)) == b'\x07' and bytes(e.u.mem_read(0x22000100 + 6, 1)) == b'\x07'
    print('③-2 글자색 복사', '✅' if colok else '✗')
    want = [(F09, 0x41), (0x22000110, 0x91), (F09, 0x42), (0x22000100, 0x80), (F09, 0xf8)]
    ok3 = log == want and e.r32(c + 8) == F09 and colok
    print('③ 그리기 루프', '✅' if ok3 else '✗', [(hex(a), hex(b)) for a, b in log])
    # 끝에 앞 바이트만 있는 문자열(뒤 바이트 = 0) — 끝을 먹지 않고 멈춰야
    log.clear(); e.w(SCR + 0x100, b'Z\x81\0'); e.call(0x201E238, ctx(e, F09), SCR + 0x100); ok3b = log == [(F09, 0x5a)]
    print('   끝 앞 바이트만', '✅' if ok3b else '✗', log)
    # ④ 적재
    seen = []
    def ld(e):
        nm = e.cstr(e.u.reg_read(UC_ARM_REG_R1)).decode(); seen.append(nm); return 0x21000000 + len(seen)
    e = Emu(Rn, {0x201DB94: ld}); e.w(KTAB, bytes(4 * 2 * NP))
    # 0x2022E9C(원래 pop {r4-r8,pc}) 자리에서 시작: 스택에 저장된 r4~r8·돌아갈 곳을 만들어 두고 r5 = 자원 관리자 포인터 주소(원래 리터럴)
    frame = struct.pack('<6I', 0x44, 0x55, 0x66, 0x77, 0x88, RET); e.w(STACK - 24, frame)
    lit_r5 = struct.unpack_from('<I', Rn, 0x2022E0C + 8 + 0x94 - B)[0]       # 0x2022E0C: ldr r5, [pc, #0x94]
    u = e.u; u.reg_write(UC_ARM_REG_SP, STACK - 24); u.reg_write(UC_ARM_REG_R5, lit_r5); u.emu_start(0x2022E9C, RET, count=200000)
    regs_ok = [u.reg_read(r) for r in (UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8)] == [0x44, 0x55, 0x66, 0x77, 0x88]
    kt = [e.r32(KTAB + 4 * k) for k in range(2 * NP)]; names = ['k11_%02d' % p for p in range(NP)] + ['k09_%02d' % p for p in range(NP)]
    ok4 = seen == names and kt == [0x21000001 + k for k in range(2 * NP)] and e.u.reg_read(UC_ARM_REG_SP) == STACK and regs_ok
    print('④ 적재', '✅' if ok4 else '✗', seen[:3], '…', seen[-2:], 'SP 복원', e.u.reg_read(UC_ARM_REG_SP) == STACK)
    ok = fails == 0 and f2 == 0 and ok3 and ok3b and ok4; print('종합', '✅ 통과' if ok else '✗ 실패'); sys.exit(0 if ok else 1)


if __name__ == '__main__': main()
