# 사장님 AI 노출 30일 실행표

업종과 지역을 고르면, 그 지역 사람들이 AI에게 묻는 질문과 AI가 인용하는 출처를 모아
"이번 주 할 일" 체크리스트와 소개글 제목 템플릿으로 바꿔주는 서비스입니다.
브랜드 이름 입력은 없습니다. 점검 화면이 아니라 실행표입니다.

- 데이터 출처: GenRank.com (화면에 "출처: GenRank.com" 표기)
- 구조: GitHub Actions가 주 1회 GenRank API를 수집해 정적 페이지를 생성하고 GitHub Pages로 배포
- API 키: GitHub Secrets `GENRANK_API_KEY`에만 보관. 코드·저장소·브라우저에 넣지 않음
- 현재 상태: 샘플 데이터로 만든 첫 버전 (수치는 예시, 실제 측정값 아님)

## 로컬 실행

```bash
cd genrank-sajangnim-ai
python3 -m http.server 8000
# http://localhost:8000
```

## 배포 단계 (사용자 GitHub 계정 필요)

1. GitHub 공개 저장소 생성 후 이 폴더 push
2. 저장소 Settings → Secrets → Actions에 `GENRANK_API_KEY` 등록 (GenRank에서 발급한 키, 채팅으로 보내지 않기)
3. Settings → Pages → Source를 GitHub Actions로 설정
4. Actions 탭에서 collect-and-deploy 수동 실행 1회로 확인

AI 코딩 도구 사용: Muse (설계·코드 작성·검증)
