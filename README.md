# 더 세틀러 (The Settlers, NDS 유럽판) 한글 패치

닌텐도 DS 「The Settlers」 유럽판(원본 md5 `CDC5067FD113748F5279D8E4F1A32B50`)을 한국어로 옮기는 패치입니다.

## 받기
[Releases](../../releases) 에서 `SettlersDS_KR_v0.9.zip` 을 받아 안의 readme.txt 대로 적용하세요.

## 바뀌는 것
- 게임 안 글 전부 한국어(메뉴·메시지·건물·물자·직업 이름, 임무 일지, 도움말, 지도 이름)
- 본체 언어와 상관없이 항상 한국어 · 언어 선택 화면의 영국 국기 자리는 태극기·「한국어」
- 원판 버그 고침: 글을 «...» 로 자를 때 아주 짧은 글이면 메모리를 덮어쓰던 문제

## 만들기
`python tools/build.py` — 원본 롬(`work/orig/Settlers.nds`)은 저장소에 없습니다. 직접 준비하세요.
- 글꼴: 갈무리7·갈무리9 (Galmuri, SIL OFL)
