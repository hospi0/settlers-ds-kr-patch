# -*- coding: utf-8 -*-
r"""배포 묶음 — dist/SettlersDS_KR_v0.9/ (xdelta + xdelta.exe + readme.txt + 패치적용.bat) + zip
  python tools/make_dist.py      # work/build/Settlers_kr.nds 기준 (테마파크 DS 배포 도구 재사용)
규칙: 해시 MD5 대문자 · readme 머리말 형식 고정 · 한국어 문서 CP949(CRLF) · 버전 v0.9(첫 배포)"""
import hashlib, os, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
VER = 'v0.9'
NAME = 'Settlers.nds'
ORIG_MD5 = 'cdc5067fd113748f5279d8e4f1a32b50'
SRC = os.path.join(ROOT, 'work', 'orig', 'Settlers.nds'); OUT = os.path.join(ROOT, 'work', 'build', 'Settlers_kr.nds')
PKG = 'SettlersDS_KR_' + VER
DIST = os.path.join(ROOT, 'dist', PKG)
PATCH = PKG + '.xdelta'
XDELTA = r'C:\claude\utils\xdelta.exe'


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''):
            h.update(b)
    return h.hexdigest()


README = """더 세틀러 (The Settlers, NDS 유럽판) 한글 패치 {ver}
==========================================

1개의 롬 파일 {name} 에
패치하시면 됩니다.

원본md5 : {src}
패치md5 : {dst}

입니다.


[ 적용 방법 ]

1. 원본 .nds 파일 이름을 {name} 으로 바꾸고, 이 패치 묶음과 한 폴더에 둡니다.
2. 「패치적용.bat」 을 실행합니다.
3. 배치가 원본 MD5 를 먼저 확인하고, 끝난 뒤 결과 MD5 까지 검사합니다.
   원본은 .bak 으로 남겨 둡니다.


[ 바뀌는 것 ]

■ 게임 안 글 전부 한국어
  - 메뉴·메시지·건물·물자·직업 이름, 임무 일지(챕터 1~10), 도움말, 지도 이름(로딩 화면 포함)
■ 본체 언어와 상관없이 항상 한국어로 나옵니다.
  - 처음 언어 선택 화면에서 어느 나라를 골라도 한국어입니다.
■ 첫 임무 일지가 원판(영어판)에서 독일어로 들어 있던 것을 한국어로 옮겼습니다.
■ 원판 버그 하나 고침: 칸이 좁아 「...」 로 자를 때, 아주 짧은 글이면
  엉뚱한 메모리를 덮어쓰던 문제


[ 알려진 사항 ]

■ 언어 선택 화면은 영국 국기 자리가 태극기·「한국어」 입니다. 나머지 국기·언어 이름과 타이틀 로고는 원문 그대로입니다.
■ 원본으로 만든 세이브스테이트를 불러오면 원본 상태로 돌아갑니다. 새로 부팅하세요.
"""

BAT = r"""@echo off
setlocal
set NAME={name}
set PATCH={patch}
set SRCMD5={src}
set DSTMD5={dst}

echo.
echo  ==============================================
echo    The Settlers ^(NDS Europe^) Korean Patch {ver}
echo  ==============================================
echo.

if not exist "%NAME%" (
  echo  [!] "%NAME%" 파일이 이 폴더에 없습니다.
  echo      원본 .nds 와 같은 폴더에 두고 실행하세요.
  goto END
)
if not exist "%~dp0xdelta.exe" (
  echo  [!] xdelta.exe 가 없습니다. 패치 묶음을 그대로 풀고 실행하세요.
  goto END
)

echo  [1/3] 원본 검사 중...
set HASH=
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%NAME%" MD5') do (
  if not defined HASH set HASH=%%H
)
set HASH=%HASH: =%

if /I "%HASH%"=="%DSTMD5%" (
  echo.
  echo  [!] 이미 이 버전의 한글 패치가 적용된 파일입니다.
  goto END
)
if /I not "%HASH%"=="%SRCMD5%" (
  echo.
  echo  [!] 원본 MD5 가 다릅니다. 패치하지 않고 중단합니다.
  echo      필요 : %SRCMD5%
  echo      현재 : %HASH%
  goto END
)

echo  [2/3] 패치 적용 중...
"%~dp0xdelta.exe" -d -f -s "%NAME%" "%~dp0%PATCH%" "%NAME%.kr"
if errorlevel 1 (
  echo  [!] 패치에 실패했습니다.
  if exist "%NAME%.kr" del "%NAME%.kr"
  goto END
)

echo  [3/3] 결과 검사 중...
set HASH2=
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%NAME%.kr" MD5') do (
  if not defined HASH2 set HASH2=%%H
)
set HASH2=%HASH2: =%

if /I not "%HASH2%"=="%DSTMD5%" (
  echo  [!] 결과 MD5 가 다릅니다. 원본은 그대로 두고 중단합니다.
  del "%NAME%.kr"
  goto END
)

move /y "%NAME%" "%NAME%.bak" >nul
move /y "%NAME%.kr" "%NAME%" >nul
echo.
echo  [OK] 한글 패치 완료. 원본은 "%NAME%.bak" 으로 남겨 두었습니다.

:END
echo.
pause
endlocal
"""


def write_cp949(path, text):
    data = text.replace('\r\n', '\n').replace('\n', '\r\n').encode('cp949')
    with open(path, 'wb') as f:
        f.write(data)


def main():
    src_md5, dst_md5 = md5(SRC), md5(OUT)
    assert src_md5 == ORIG_MD5, src_md5
    if os.path.isdir(DIST): shutil.rmtree(DIST)
    os.makedirs(DIST)
    patch = os.path.join(DIST, PATCH)
    subprocess.run([XDELTA, '-e', '-9', '-f', '-s', SRC, OUT, patch], check=True)
    shutil.copyfile(XDELTA, os.path.join(DIST, 'xdelta.exe'))
    chk = os.path.join(ROOT, 'work', 'dist_check.nds')
    subprocess.run([XDELTA, '-d', '-f', '-s', SRC, patch, chk], check=True)
    ok = md5(chk) == dst_md5
    os.remove(chk)
    if not ok:
        raise SystemExit('⛔ xdelta 되짚기 결과가 패치본과 다르다')
    v = dict(ver=VER, name=NAME, patch=PATCH, src=src_md5, dst=dst_md5)
    write_cp949(os.path.join(DIST, 'readme.txt'), README.format(**dict(v, src=src_md5.upper(), dst=dst_md5.upper())))
    write_cp949(os.path.join(DIST, '패치적용.bat'), BAT.format(**v))
    z = os.path.join(ROOT, 'dist', PKG + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(DIST)): zf.write(os.path.join(DIST, f), PKG + '/' + f)
    print('✅ %s\n   xdelta %d B · 원본md5 %s · 패치md5 %s · 되짚기 일치\n   zip %s md5 %s'
          % (DIST, os.path.getsize(patch), src_md5.upper(), dst_md5.upper(), z, md5(z).upper()))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
