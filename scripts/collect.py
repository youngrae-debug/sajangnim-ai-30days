#!/usr/bin/env python3
"""GenRank API 주 1회 수집 -> data/latest.json 생성 (화면 스키마와 동일).

키: 환경변수 GENRANK_API_KEY 로만 읽는다 (GitHub Secrets). 없으면 샘플 유지.
한도: 분당 10회 / 일 100회 / 월 1000회 (공식 문서). 요청 사이 6.5초 간격.
지역 질문 slug 규칙: {leaf}--{region} (공식 문서 Regional index).
실행표(체크리스트/제목)는 GenRank 측정값이 아니라, 질문·출처에서 만든 우리 제안이다.
API 문서: https://www.genrank.com/data/api (base https://www.genrank.com/api/v2)
"""
import datetime, json, os, sys, time, urllib.request, urllib.parse, urllib.error
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
ROOT = Path(__file__).resolve().parent.parent
# 업종 후보는 검색어로만 두고, 카테고리 키는 API 응답(/categories?q= 검색 결과 +
# /regions 공개 목록)으로 확인해 고른다. 키를 추측해 적지 않는다.
TARGET_TERMS = [("치과", ["치과"]), ("피부과", ["피부과"]),
                ("미용실", ["미용실", "헤어살롱"]), ("학원", ["학원"]),
                ("동물병원", ["동물병원"])]
MAX_REGIONS = 6  # 업종당 지역 수 (호출 한도: 일 100회 안에서)
REQUEST_GAP_SEC = 6.5
_last_call = 0.0

def get(path, key, **params):
    global _last_call
    wait = REQUEST_GAP_SEC - (time.time() - _last_call)
    if wait > 0:
        time.sleep(wait)
    params.setdefault("language", "ko")
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
    _last_call = time.time()
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

TYPE_KO = {"directory": "지도·플레이스", "blog": "블로그·카페", "news": "뉴스·전문지",
           "official": "공식 홈페이지", "review": "후기 플랫폼", "shopping": "쇼핑",
           "video": "영상", "social": "소셜", "portal": "포털", "media": "언론·미디어",
           "community": "커뮤니티", "forum": "커뮤니티", "wiki": "위키",
           "government": "공공기관", "education": "교육기관", "marketplace": "쇼핑몰",
           "booking": "예약 플랫폼", "map": "지도·플레이스", "other": "기타"}

def source_shares(graph):
    by_type, total = {}, 0
    for d in (graph.get("sources") or {}).get("domains") or []:
        n = int(d.get("answers") or 0)
        t = TYPE_KO.get(d.get("type"), "기타")  # 모르는 영어 타입은 화면에 그대로 내지 않는다
        by_type[t] = by_type.get(t, 0) + n
        total += n
    if not total:
        return []
    rows = [{"type": t, "share": round(n * 100 / total)} for t, n in by_type.items()]
    return sorted(rows, key=lambda x: -x["share"])[:6]

def make_checklist(region, industry, question_text, sources):
    # 30일 실행표답게 주 3개씩 12개. 출처 순위를 실행 순서로 바꾼다.
    src = [s["type"] for s in sources] or ["소개글"]
    def nth(i):
        return src[min(i, len(src) - 1)]
    return [
        {"week": 1, "task": f"소개글 제목을 고객 질문 문장으로 교체: {question_text}"},
        {"week": 1, "task": f"{region} {industry} 기본 정보(운영시간·위치·가격 안내) 빈칸 채우기"},
        {"week": 1, "task": f"가장 많이 인용된 출처({nth(0)})에서 우리 가게 정보가 맞는지 확인"},
        {"week": 2, "task": f"{nth(0)}에 같은 질문 표현을 쓴 글 1개 발행"},
        {"week": 2, "task": f"두 번째 출처({nth(1)})의 소개 문구에 지역명·업종명 넣기"},
        {"week": 2, "task": "가격·운영시간을 글 안에 숫자로 명시하기"},
        {"week": 3, "task": "후기 요청 문구에 지역명과 업종명을 자연스럽게 포함"},
        {"week": 3, "task": f"세 번째 출처({nth(2)})에 질문에 답하는 글 1개 추가"},
        {"week": 3, "task": "자주 묻는 질문 3개를 질문 문장 그대로 제목으로 정리"},
        {"week": 4, "task": "같은 질문으로 AI 답변 재확인하고 변화 기록"},
        {"week": 4, "task": "인용 출처 순위가 바뀌었는지 확인하고 다음 달 순서 정하기"},
        {"week": 4, "task": "효과 있던 글 1개를 골라 같은 형식으로 1개 더 쓰기"},
    ]

def make_titles(region, industry, question_text):
    q = question_text.rstrip("?.! ")
    return [f"{q}, 고르기 전 확인할 3가지",
            f"{region} {industry} 고를 때 먼저 볼 것",
            f"{region} {industry}, 상담 전 알아둘 것"]

def build_combo(industry, category_key, region_name, question_text, sources,
                region_slug="", week_start="", source_window=None):
    fallback = f"{region_name} {industry} 추천"
    # GenRank 원본 페이지: 지역 조합은 /c/{key}/r/{region_slug}, 전국은 /c/{key}
    genrank_url = f"https://www.genrank.com/ko-kr/c/{category_key}"
    if region_slug:
        genrank_url += f"/r/{region_slug}"
    return {
        "industry": industry, "category_key": category_key, "region": region_name,
        "region_slug": region_slug, "genrank_url": genrank_url,
        "week_start": week_start, "source_window": source_window or {},
        "questions": [{"text": question_text}] if question_text else [],
        "sources": sources,
        "checklist": make_checklist(region_name, industry, question_text or fallback, sources),
        "title_templates": make_titles(region_name, industry, question_text or fallback),
    }

def resolve_targets(key, regions):
    """검색어로 카테고리를 찾고, 지역 공개 목록에 있는 키만 확정한다."""
    published = {leaf.get("key") for r in regions for leaf in (r.get("leaves") or [])
                 if leaf.get("published")}
    targets, used = [], set()
    for label, terms in TARGET_TERMS:
        best = None
        for term in terms:
            cats = get("/categories", key, q=term, limit=50).get("categories") or []
            for c in cats:
                if c.get("key") not in published or c.get("key") in used:
                    continue
                if not (c.get("regional_questions") or 0):
                    continue
                kind = (c.get("match") or {}).get("kind")
                score = {"exact": 30, "name": 20, "question": 0}.get(kind, 0)
                if c.get("name_ko") == label:
                    score += 50
                elif term in (c.get("name_ko") or ""):
                    score += 10
                score += min(c.get("regional_questions") or 0, 20)
                if best is None or score > best[0]:
                    best = (score, c)
            if best:
                break
        if not best:
            print(f"업종 건너뜀 {label}: 지역 공개 카테고리를 API에서 찾지 못함")
            continue
        c = best[1]
        used.add(c["key"])
        industry = c.get("name_ko") or label
        print(f"업종 확정: {industry} -> {c['key']} (지역 질문 {c.get('regional_questions')}개)")
        targets.append({"industry": industry, "category_key": c["key"]})
    return targets

def collect(key):
    regions = (get("/regions", key).get("regions") or [])
    combos = []
    for t in resolve_targets(key, regions):
        graph = get(f"/categories/{t['category_key']}/graph", key)
        sources = source_shares(graph)
        window = graph.get("window") or {}
        pairs = [r for r in regions
                 for leaf in (r.get("leaves") or [])
                 if leaf.get("key") == t["category_key"] and leaf.get("published")]
        if not pairs:
            combos.append(build_combo(t["industry"], t["category_key"], "전국", "", sources,
                                      source_window=window))
            continue
        for r in pairs[:MAX_REGIONS]:
            slug = f"{t['category_key']}--{r.get('slug')}"
            try:
                res = get(f"/questions/{urllib.parse.quote(slug)}/results", key, region_id=r.get("id"))
                qtext = (res.get("question") or {}).get("text") or ""
                week_start = res.get("week_start") or ""
            except urllib.error.HTTPError as e:
                print(f"지역 질문 건너뜀 {slug}: HTTP {e.code}")
                continue
            combos.append(build_combo(t["industry"], t["category_key"],
                                      r.get("name_ko") or r.get("slug") or "지역", qtext, sources,
                                      region_slug=r.get("slug") or "", week_start=week_start,
                                      source_window=window))
    weeks = sorted({c["week_start"] for c in combos if c.get("week_start")})
    kst = datetime.timezone(datetime.timedelta(hours=9))
    return {"meta": {"sample": False, "source": "출처: GenRank.com",
                     "week_start": weeks[-1] if weeks else "",
                     "collected_on": datetime.datetime.now(kst).date().isoformat(),
                     "note": "질문은 지역별, 출처 비중은 업종 전체(전국) 최근 4주 기준 GenRank 측정값. 체크리스트·제목은 그로부터 만든 제안"},
            "combos": combos}

def main():
    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not key:
        print("GENRANK_API_KEY 없음 — 샘플 데이터 유지, 수집 건너뜀")
        return 0
    out = collect(key)
    if not out["combos"]:
        print("수집 결과 0건 — latest.json 쓰지 않음 (샘플 화면 유지)")
        return 1
    (ROOT / "data" / "latest.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"수집 완료: {len(out['combos'])}개 조합")
    return 0

if __name__ == "__main__":
    sys.exit(main())
