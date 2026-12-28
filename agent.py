"""4단계: LangGraph 에이전트. 바꾸기 전 그래프와 바꾼 뒤 그래프에 같은 코드를 쓴다.

흐름
  find_start  질문에서 시작 노드를 찾는다 (영화, 사람, 배역, 시상식 회차)
  route       local(한 홉) / path(여러 홉)을 나누고, 질문이 요구하는 관계를 뽑는다
  expand      시작 노드에서 반경만큼 걸으며 근거 삼중항을 모은다
  check       요구한 관계와 영화가 근거에 있는지 본다. 없으면 반경을 늘리고(deepen), 끝까지 없으면 근거 없음
  aggregate   '두 곳 이상' 같은 집계 질문이면 연도 노드를 따라 센다 (연도 노드가 없으면 못 센다)
  synthesize  근거로 답한다. 근거가 없으면 LLM을 부르지 않는다

LLM 키(OPENAI_API_KEY 또는 ANTHROPIC_API_KEY)가 없으면 문장 대신 근거 목록만 보여 준다.
사용: .venv/bin/python agent.py after "곡성에서 일광 역을 맡은 배우는 다른 영화에서 어떤 역을 맡았나요?"
"""
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from typing import Any, Dict, List, TypedDict

from langgraph.graph import END, StateGraph

GRAPH_FILES = {"before": "data/triples_prebuilt.json", "after": "output/graph_after.json"}
STRUCT_RELS = {"APPEARS_IN", "EDITION_OF", "IN_YEAR"}  # 걸음을 이어 주는 관계 (요구 관계가 없어도 따라간다)
MAX_RADIUS = 3
MAX_EVIDENCE = 160
UNSUPPORTED = ["상영 시간", "상영시간", "관객", "흥행", "수익", "제작비", "개봉일", "줄거리"]  # 그래프에 없는 정보


class KG:
    def __init__(self, path):
        raw = json.load(open(path, encoding="utf-8"))
        self.triples, seen = [], set()
        for t in raw:  # 완전히 같은 엣지는 한 번만
            k = (t["h"], t["r"], t["t"], json.dumps(t.get("props") or {}, ensure_ascii=False, sort_keys=True))
            if k not in seen:
                seen.add(k)
                self.triples.append(t)
        self.type = {}
        self.adj = defaultdict(list)
        chars = {t["h"]: t["t"] for t in self.triples if t["r"] == "APPEARS_IN"}  # 배역 -> 영화
        self.played = {(t["h"], chars[t["t"]]) for t in self.triples if t["r"] == "PLAYED" and t["t"] in chars}
        for i, t in enumerate(self.triples):
            self.type[t["h"]] = t["h_type"]
            self.type[t["t"]] = t["t_type"]
            self.adj[t["h"]].append(i)
            self.adj[t["t"]].append(i)

    def other(self, i, n):
        t = self.triples[i]
        return t["t"] if t["h"] == n else t["h"]


_CACHE: Dict[str, KG] = {}


def get_kg(name):
    if name not in _CACHE:
        _CACHE[name] = KG(GRAPH_FILES[name])
    return _CACHE[name]


def short(name, tp):
    if tp == "Character" and name.endswith(")") and " (" in name:
        return name[: name.rindex(" (")]
    return name


def fmt(t):
    p = t.get("props") or {}
    ps = (" " + ", ".join(f"{k}={v}" for k, v in p.items())) if p else ""
    return f"({t['h']}, {t['r']}, {t['t']}){ps}"


class State(TypedDict, total=False):
    graph: str
    question: str
    starts: List[str]
    year: str
    route: str
    required: List[str]
    need_film: bool
    is_count: bool
    radius: int
    evidence: List[Dict[str, Any]]
    table: List[str]
    trace: List[str]
    status: str
    answer: str
    used_llm: bool


# ------------------------------------------------------------------ 노드
def find_start(s: State) -> State:
    kg, q = get_kg(s["graph"]), s["question"]
    ym = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", q)
    year = ym.group(1) if ym else ""
    hits = []  # (키, 노드)
    for n, tp in kg.type.items():
        if tp in ("Year", "AwardEdition"):
            continue
        key = short(n, tp)
        if len(key) >= 2 and key in q:
            hits.append((key, n))
    hits = [(k, n) for k, n in hits if not any(k != k2 and k in k2 for k2, _ in hits)]  # 더 긴 이름에 포함된 이름은 뺀다
    films = [n for k, n in hits if kg.type[n] == "Film"]
    starts = []
    for k, n in hits:
        tp = kg.type[n]
        if tp == "Character":  # 영화 이름이 질문에 있으면 그 영화의 배역만
            f = n[n.rindex(" (") + 2:-1]
            if films and f not in films:
                continue
        if tp == "Award" and year and f"{n} {year}" in kg.type:
            starts.append(f"{n} {year}")  # 시상식 + 연도 -> 회차 노드 (바꾼 뒤 그래프에만 있음)
            continue
        starts.append(n)
    starts = list(dict.fromkeys(starts))
    for n in list(starts):  # 배역 노드는 소속 영화를 이미 담고 있으므로 같은 영화 시작 노드는 뺀다
        if kg.type[n] == "Character" and n[n.rindex(" (") + 2:-1] in starts:
            starts.remove(n[n.rindex(" (") + 2:-1])
    tr = list(s.get("trace", [])) + [f"find_start: 시작 노드 {starts if starts else '없음'}" + (f", 연도 {year}" if year else "")]
    return {"starts": starts, "year": year, "trace": tr, "radius": 0}


def route(s: State) -> State:
    q = s["question"]
    is_count = bool(re.search(r"두 곳|곳 이상|몇 곳|몇 번|몇 개", q))
    path = is_count or bool(re.search(r"다른|함께|모든|전부|외에|연도별|같은 해|누구", q))
    required = []
    if re.search(r"상|수상|받", q):
        required += ["WON_AT", "WON_AWARD"]
    if re.search(r"배역|역할|역을|역 |역이|역의|맡", q):
        required += ["PLAYED", "APPEARS_IN", "ACTED_IN"]
    if re.search(r"감독|연출", q):
        required += ["DIRECTED"]
    if re.search(r"출연|배우", q) and "PLAYED" not in required:
        required += ["ACTED_IN", "PLAYED"]
    if any(w in q for w in UNSUPPORTED):
        required = ["__NONE__"]  # 그래프에 없는 정보를 묻는 질문
    families = (1 if {"WON_AT"} & set(required) else 0) + (1 if {"PLAYED"} & set(required) else 0) + (1 if "DIRECTED" in required else 0)
    kg = get_kg(s["graph"])
    if families >= 2 or any(kg.type[n] == "Character" for n in s["starts"]):
        path = True  # 사람이나 배역을 거쳐 다른 사실로 건너가야 하는 질문
    need_film = bool(re.search(r"영화|출연작|작품", q)) and "다른" in q
    tr = list(s["trace"]) + [f"route: {'path' if path else 'local'}, 요구 관계 {sorted(set(required)) or '없음'}"
                              + (", 집계 질문" if is_count else "") + (", 다른 영화 필요" if need_film else "")]
    return {"route": "path" if path else "local", "required": sorted(set(required)), "need_film": need_film,
            "is_count": is_count, "radius": 2 if path else 1, "trace": tr}


def expand(s: State) -> State:
    kg = get_kg(s["graph"])
    allowed = set(s["required"]) | STRUCT_RELS if s["required"] else None
    seen_nodes, seen_edges, evidence = set(s["starts"]), set(), []
    frontier = list(s["starts"])
    for _ in range(s["radius"]):
        nxt = []
        for n in frontier:
            if kg.type[n] == "Film" and n not in s["starts"]:
                continue  # 영화는 도착점. 영화를 지나 출연진 전체로 퍼지지 않는다 (허브 노드를 지나면 엉뚱한 경로가 생김)
            for i in kg.adj[n]:
                t = kg.triples[i]
                if allowed is not None and t["r"] not in allowed:
                    continue
                if t["r"] == "ACTED_IN" and (t["h"], t["t"]) in kg.played:
                    continue  # 배역 노드가 이미 같은 사실을 담고 있으면 출연 엣지는 중복
                if i in seen_edges:
                    continue
                seen_edges.add(i)
                if len(evidence) < MAX_EVIDENCE:
                    evidence.append(t)
                m = kg.other(i, n)
                if m not in seen_nodes:
                    seen_nodes.add(m)
                    nxt.append(m)
        frontier = nxt
    tr = list(s["trace"]) + [f"expand(r={s['radius']}): 근거 삼중항 {len(evidence)}개"]
    return {"evidence": evidence, "trace": tr}


def check(s: State) -> str:
    kg = get_kg(s["graph"])
    ev = s["evidence"]
    if not s["starts"]:
        return "none"
    if s["required"] == ["__NONE__"] or not ev:
        return "none" if s["radius"] >= MAX_RADIUS else "deepen"
    rels = {t["r"] for t in ev}
    if not rels & (set(s["required"]) - STRUCT_RELS):
        return "none" if s["radius"] >= MAX_RADIUS else "deepen"
    if s["need_film"]:
        films = {n for t in ev for n in (t["h"], t["t"]) if kg.type[n] == "Film" and n not in s["starts"]}
        if not films:
            return "none" if s["radius"] >= MAX_RADIUS else "deepen"
    return "ok"


def deepen(s: State) -> State:
    return {"radius": s["radius"] + 1, "trace": list(s["trace"]) + [f"deepen: 반경 {s['radius']} -> {s['radius'] + 1}"]}


def aggregate(s: State) -> State:
    """집계 질문: 연도 노드(IN_YEAR)를 따라 사람별 수상 회차 수를 센다. 연도 노드가 없으면 셀 수 없다."""
    kg = get_kg(s["graph"])
    year = s.get("year", "")
    edition_year = {t["h"]: t["t"] for t in kg.triples if t["r"] == "IN_YEAR"}
    if not edition_year:
        return {"table": [], "trace": list(s["trace"]) + ["aggregate: 연도 노드가 없어 연도별로 셀 수 없음"]}
    film = next((n for n in s["starts"] if kg.type[n] == "Film"), None)
    people = set()
    cats = set()
    if film:
        for i in kg.adj[film]:
            t = kg.triples[i]
            if t["r"] in ("DIRECTED", "ACTED_IN") and t["t"] == film:
                people.add(t["h"])
            if t["r"] == "WON_AT" and t["h"] == film:
                cats.add((t["t"], t["props"].get("category")))
        for t in kg.triples:  # 영화 문서(출처)에 수상자로 이름이 나온 사람
            if kg.type[t["h"]] == "Person" and t.get("source", "").split(" (")[0] == film and t["r"] in ("WON_AT", "WON_AWARD"):
                people.add(t["h"])
    eds = defaultdict(set)
    for t in kg.triples:
        if t["r"] == "WON_AT" and t["h"] in people and kg.type[t["h"]] == "Person" and (not year or edition_year.get(t["t"]) == year):
            eds[t["h"]].add(t["t"])
    rows = sorted(eds.items(), key=lambda x: -len(x[1]))
    table = [f"{p}: {len(e)}곳 ({', '.join(sorted(e))})" for p, e in rows if len(e) >= 2]
    return {"table": table, "trace": list(s["trace"]) + [f"aggregate: 곡성 관련 인물 {len(people)}명 중 {year or '전체'}년 수상 회차를 센 결과 {len(table)}명이 두 곳 이상"]}


def after_check(s: State) -> str:
    return check(s)


def llm_answer(question, lines, table):
    prompt = ("아래 근거 삼중항과 집계 결과에 적힌 것만 사용해서 한국어 존댓말로 간결히 답하세요. "
              "근거에 없는 내용은 지어내지 말고, 근거로 답할 수 없으면 '근거가 부족합니다'라고 하세요.\n\n"
              f"질문: {question}\n\n근거:\n" + "\n".join(lines) + ("\n\n집계 결과:\n" + "\n".join(table) if table else ""))
    if os.environ.get("OPENAI_API_KEY"):
        body = {"model": os.environ.get("LLM_MODEL", "gpt-4o-mini"), "messages": [{"role": "user", "content": prompt}], "temperature": 0}
        req = urllib.request.Request("https://api.openai.com/v1/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]})
        return json.load(urllib.request.urlopen(req, timeout=60))["choices"][0]["message"]["content"]
    if os.environ.get("ANTHROPIC_API_KEY"):
        body = {"model": os.environ.get("LLM_MODEL", "claude-haiku-5-5"), "max_tokens": 800, "messages": [{"role": "user", "content": prompt}]}
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"})
        return json.load(urllib.request.urlopen(req, timeout=60))["content"][0]["text"]
    return None


def synthesize(s: State) -> State:
    status = s.get("status", "ok")
    if status == "none":
        why = "질문에서 시작 노드를 찾지 못했습니다" if not s["starts"] else "그래프에서 질문이 요구한 근거를 찾지 못했습니다"
        return {"answer": f"근거가 없어 답할 수 없습니다. ({why}) LLM을 부르지 않았습니다.", "used_llm": False,
                "trace": list(s["trace"]) + ["synthesize: 근거 없음, LLM 호출 안 함"]}
    lines = [fmt(t) for t in s["evidence"]]
    table = s.get("table", [])
    ans = None
    try:
        ans = llm_answer(s["question"], lines, table)
    except Exception as e:  # 네트워크, 키 오류 등은 근거 목록으로 대신한다
        return {"answer": f"(LLM 호출 실패: {type(e).__name__}) 근거 삼중항 {len(lines)}개를 찾았습니다.", "used_llm": False,
                "trace": list(s["trace"]) + ["synthesize: LLM 실패"]}
    if ans is None:
        head = "(LLM 키가 없어 문장으로 정리하지 않았습니다) "
        body = ("집계 결과: " + " / ".join(table)) if table else f"근거 삼중항 {len(lines)}개를 찾았습니다."
        return {"answer": head + body, "used_llm": False, "trace": list(s["trace"]) + ["synthesize: LLM 키 없음, 근거만 표시"]}
    return {"answer": ans, "used_llm": True, "trace": list(s["trace"]) + ["synthesize: LLM 답변"]}


def mark_none(s: State) -> State:
    return {"status": "none", "trace": list(s["trace"]) + ["check: 근거 부족"]}


def mark_ok(s: State) -> State:
    return {"status": "ok", "trace": list(s["trace"]) + ["check: 근거 충분"]}


def after_ok(s: State) -> str:
    return "aggregate" if s["is_count"] else "synthesize"


def build():
    g = StateGraph(State)
    for name, fn in [("find_start", find_start), ("route", route), ("expand", expand), ("deepen", deepen),
                     ("mark_ok", mark_ok), ("mark_none", mark_none), ("aggregate", aggregate), ("synthesize", synthesize)]:
        g.add_node(name, fn)
    g.set_entry_point("find_start")
    g.add_edge("find_start", "route")
    g.add_edge("route", "expand")
    g.add_conditional_edges("expand", check, {"ok": "mark_ok", "deepen": "deepen", "none": "mark_none"})
    g.add_edge("deepen", "expand")
    g.add_conditional_edges("mark_ok", after_ok, {"aggregate": "aggregate", "synthesize": "synthesize"})
    g.add_edge("aggregate", "synthesize")
    g.add_edge("mark_none", "synthesize")
    g.add_edge("synthesize", END)
    return g.compile()


APP = build()


def ask(question: str, graph: str = "after") -> State:
    return APP.invoke({"graph": graph, "question": question, "trace": []})


if __name__ == "__main__":
    gname, q = sys.argv[1], " ".join(sys.argv[2:])
    r = ask(q, gname)
    print("\n".join(r["trace"]))
    print("\n근거 삼중항:")
    for t in r.get("evidence", [])[:15]:
        print("  ", fmt(t))
    print("\n답:", r["answer"])
