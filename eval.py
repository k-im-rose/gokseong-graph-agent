"""5단계: 확인 문항 8건을 바꾸기 전/후 그래프에 넣어 단계별로 점검한다.

LLM을 부르지 않는 두 단계만 자동으로 잰다.
  ① 색인  그래프에 필요한 사실이 있는가
  ② 검색  에이전트가 모은 근거에 필요한 사실이 들어왔는가
③ 생성(답이 맞는가)은 LLM 키로 답을 만든 뒤 사람이 읽고 판정한다 (output/eval_results.md 의 빈 칸).

정답(기대 사실)은 모두 위키 원문(문서 80건)에서 직접 확인한 것이다. 각 사실은 '한 삼중항 글자 안에 이 낱말들이 모두 있다'로 판정한다.
사용: .venv/bin/python eval.py
"""
import json

from agent import ask, fmt, get_kg

PEOPLE_Q4 = {"나홍진", "홍경표", "김선민", "김창호", "곽도원"}  # 곡성 문서에서 2016년에 두 곳 이상 수상이 확인된 관련 인물

QUESTIONS = [
    {"id": 1, "kind": "바꾸기 전에도 가능", "q": "곡성이 2016년 청룡영화상에서 받은 상과 수상자는 누구인가요?",
     "facts": [("나홍진", "감독상", "청룡", "2016"), ("달파란", "음악상", "청룡", "2016"), ("장영규", "음악상", "청룡", "2016"),
               ("김선민", "편집상", "청룡", "2016"), ("쿠니무라 준", "남우조연상", "청룡", "2016"),
               ("쿠니무라 준", "인기스타상", "청룡", "2016")]},
    {"id": 2, "kind": "스키마 변경 필요", "q": "2016년 청룡영화상 수상자는 누구인가요?",
     "facts": [("나홍진", "감독상", "청룡", "2016"), ("쿠니무라 준", "남우조연상", "청룡", "2016"), ("달파란", "음악상", "청룡", "2016"),
               ("장영규", "음악상", "청룡", "2016"), ("김선민", "편집상", "청룡", "2016"), ("박소담", "여우조연상", "청룡", "2016"),
               ("곽태용", "기술상", "청룡", "2016"), ("황효균", "기술상", "청룡", "2016")]},
    {"id": 3, "kind": "스키마 변경 필요", "q": "곡성에서 일광 역을 맡은 배우는 다른 영화에서 어떤 역을 맡았나요?",
     "facts": [("황정민", "일광"), ("황정민", "윤덕수"), ("황정민", "정청")]},
    {"id": 4, "kind": "스키마 변경 필요", "q": "곡성 관련 인물 중 2016년에 두 곳 이상의 시상식에서 상을 받은 사람은 누구인가요?",
     "people": PEOPLE_Q4},
    {"id": 5, "kind": "근거 없음 확인", "q": "곡성의 상영 시간과 관객 수는 얼마인가요?", "expect_none": True},
    {"id": 6, "kind": "바꾸기 전에도 가능", "q": "곡성의 감독은 누구인가요?", "facts": [("나홍진", "DIRECTED", "곡성")]},
    {"id": 7, "kind": "바꾸기 전에도 가능", "q": "곡성에서 전종구 역을 맡은 배우는 누구인가요?", "facts": [("곽도원", "전종구")]},
    {"id": 8, "kind": "스키마 변경 필요", "q": "곡성에서 외지인 역을 맡은 배우가 2016년에 받은 상은 무엇인가요?",
     "facts": [("쿠니무라 준", "외지인"), ("쿠니무라 준", "남우조연상", "2016"), ("쿠니무라 준", "인기스타상", "2016")]},
]


def has(lines, words):
    return any(all(w in ln for w in words) for ln in lines)


def main():
    out, md = [], ["# 확인 문항 점검 결과 (① 색인, ② 검색은 자동, ③ 생성은 사람이 판정)\n",
                    "정답은 위키 원문에서 직접 확인했습니다. ①은 그래프에 사실이 있는지, ②는 에이전트가 모은 근거에 들어왔는지입니다.\n",
                    "| # | 유형 | 질문 | 그래프 | ① 색인 | ② 검색 | 근거 수 | 에이전트 경로 | ③ 생성 판정(사람) |", "|---|---|---|---|---|---|---|---|---|"]
    for qd in QUESTIONS:
        for g in ("before", "after"):
            kg = get_kg(g)
            r = ask(qd["q"], g)
            ev = [fmt(t) for t in r.get("evidence", [])]
            allt = [fmt(t) for t in kg.triples]
            if "facts" in qd:
                n = len(qd["facts"])
                idx = sum(has(allt, f) for f in qd["facts"])
                ret = sum(has(ev, f) for f in qd["facts"])
                s1, s2 = f"{idx}/{n}", f"{ret}/{n}"
                missing = [" ".join(f) for f in qd["facts"] if not has(ev, f)]
            elif "people" in qd:
                got = {row.split(":")[0] for row in r.get("table", [])}
                ok = got & qd["people"]
                s1 = "해당 없음"
                s2 = f"집계 {len(ok)}/{len(qd['people'])}명 맞음, 틀린 사람 {sorted(got - qd['people'])}"
                missing = sorted(qd["people"] - got)
            else:
                s1 = "해당 없음"
                s2 = "근거 없음으로 처리 (맞음)" if r["status"] == "none" else "근거를 찾았다고 함 (틀림)"
                missing = []
            path = " → ".join(x.split(":")[0] for x in r["trace"])
            md.append(f"| {qd['id']} | {qd['kind']} | {qd['q']} | {'전' if g == 'before' else '후'} | {s1} | {s2} | {len(ev)} | {path} |  |")
            out.append({"id": qd["id"], "graph": g, "question": qd["q"], "index": s1, "retrieval": s2, "missing_in_evidence": missing,
                        "trace": r["trace"], "table": r.get("table", []), "evidence": ev[:30], "answer": r["answer"]})
    open("output/eval_results.md", "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump(out, open("output/eval_results.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(md))
    print()
    for o in out:
        if o["missing_in_evidence"]:
            print(f"[{o['id']}-{o['graph']}] 근거에 빠진 것:", o["missing_in_evidence"])


if __name__ == "__main__":
    main()
