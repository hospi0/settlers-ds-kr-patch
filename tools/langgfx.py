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


def hanglyph(ch, bold=True):
    """font14(12×14, 몸 P0·음영 P2) 한글 — 갈무리11, 몸 줄 1~11"""
    a, ys, xs = build.bitmap(ch, 'Galmuri11.ttf', 12); x0, y0 = xs.min(), ys.min(); hh = ys.max() - y0 + 1; ww = xs.max() - x0 + 1; assert hh <= 11, (ch, hh)
    W, H = ww + 3, 14; m = np.zeros((H, W), bool); m[12 - hh:12, 0:ww] = a[y0:y0 + hh, x0:x0 + ww]
    if bold: m[:, 1:] |= m[:, :-1].copy()                                      # 1칸 겹쳐 굵게(영어 font14 획 2칸 — 갈무리11 굵게는 금지 규칙)
    sh = np.zeros_like(m); sh[1:, 1:] = m[:-1, :-1]; sh &= ~m
    return [[('P', 0) if m[y, x] else (('P', 2) if sh[y, x] else None) for x in range(W)] for y in range(H)], W, H
