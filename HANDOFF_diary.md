# 시황 일기 탭 (2026-12-17)

## 한 일
코스피·코스닥·나스닥·S&P 500 일봉 4개를 같은 시간축으로 겹쳐 보고, 그날의 시황 기록을 말풍선으로 연다.

| 파일 | 내용 |
|---|---|
| `docs/diary.html` | 화면 (지표 켜고 끄기, 크게 보기, 밝게/어둡게, 원문 잠금) |
| `docs/diary/notes.json` | 기록. 하루 1건, 손으로 고쳐도 됨 |
| `docs/diary/index_daily.json` | 지수 4개 일봉 (자동 갱신, 손대지 않음) |
| `docs/diary/lock.json` | 원문 잠금 파일 (비밀번호를 만든 뒤 생김) |
| `docs/diary/raw/날짜.json` | 잠근 원문 |
| `screener/diary_index.py`, `.github/workflows/diary.yml` | 지수 갱신. 평일 18:10, 화~토 07:10 |
| `screener/diary_raw.py` | 원문 잠그기 |
| `docs/index.html` | 시황 일기 버튼 1개 추가 |

## 기록 추가
`notes.json` 배열 끝에 `{date,title,score,mood,summary,keywords,source}` 하나를 더 넣고 커밋. **원문(raw)은 넣지 않는다 — 저장소가 공개다.**

- Jin이 점수를 말하지 않은 날은 `score`를 빼고 넣는다 (목록에 –/10으로 나옴). 유료방·사람 이름은 잠근 원문에만 둔다.
- 2026-12-23, 2026-12-24 기록 추가. 다음 할 일: 시황 대화가 있는 날마다 같은 방식으로 추가

## 원문
1. 처음 한 번: `diary.html?setup=1` 에서 Jin이 비밀번호를 만들고, 나온 내용을 `docs/diary/lock.json` 으로 저장·커밋
2. 원문 추가: `python -m screener.diary_raw 2026-12-17 "원문.md"` → `docs/diary/raw/2026-12-17.json` 커밋 (비밀번호 필요 없음)
- 한 번 열면 그 기기에서 1시간 유지. 비밀번호를 바꾸면(잠금 파일 교체) 예전 원문은 다시 잠가야 열린다.

## 지표
Jin의 트레이딩뷰 설정(2026-12-17 코스피 화면)과 값 대조 완료. 넣지 않은 것: Fearzone, 엔벨로프 터치 점, 대시보드 판정표, MFI(지수 거래량 없음), 손으로 그린 선.

## 점검
`python tests/test_diary_index.py`

## 되돌리기
`git revert` 로 이 작업 커밋을 되돌리고 push
