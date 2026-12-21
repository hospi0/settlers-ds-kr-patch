# -*- coding: utf-8 -*-
r"""영어 원문 뽑기(2026-12-22) → data/en.tsv(id · 원문) — 번역 입력의 기준
  id: ONGAME:번호 · NAMES:번호 · MISS_000:번호(000 은 영어판에도 독일어 — 원판 현지화 실수, 독일어에서 번역) · HELPxxxx · A9P:번호(짝 표 0x20AC8AC) · A9M:번호(지도·임무 이름 0x20ACA8C) · A9E:0(읽기 오류 0x20912D8)
  글 안 표기: 줄바꿈 @ 은 그대로, 실제 개행·CR·탭은 \n \r \t 로 · 글자는 CP437(0x80~ 악센트)
  python tools/extract.py"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
import ndspy.rom
SRC = os.path.join(ROOT, 'work', 'orig', 'Settlers.nds')   # 원본 사본(md5 cdc5067f, F: 설치 전 떠 둠 — C:\claude\roms\nds 원본은 12-22 사라짐)
B = 0x2000000
A9P, A9M, A9E = 0x20AC8AC, 0x20ACA8C, 0x20912D8


def esc(b): return b.decode('cp437').replace('\\', '\\\\').replace('\r', '\\r').replace('\n', '\\n').replace('\t', '\\t')


def table(d):
    n = struct.unpack_from('<H', d, 2)[0]; offs = struct.unpack_from('<%dI' % n, d, 10)
    return [(i, d[o + 10:d.index(b'\0', o + 10)]) for i, o in enumerate(offs) if o]


def arm9_rows(a9):
    U = lambda a: struct.unpack_from('<I', a9, a - B)[0]; S = lambda a: a9[a - B:a9.index(b'\0', a - B)]; out = []
    k = A9P
    while U(k) < 512 and U(k + 4) >= B: out.append(('A9P:%d' % U(k), S(U(k + 4)))); k += 8
    for j in range(76): out.append(('A9M:%d' % j, S(U(A9M + 4 * j))))
    out.append(('A9E:0', S(U(A9E)))); return out


def rows(r):
    out = []
    for nm in ('ONGAME', 'NAMES') + tuple('MISS_%03d' % k for k in range(11)):
        out += [('%s:%d' % (nm, i), t) for i, t in table(bytes(r.getFileByName('data/txt/%s.ENG' % nm)))]
    names = sorted(n for n in r.filenames.allPaths() if n.startswith('data/online/') and n.endswith('.ENG')) if hasattr(r.filenames, 'allPaths') else None
    if names is None:
        names = [l.split('\t')[0] for l in open(os.path.join(ROOT, 'work', 'files.txt'), encoding='utf-8') if l.startswith('data/online/') and l.split('\t')[0].endswith('.ENG')]
    for n in names:
        d = bytes(r.getFileByName(n)); out.append((os.path.basename(n)[:-4], d[:d.index(b'\x1a')] if b'\x1a' in d else d))
    a9 = b''.join(bytes(s.data) for s in r.loadArm9().sections)
    return out + arm9_rows(a9)


def main():
    sys.stdout.reconfigure(encoding='utf-8'); r = ndspy.rom.NintendoDSRom.fromFile(SRC); R = rows(r)
    open(os.path.join(ROOT, 'data', 'en.tsv'), 'w', encoding='utf-8', newline='\n').write('id\t원문\n' + ''.join('%s\t%s\n' % (i, esc(t)) for i, t in R))
    import collections; c = collections.Counter(i.split(':')[0] if ':' in i else 'HELP' for i, t in R)
    print('줄', len(R), dict(c), '· 낱말', sum(len(t.split()) for i, t in R))


if __name__ == '__main__': main()
