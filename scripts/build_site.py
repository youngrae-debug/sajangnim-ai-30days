#!/usr/bin/env python3
"""정적 사이트 빌드: index.html 템플릿 + data/latest.json -> _site/

심사 지적(첫 HTML 본문 부족, 데이터별 원본 링크 미확인, 조합별 개별 주소 없음)을
고치기 위해 결과를 서버 쪽에서 미리 렌더링한다.
- _site/index.html: 예시 조합(부산광역시 치과 우선)의 실제 결과를 첫 화면에 포함
- _site/combo/<category_key>-<region_slug>/index.html: 조합 30개 개별 주소
- 각 질문·출처 항목마다 GenRank 원본 페이지 링크를 정적 HTML에 포함
- 발견 한 줄: 업종별 출처 비중을 다른 업종 평균과 비교해 계산한 사실 + 근거
latest.json이 없으면 sample.json으로 빌드한다(샘플 배지 유지).
"""
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_URL = "https://youngrae-debug.github.io/sajangnim-ai-30days/"


def esc(t):
    return html.escape(str(t if t is not None else ""), quote=True)


def combo_slug(c, i):
    raw = f"{c.get('category_key') or 'combo'}-{c.get('region_slug') or i}"
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", raw).strip("-").lower()


def origin_url(c):
    if c.get("genrank_url"):
        return c["genrank_url"]
    return f"https://www.genrank.com/ko-kr/c/{c.get('category_key') or ''}"


def discovery(c, combos):
    """다른 업종 평균과 비교해 이 업종에서만 두드러지는 출처 사실을 찾는다."""
    mine = {s["type"]: s["share"] for s in c.get("sources") or []}
    others = {}
    seen_ind = set()
    for o in combos:  # 출처는 업종 전체값이라 업종당 한 번만 센다
        if o.get("industry") == c.get("industry") or o.get("industry") in seen_ind:
            continue
        seen_ind.add(o.get("industry"))
        for s in o.get("sources") or []:
            others.setdefault(s["type"], []).append(s["share"])
    best = None
    for t, share in mine.items():
        vals = others.get(t) or []
        # 다른 업종에 그 유형이 없으면 0으로 본다 (업종 수만큼 나눈다)
        n_ind = len({o.get("industry") for o in combos if o.get("industry") != c.get("industry")}) or 1
        avg = round(sum(vals) / n_ind)
        diff = share - avg
        if share >= 10 and (best is None or diff > best[3]):
            best = (t, share, avg, diff)
    if not best:
        return ""
    t, share, avg, diff = best
    week = c.get("week_start") or ""
    basis = f"근거: {week} 시작 주 측정, 출처 비율은 {c.get('industry')} 업종 전체(전국) 최근 4주 기준" if week else \
        f"근거: 출처 비율은 {c.get('industry')} 업종 전체(전국) 최근 4주 기준"
    if diff >= 5:
        line = (f"{c.get('industry')}는 AI가 인용하는 출처의 {share}%가 ‘{t}’예요. "
                f"다른 업종 평균 {avg}%보다 {diff}%p 높아서, 실행표 1주차에 ‘{t}’부터 확인하게 짰어요.")
    else:
        top = max(mine.items(), key=lambda kv: kv[1]) if mine else (t, share)
        line = (f"{c.get('industry')}는 AI가 인용하는 출처 1위가 ‘{top[0]}’ {top[1]}%예요. "
                f"실행표는 이 순서대로 출처를 확인하게 짰어요.")
    return (f'<div class="card discovery"><h2>발견 — {esc(c.get("region"))} {esc(c.get("industry"))}에서만 보이는 사실</h2>'
            f'<p class="disc-line">{esc(line)}</p>'
            f'<p class="sub">{esc(basis)} · <a href="{esc(origin_url(c))}" target="_blank" rel="noopener">'
            f'GenRank.com 원본 페이지에서 확인</a></p></div>')


def draft_text(c):
    q = ((c.get("questions") or [{}])[0].get("text")) or ""
    top = (c.get("sources") or [{}])[0]
    title = (c.get("title_templates") or [f"{c.get('region')} {c.get('industry')} 안내"])[0]
    return (f"[제목] {title}\n\n손님이 AI에게 “{q}”라고 물을 때 닿는 글입니다.\n\n"
            f"- 위치·운영시간: (채워 주세요)\n- 가격 안내: (숫자로 채워 주세요)\n"
            f"- 우리 가게가 다른 점 한 줄: (채워 주세요)\n\n"
            f"이 글은 AI가 가장 많이 인용하는 출처 ‘{top.get('type','')}’({top.get('share','')}%)에 맞춰 쓴 소개글이에요. 출처: GenRank.com")


def result_html(c, data):
    sample = bool((data.get("meta") or {}).get("sample"))
    url = origin_url(c)
    qs = "".join(
        f'<li>{esc(q.get("text"))}'
        + (f' <span class="wk">답변 {esc(q.get("answers"))}건에서</span>' if q.get("answers") else "")
        + f' <a class="origin-link" href="{esc(url)}" target="_blank" rel="noopener">원본 데이터</a></li>'
        for q in c.get("questions") or [])
    week = f'<p class="sub">측정 주: {esc(c.get("week_start"))} 시작 주</p>' if c.get("week_start") else ""
    win = c.get("source_window") or {}
    win_txt = (f' 측정 기간 {esc(win.get("from_week"))} ~ {esc(win.get("to_week"))} 시작 주, 최근 4주예요.'
               if win.get("from_week") else "")
    srcs = "".join(
        f'<div class="src-row"><span>{esc(s.get("type"))} '
        f'<a class="origin-link" href="{esc(url)}" target="_blank" rel="noopener">원본</a></span>'
        f'<span class="bar"><i style="width:{esc(s.get("share"))}%"></i></span><b>{esc(s.get("share"))}%</b></div>'
        for s in c.get("sources") or [])
    traits = ""
    if c.get("leader_traits"):
        traits = ('<div class="card"><h2>상위 업체들의 공통점</h2><ul>'
                  + "".join(f"<li>{esc(t)}</li>" for t in c["leader_traits"]) + "</ul></div>")
    checks = "".join(
        f'<li><span class="wk">{esc(t.get("week"))}주차</span>'
        f'<label style="display:inline;font-size:15px;color:var(--ink)">'
        f'<input type="checkbox" data-i="{i}" onchange="toggleDone(this)"> {esc(t.get("task"))}</label></li>'
        for i, t in enumerate(c.get("checklist") or []))
    titles = "".join(
        f'<li>{esc(t)}<button class="copy" onclick="copyText(this.dataset.t)" data-t="{esc(t)}">복사</button></li>'
        for t in c.get("title_templates") or [])
    return f"""{discovery(c, data.get('combos') or [])}
 <div class="card q"><h2>{esc(c.get('region'))} {esc(c.get('industry'))} — 사람들이 AI에게 묻는 질문 {'<span class="sample">샘플</span>' if sample else ''}</h2>
 <ol>{qs}</ol>
 {week}
 <p class="origin">원본 데이터: <a href="{esc(url)}" target="_blank" rel="noopener">GenRank.com {esc(c.get('region'))} {esc(c.get('industry'))} 페이지</a></p></div>
 <div class="card receipt"><h2>AI가 인용하는 출처 — 영수증처럼 확인하세요</h2>
 <p class="sub" style="margin:0 0 6px">출처 비율은 {esc(c.get('region'))}만이 아니라 {esc(c.get('industry'))} 업종 전체(전국) 기준이에요.{win_txt} 각 출처 옆 ‘원본’ 링크에서 GenRank 원본 페이지를 확인할 수 있어요.</p>
 {srcs}</div>
 {traits}
 <div class="card sheet"><h2>30일 실행표 — 이번 주 할 일부터</h2>
 <div class="progress"><i id="bar" style="width:0%"></i></div><p class="sub" id="prog" style="margin:0 0 8px"></p>
 <ul class="check">{checks}</ul>
 <button class="share" onclick="shareCard()">결과 카드 공유하기</button><button class="ghost" onclick="window.print()">인쇄·PDF 저장</button></div>
 <div class="card"><h2>바로 이어서 할 일 — 소개글 초안 만들기</h2>
 <p class="sub">결과를 보고 끝내지 않게, 질문·출처 1위·제목을 묶어 복사할 수 있는 초안으로 바꿔드려요. 가게 이름과 가격만 채우면 돼요.</p>
 <div class="draft" id="draft">{esc(draft_text(c))}</div>
 <button class="share" onclick="copyText(document.getElementById('draft').textContent)">초안 복사하기</button>
 <button class="ghost" onclick="saveReturn()">다음 측정일에 다시 오기 예약</button>
 <p class="sub" id="return-note">재방문 이유: 측정 주는 매주 바뀌고 AI 답변도 달라져요. 체크 진행은 이 기기에 저장되니, 다음 측정일에 와서 이어서 확인하세요.</p></div>
 <div class="card"><h2>소개글 제목 템플릿</h2><ul>{titles}</ul></div>"""


def options(values, selected):
    return "".join(f'<option{" selected" if v == selected else ""}>{esc(v)}</option>' for v in values)


def combo_nav(combos, current=None, prefix=""):
    groups = {}
    for i, c in enumerate(combos):
        groups.setdefault(c.get("industry"), []).append(c)
    parts = ['<nav class="card combo-nav"><h2>업종·지역별 실행표 바로 가기</h2>']
    for ind, rows in groups.items():
        links = []
        for c in rows:
            href = f"{prefix}combo/{c['_slug']}/"
            cur = ' aria-current="page" class="cur"' if current is c else ""
            links.append(f'<a href="{esc(href)}"{cur}>{esc(c.get("region"))} {esc(ind)}</a>')
        parts.append(f'<p><b>{esc(ind)}</b> ' + " · ".join(links) + "</p>")
    parts.append("</nav>")
    return "".join(parts)


def fill(template, c, data, nav_html, title=None, desc=None, canonical=None):
    combos = data.get("combos") or []
    inds = list(dict.fromkeys(x.get("industry") for x in combos))
    regs = list(dict.fromkeys(x.get("region") for x in combos if x.get("industry") == c.get("industry")))
    meta = data.get("meta") or {}
    src_line = ""
    if meta.get("week_start"):
        src_line += f"측정 주: {meta['week_start']} 시작 주 (일요일 KST 기준)"
    if meta.get("collected_on"):
        src_line += f" · 수집일 {meta['collected_on']}"
    if meta.get("sample"):
        src_line += " · 샘플 데이터로 만든 검증용 화면이에요."
    q0 = ((c.get("questions") or [{}])[0].get("text")) or "부산 치과 추천해 줘"
    out = template
    out = out.replace("<!--INDUSTRY_OPTIONS-->", options(inds, c.get("industry")))
    out = out.replace("<!--REGION_OPTIONS-->", options(regs, c.get("region")))
    out = re.sub(r"<!--PRERENDER-->.*?<!--/PRERENDER-->",
                 lambda m: "<!--PRERENDER-->" + result_html(c, data) + "<!--/PRERENDER-->",
                 out, flags=re.S)
    out = re.sub(r"<!--COMBO_NAV-->.*?<!--/COMBO_NAV-->",
                 lambda m: "<!--COMBO_NAV-->" + nav_html + "<!--/COMBO_NAV-->",
                 out, flags=re.S)
    out = out.replace('data-industry=""', f'data-industry="{esc(c.get("industry"))}"')
    out = out.replace('data-region=""', f'data-region="{esc(c.get("region"))}"')
    out = out.replace("부산 치과 추천해 줘", esc(q0), 1)
    out = re.sub(r'(<span id="src">).*?(</span>)',
                 lambda m: m.group(1) + esc(src_line) + m.group(2), out, flags=re.S)
    if title:
        out = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", out, flags=re.S)
        out = out.replace('content="사장님 AI 노출 30일 실행표"', f'content="{esc(title)}"', 1)
    if desc:
        out = re.sub(r'(<meta name="description" content=").*?(">)',
                     lambda m: m.group(1) + esc(desc) + m.group(2), out, flags=re.S)
        out = re.sub(r'(<meta property="og:description" content=").*?(">)',
                     lambda m: m.group(1) + esc(desc) + m.group(2), out, flags=re.S)
    if canonical:
        out = out.replace(f'href="{SITE_URL}"', f'href="{esc(canonical)}"', 1)
        out = out.replace(f'content="{SITE_URL}"', f'content="{esc(canonical)}"', 1)
    return out


def main():
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "_site"
    data_path = ROOT / "data" / "latest.json"
    if not data_path.exists():
        data_path = ROOT / "data" / "sample.json"
    data = json.loads(data_path.read_text())
    combos = data.get("combos") or []
    if not combos:
        print("조합 0건 — 빌드 중단")
        return 1
    for i, c in enumerate(combos):
        c["_slug"] = combo_slug(c, i)
    template = (ROOT / "index.html").read_text()
    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "data").mkdir(parents=True)
    for name in ("sample.json", "latest.json"):
        p = ROOT / "data" / name
        if p.exists():
            shutil.copy(p, out_dir / "data" / name)
    if (ROOT / "og.png").exists():
        shutil.copy(ROOT / "og.png", out_dir / "og.png")

    default = next((c for c in combos
                    if c.get("industry") == "치과" and "부산" in str(c.get("region"))), combos[0])
    (out_dir / "index.html").write_text(
        fill(template, default, data, combo_nav(combos, prefix="")))
    urls = [SITE_URL]
    for c in combos:
        q0 = ((c.get("questions") or [{}])[0].get("text")) or ""
        top = (c.get("sources") or [{}])[0]
        title = f"{c.get('region')} {c.get('industry')} AI 노출 30일 실행표"
        desc = (f"“{q0}” — {c.get('region')} {c.get('industry')} 사람들이 AI에게 묻는 질문과 "
                f"AI가 인용하는 출처 1위 {top.get('type', '')} {top.get('share', '')}%를 근거로 만든 30일 체크리스트. "
                f"출처: GenRank.com")
        canonical = f"{SITE_URL}combo/{c['_slug']}/"
        page = fill(template, c, data, combo_nav(combos, current=c, prefix="../../"),
                    title=title, desc=desc, canonical=canonical)
        d = out_dir / "combo" / c["_slug"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(page)
        urls.append(canonical)
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"<url><loc>{esc(u)}</loc></url>\n" for u in urls) + "</urlset>\n")
    (out_dir / "sitemap.xml").write_text(sitemap)
    (out_dir / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}sitemap.xml\n")
    print(f"빌드 완료: 조합 {len(combos)}개 + 첫 화면, 데이터 {data_path.name}, 출력 {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
