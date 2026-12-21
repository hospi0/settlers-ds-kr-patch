# -*- coding: utf-8 -*-
"""언어 선택 화면 그림(12-22 하스피 «태극기랑 한국어로») — IO.DAT iocon_400(영국 국기 32×18) → 태극기 · font14 {|} 칸 → «한국어»(오버레이 0 «English» 문자열 → «{|}»)
  flag() → 32×18 팔레트 번호 칸(None 없음) · hanglyph(ch) → font14 형 4 기록"""
import math, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import build
WHITE, RED, BLUE, BLACK, GRAY = 127, 136, 131, 0, 123


def flag(W=32, H=18, S=8, aa=True):
    """태극기 — 태극 지름 = 높이/2, 축은 왼쪽 위→오른쪽 아래 대각선, 위 빨강·아래 파랑 · 괘 건(왼쪽 위)·곤(오른쪽 아래)·감(오른쪽 위)·리(왼쪽 아래)"""
    w, h = W * S, H * S; cx, cy = w / 2, h / 2; R = h / 4; th = math.atan2(h, w)
    ys, xs = np.mgrid[0:h, 0:w] + 0.5; dx, dy = xs - cx, ys - cy
    u = dx * math.cos(th) + dy * math.sin(th); v = -dx * math.sin(th) + dy * math.cos(th)        # 축 좌표(u = 대각선 방향)
    img = np.full((h, w), WHITE, np.int32); inC = u * u + v * v <= R * R
    red = v < 0; red |= (u + R / 2) ** 2 + v ** 2 <= (R / 2) ** 2; red &= ~((u - R / 2) ** 2 + v ** 2 <= (R / 2) ** 2)
    img[inC & red] = RED; img[inC & ~red] = BLUE
    # 표본 → 칸마다 가장 많은 색
    out = []
    for y in range(H):
        row = []
        for x in range(W):
            blk = img[y * S:(y + 1) * S, x * S:(x + 1) * S].ravel(); vals, cnt = np.unique(blk, return_counts=True); best = int(vals[cnt.argmax()])
            fb = (blk == BLACK).mean()
            if aa and best == WHITE and fb >= 0.25: best = GRAY                     # 괘 둘레 = 회색(점 크기에서 괘 모양 살리기)
            row.append(best)
        out.append(row)
    # 괘(점 직접): 막대 = 대각선 짧은 선 5칸(끊긴 막대는 가운데 비움), 막대 3개는 가로 2칸 간격 — 왼쪽 위 건☰ · 오른쪽 위 감☵ · 왼쪽 아래 리☲ · 오른쪽 아래 곤☷
    def gwae(x0, y0, slash, bars):
        for k, b in enumerate(bars):
            for t in range(5):
                if b == '0' and t == 2: continue
                x = x0 + 2 * k + t; y = y0 + (4 - t if slash else t); out[y][x] = BLACK
    gwae(3, 1, True, '111'); gwae(20, 1, False, '010'); gwae(3, 12, False, '101'); gwae(20, 12, True, '000')
    return out


PALSET = {0: (0, 0, 0), 127: (239, 251, 255), 123: (183, 195, 203), 222: (235, 219, 203), 136: (255, 0, 0), 137: (215, 0, 0), 57: (195, 35, 35), 131: (0, 0, 175), 159: (115, 79, 143)}


def flag_svg(W=32, H=18, FW=27, S=16):
    """하스피가 준 태극기 SVG(work/taegukgi.svg, viewBox -36 -24 72 48) 도형을 좌표로 직접 그림 — 3:2 를 FW×H 로, 양옆 흰 여백 → W×H · 점마다 S×S 평균 → 국기 팔레트 색 중 가장 가까운 것"""
    h, fw = H * S, FW * S; ys, xs = np.mgrid[0:h, 0:fw] + 0.5; X = xs / fw * 72 - 36; Y = ys / h * 48 - 24
    rgb = np.ones((h, fw, 3)); BLK, RD, BL = (0, 0, 0), (0xcd / 255, 0x2e / 255, 0x3a / 255), (0, 0x47 / 255, 0xa0 / 255)
    def loc(a):                                                                         # 화면 → 회전 그룹 안 좌표(rotate(a) 의 역)
        t = math.radians(-a); return X * math.cos(t) - Y * math.sin(t), X * math.sin(t) + Y * math.cos(t)
    def bars(x, y):
        m = np.zeros(X.shape, bool)
        for yy in (-25, -22, -19, 19, 22, 25): m |= (np.abs(y - yy) <= 1) & (np.abs(x) <= 6)
        return m
    def vline(x, y, y0, y1): return (np.abs(x) <= 0.5) & (y >= y0) & (y <= y1)
    x, y = loc(-56.31); rgb[bars(x, y)] = BLK; rgb[vline(x, y, 17, 27)] = 1
    big = x * x + y * y <= 144; rgb[big] = RD
    blue = big & (x < 0); blue &= ~((x * x + (y + 6) ** 2 <= 36) & (x < 0)); blue |= (x * x + (y - 6) ** 2 <= 36) & (x > 0); rgb[blue] = BL
    x, y = loc(-123.69); rgb[bars(x, y)] = BLK
    for a, b in ((-23.5, -20.5), (17, 20.5), (23.5, 26.5)): rgb[vline(x, y, a, b)] = 1
    cls = np.zeros((h, fw), np.int8)                                                   # 0 흰 1 검정 2 빨강 3 파랑
    cls[(rgb == BLK).all(-1)] = 1; cls[(rgb == RD).all(-1)] = 2; cls[(rgb == BL).all(-1)] = 3
    cov = [(cls == k).reshape(H, S, FW, S).mean(axis=(1, 3)) for k in range(4)]
    out = [[127] * W for _ in range(H)]; L = (W - FW) // 2
    for yy in range(H):
        for xx in range(FW):
            bk, rd, bl = cov[1][yy, xx], cov[2][yy, xx], cov[3][yy, xx]
            v = (136 if rd >= bl else 131) if rd + bl >= 0.45 else (0 if bk >= 0.45 else (123 if bk >= 0.2 else 127))
            out[yy][L + xx] = v
    return out


def hanglyph(ch, bold=True):
    """font14(12×14, 몸 P0·음영 P2) 한글 — 갈무리11, 몸 줄 1~11"""
    a, ys, xs = build.bitmap(ch, 'Galmuri11.ttf', 12); x0, y0 = xs.min(), ys.min(); hh = ys.max() - y0 + 1; ww = xs.max() - x0 + 1; assert hh <= 11, (ch, hh)
    W, H = ww + 3, 14; m = np.zeros((H, W), bool); m[12 - hh:12, 0:ww] = a[y0:y0 + hh, x0:x0 + ww]
    if bold: m[:, 1:] |= m[:, :-1].copy()                                      # 1칸 겹쳐 굵게(영어 font14 획 2칸 — 갈무리11 굵게는 금지 규칙)
    sh = np.zeros_like(m); sh[1:, 1:] = m[:-1, :-1]; sh &= ~m
    return [[('P', 0) if m[y, x] else (('P', 2) if sh[y, x] else None) for x in range(W)] for y in range(H)], W, H


def hanglyph11(ch):
    """font11(10×11) 언어 이름용 굵은 한글 — 영어 font11 처럼 획 2칸: 원래 획 = 위 절반 P0·아래 절반 P1, 오른쪽 덧칸 = P2 · 몸 줄 0~9"""
    a, ys, xs = build.bitmap(ch, 'Galmuri9.ttf', 10); x0, y0 = xs.min(), ys.min(); hh = ys.max() - y0 + 1; ww = xs.max() - x0 + 1; assert hh <= 10, (ch, hh)
    W, H = ww + 2, 11; m = np.zeros((H, W), bool); m[10 - hh:10, 0:ww] = a[y0:y0 + hh, x0:x0 + ww]
    add = np.zeros_like(m); add[:, 1:] = m[:, :-1]; add &= ~m; mid = 10 - hh + hh // 2
    return [[('P', 0 if y < mid else 1) if m[y, x] else (('P', 2) if add[y, x] else None) for x in range(W)] for y in range(H)], W, H


MYEONGJO = 'C:/claude/utils/font/nanum-myeongjo/NanumMyeongjoExtraBold.ttf'     # 12-22 하스피 «고풍스러운 거» → 후보 4번(나눔명조 아주굵게 11점, OFL)


def word11(word='한국어', path=MYEONGJO, size=11.5, th=0.4, S=8):
    """font11 언어 이름용 — 8배로 부드럽게 그려 덮인 비율 ≥ th 만 점(11점 단색은 힌팅이 «한» ㅏ 를 깎음) · 낱말 전체 세로 범위(기준선 공유)로 글자마다 자름 · 11줄 칸, 위 절반 P0·아래 P1·오른쪽 음영 P2"""
    fnt = ImageFont.truetype(path, int(round(size * S)))
    def ink(t):
        im = Image.new('L', (96 * S, 32 * S)); d = ImageDraw.Draw(im); d.text((4 * S, 6 * S), t, font=fnt, fill=255)
        return np.asarray(im, float).reshape(32, S, 96, S).mean(axis=(1, 3)) / 255 >= th
    ys = np.nonzero(ink(word).any(1))[0]; top, bot = ys.min(), ys.max(); H = 11; assert bot - top + 1 <= H, bot - top + 1
    out = []
    for ch in word:
        a = ink(ch)[top:bot + 1]; xs = np.nonzero(a.any(0))[0]; a = a[:, xs.min():xs.max() + 1]; hh, ww = a.shape
        W = ww + 2; m = np.zeros((H, W), bool); m[H - hh:H, 0:ww] = a
        add = np.zeros_like(m); add[:, 1:] = m[:, :-1]; add &= ~m; mid = H - hh + hh // 2
        out.append(([[('P', 0 if y < mid else 1) if m[y, x] else (('P', 2) if add[y, x] else None) for x in range(W)] for y in range(H)], W, H))
    return out
