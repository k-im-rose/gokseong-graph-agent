"""곡성 질문 1~4를 바꾸기 전/후 그래프에서 따라가 본다 (에이전트 만들기 전 손으로 확인)."""
import json
from collections import defaultdict

before = json.load(open("data/triples_prebuilt.json", encoding="utf-8"))
after = json.load(open("output/graph_after.json", encoding="utf-8"))
FILM = "곡성"


def line(t):
    p = t.get("props") or {}
    return f"{t['h']} -[{t['r']}{' ' + json.dumps(p, ensure_ascii=False) if p else ''}]-> {t['t']}"


print("=" * 60, "\n[Q1] 곡성이 2016년 청룡영화상에서 받은 상과 수상자")
print("-- 전: 엣지 속성(year, category)을 읽어야 함")
q1 = [t for t in before if t["r"] == "WON_AWARD" and "청룡" in t["t"] and t["props"].get("year") == "2016"
      and (t["h"] == FILM or t["h"] in {"나홍진", "달파란", "장영규"})]
seen = set()
for t in q1:
    k = line(t)
    if k not in seen:
        seen.add(k)
        print("  ", k)

print("-- 후: 곡성 -> 회차 노드 -> 수상자")
for t in after:
    if t["h"] == FILM and t["r"] == "WON_AT" and t["t"] == "청룡영화상 2016":
        cat = t["props"].get("category")
        who = sorted({u["h"] for u in after if u["r"] == "WON_AT" and u["t"] == "청룡영화상 2016"
                      and u["props"].get("category") == cat and u["h"] != FILM})
        print(f"   {cat}: {', '.join(who)}")

print("=" * 60, "\n[Q2] 2016년 청룡영화상 수상자 전부 (곡성 관련자 제외)")
gok_people = {t["h"] for t in after if t["t"] == FILM and t["r"] in ("ACTED_IN", "DIRECTED")}
rows = defaultdict(set)
for t in after:
    if t["r"] == "WON_AT" and t["t"] == "청룡영화상 2016" and t["h_type"] == "Person" and t["h"] not in {"나홍진", "달파란", "장영규"}:
        rows[t["h"]].add(t["props"].get("category"))
for p, c in sorted(rows.items()):
    print(f"   {p}: {', '.join(sorted(x for x in c if x))}" + ("  (곡성 출연)" if p in gok_people else ""))
n_wrong = [n for n in {t['t'] for t in before if t['r']=='WON_AWARD' and '청룡' in t['t']}]
print("-- 전: 청룡 계열 노드가", len(n_wrong), "개라 한 노드만 따라가면 일부를 놓침:", n_wrong)

print("=" * 60, "\n[Q3] '일광' 역 배우의 다른 출연작과 배역")
ch = "일광 (곡성)"
actor = [t["h"] for t in after if t["t"] == ch and t["r"] == "PLAYED"]
print("   일광 역 배우:", actor)
for a in actor:
    for t in after:
        if t["h"] == a and t["r"] == "PLAYED" and t["t"] != ch:
            print("   ", a, "->", t["t"])
    print("   (배역 노드가 없는 출연작:",
          [(t["t"], t["props"].get("character")) for t in after if t["h"] == a and t["r"] == "ACTED_IN"
           and not any(u["h"] == a and u["r"] == "PLAYED" and u["t"] == f"{t['props'].get('character')} ({t['t']})" for u in after)], ")")

print("=" * 60, "\n[Q4] 곡성 관련 인물 중 2016년에 두 곳 이상 시상식에서 상을 받은 사람")
people = set(gok_people)  # 곡성 출연진과 감독
# 곡성과 같은 회차, 같은 부문에서 함께 수상한 사람 (촬영, 편집, 음악 등 스태프)
gok_cat = {(t["t"], t["props"].get("category")) for t in after if t["h"] == FILM and t["r"] == "WON_AT"}
people |= {t["h"] for t in after if t["r"] == "WON_AT" and (t["t"], t["props"].get("category")) in gok_cat
           and t["h_type"] == "Person"}
ed_year = {t["h"]: t["t"] for t in after if t["r"] == "IN_YEAR"}
ed_cnt = defaultdict(set)
for t in after:
    if t["r"] == "WON_AT" and t["h"] in people and t["h_type"] == "Person" and ed_year.get(t["t"]) == "2016":
        ed_cnt[t["h"]].add(t["t"])
for p, e in sorted(ed_cnt.items(), key=lambda x: -len(x[1])):
    if len(e) >= 2:
        print(f"   {p}: {len(e)}곳 -> {', '.join(sorted(e))}")
print("   (곡성 관련 인물", len(people), "명 중 2016년 수상 기록이 있는 사람", len(ed_cnt), "명)")

print("=" * 60, "\n[곡성 배역 노드 / 일반 배역]")
named = sorted(t["t"] for t in after if t["r"] == "PLAYED" and t["t"].endswith("(곡성)"))
print("   배역 노드:", ", ".join(named))
generic = sorted({t["props"]["character"] for t in after if t["r"] == "ACTED_IN" and t["t"] == FILM
                  and t["props"].get("character") and f"{t['props']['character']} (곡성)" not in named})
print("   노드로 만들지 않은 일반 배역:", ", ".join(generic))
