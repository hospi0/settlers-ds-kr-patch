# -*- coding: utf-8 -*-
r"""멜론DS 스테이트(.mlN) 읽기(2026-12-22) — 머리 'MELN'·버전 뒤 구역(4글자 태그 + u32 길이) 나열
  sections(path) → {태그: 바이트} · main(path) → 메인 RAM 4MB(NDSG 구역 앞부분) · vram(path) → GPUG 구역 자료"""
import struct


def sections(path):
    s = open(path, 'rb').read(); assert s[:4] == b'MELN'; i = 0x10; out = {}
    while i + 8 <= len(s):
        tag = s[i:i + 4].decode('latin1'); ln = struct.unpack_from('<I', s, i + 4)[0]
        if ln < 8 or i + ln > len(s): break
        out[tag] = s[i + 8:i + ln]; i += ln
    return out


def main(path): return sections(path)['NDSG'][0xC:0xC + 0x400000]          # ARM9 코드 대조로 확정(NDSG 자료 +0xC = 0x2000000)
