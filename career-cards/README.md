# 진로 카드 뽑기

중3·고1 학생용 진로 탐색 웹앱. 생활 질문과 "둘 중 하나" 질문으로 흥미 유형(RIASEC)을 찾고, 적응형 질문 6개로 직무를 좁혀 **직무 카드 81장**과 **전공 66개**를 일치도 순으로 보여 준다. 빌드 없는 단일 HTML.

```bash
python3 -m http.server 8000        # http://localhost:8000
python3 tools/check_data.py        # 데이터 정합성
python3 tests/smoke.py             # 화면·상세 창 오류 (playwright 필요)
python3 tests/e2e_personas.py      # 가상 학생 설문 회귀 테스트
```

자세한 구조·알고리즘·작업 절차는 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).
