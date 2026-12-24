# 사장님 AI 노출 30일 실행표

업종과 지역을 고르면, 그 지역 사람들이 AI에게 묻는 질문과 AI가 인용하는 출처를 모아
"이번 주 할 일" 체크리스트와 소개글 제목 템플릿으로 바꿔주는 서비스입니다.
브랜드 이름 입력은 없습니다. 점수를 매기는 점검 화면이 아니라, 할 일을 주는 실행표입니다.

- 배포: https://youngrae-debug.github.io/sajangnim-ai-30days/
- 데이터 출처: GenRank.com (화면에 "출처: GenRank.com", 측정 주, 조합별 원본 페이지 링크 표기)
- 현재 상태: 실데이터 수집 완료 — 업종 5개(치과·피부과·미용실·미술학원·동물병원) × 지역 조합 30개.
  질문은 지역별 측정값, 출처 비중은 업종 전체(전국) 최근 4주 측정값입니다.
  체크리스트와 제목 템플릿은 그 측정값에서 만든 제안이며, 노출을 보장하지 않습니다.
- 조합별 주소: 조합 30개가 각각 따로 열리는 정적 페이지로 있습니다.
  예: https://youngrae-debug.github.io/sajangnim-ai-30days/combo/services-health-dental-busan/
  (`?industry=치과&region=부산광역시` 쿼리 주소도 그대로 동작합니다.)
- 첫 화면: 클릭 없이 부산광역시 치과 실제 결과(질문·출처·체크리스트)와
  다른 업종 평균과 비교한 ‘발견’ 한 줄을 바로 보여줍니다.
- 원본 링크: 질문·출처 항목마다 GenRank.com 원본 페이지 링크가 붙어 있습니다.
- 발견 카드: 업종 출처 비중을 다른 업종 평균·순위(5개 업종 중 몇 위)·2위와의 격차까지
  계산해 보여주고, 발견 한 줄을 복사해 알릴 수 있습니다.
- 결과 후 이어서 할 일: 질문·출처 1위·제목을 묶은 소개글 초안을 화면에서 만들어 복사할 수 있고,
  체크 진행과 다음 측정일 확인 예약이 기기에 저장돼 다음 주에 이어서 확인할 수 있습니다.
- 빈 결과·느린 응답·오류 안내: 로딩이 느리면 진행 안내, 실패하면 다시 시도 버튼,
  수집 전 조합은 빈 화면 대신 다른 조합 안내를 보여줍니다.

## 쓴 GenRank API (base https://www.genrank.com/api/v2, language=ko)

| 경로 | 용도 |
|---|---|
| `GET /regions` | 지역 공개 목록에서 업종별 지역 조합 확인 |
| `GET /categories?q=<업종>` | 검색어로 카테고리 키 확정 (키를 추측하지 않음) |
| `GET /categories/{key}/graph` | AI가 인용하는 출처 도메인·유형과 측정 기간(window) |
| `GET /questions/{leaf}--{region}/results?region_id=` | 지역 질문 문장과 측정 주(week_start) |

- 한도: 분당 10회 / 일 100회 / 월 1,000회. 수집기는 요청 사이 6.5초 간격을 둡니다.
- 구조: GitHub Actions가 주 1회(월요일 01:00 KST) API를 수집해 `data/latest.json`을 만들고,
  `scripts/build_site.py`가 첫 화면과 조합별 정적 페이지 30개·sitemap.xml·robots.txt를
  미리 렌더링해 GitHub Pages로 배포합니다. 검색 엔진과 심사 도구가 스크립트 실행 없이도
  실제 결과와 원본 링크를 읽을 수 있습니다.
- API 키: GitHub Secrets `GENRANK_API_KEY`에만 보관. 코드·저장소·브라우저에 넣지 않습니다.
  키가 없으면 수집은 건너뛰고 샘플 데이터 화면이 유지됩니다.

## 로컬 실행

```bash
cd genrank-sajangnim-ai
python3 -m http.server 8000
# http://localhost:8000
```

AI 코딩 도구 사용: Muse (설계·코드 작성·검증). 기획·검수와 제출은 직접 했습니다.
