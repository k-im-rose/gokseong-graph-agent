# 곡성 인물·수상 탐색 에이전트

한국 영화 위키 문서 80건에서 뽑은 지식 그래프의 스키마를 바꾸고(시상식 합치기, 회차와 연도 노드, 배역 노드), 바꾸기 전과 후에 같은 LangGraph 에이전트로 질문해 비교하는 프로젝트입니다. 자세한 내용은 [REPORT.md](REPORT.md)를 보세요.

## 실행

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build_graph.py     # 스키마 변경 (output/graph_after.json, change_report.md)
.venv/bin/python visualize.py       # 전/후 시각화 (output/*.html, 탭으로 보려면 output/index.html)
.venv/bin/python eval.py            # 확인 문항 8건 점검 (output/eval_results.md)
.venv/bin/python app.py             # 데모 화면 http://127.0.0.1:8770
```

답을 문장으로 받으려면 실행 전에 환경변수로 키를 넣으세요. 키는 저장소에 넣지 않습니다.

```bash
export OPENAI_API_KEY=...        # 또는 ANTHROPIC_API_KEY
export LLM_MODEL=...             # 선택
```

## 데이터 출처
- 문서와 미리 뽑은 삼중항: [88chacha/cinephile-agent-data](https://github.com/88chacha/cinephile-agent-data) (모두의연구소 교안 실습 데이터, 위키백과 CC BY-SA)
- `data/triples_prebuilt.json`, `data/cinephile_goldenset.json`은 위 저장소의 파일을 그대로 복사한 것입니다.
