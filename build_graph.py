"""2단계: 스키마 변경 (A안, 기존 엣지는 두고 새 구조를 추가).

입력  data/triples_prebuilt.json   교안이 미리 뽑은 삼중항 3,037개
출력  output/graph_after.json      바꾼 뒤 삼중항
      output/change_report.md      바꾼 내용과 숫자

바꾸는 것 (LLM 호출 없음, 코드만 사용)
  1. 시상식 표기 합치기      청룡영화제 -> 청룡영화상 같은 표기 차이를 한 노드로
  2. 시상식 회차 + Year 노드  수상 엣지의 year 속성을 노드로 꺼내기
  3. Character 노드          이름 있는 배역만. 일반 배역(영화 안에서 같은 이름이 둘 이상)은 만들지 않음
"""
import json
import re
from collections import Counter, defaultdict

SRC = "data/triples_prebuilt.json"

# 표기 차이를 한 노드로 합치는 규칙.
#  - '제N회' 접두와 띄어쓰기 차이는 자동으로 지운다.
#  - 아래 별칭은 그것만으로 합쳐지지 않는 경우를 직접 적은 표다.
ALIAS = {
    "청룡영화제": "청룡영화상",
    "대종상영화제": "대종상",
}


def ceremony_key(name: str) -> str:
    k = re.sub(r"제\s*\d+\s*회\s*", "", name)
    k = re.sub(r"\s+", "", k)
    return ALIAS.get(k, k)


def load():
    with open(SRC, encoding="utf-8") as f:
        return json.load(f)


def edge_key(t):
    return (t["h"], t["r"], t["t"], json.dumps(t.get("props", {}), ensure_ascii=False, sort_keys=True))


def main():
    before = load()

    # ---------- 1. 시상식 표기 합치기 ----------
    awards = [t for t in before if t["r"] == "WON_AWARD"]
    variants = defaultdict(Counter)
    for t in awards:
        variants[ceremony_key(t["t"])][t["t"]] += 1
    canon = {}          # 표기 -> 대표 표기
    merged_groups = {}  # 대표 표기 -> 합쳐진 표기들
    for key, cnt in variants.items():
        # 대표 표기: 제N회가 없는 표기 중 가장 많이 쓰인 것, 없으면 가장 많은 것
        plain = [n for n, _ in cnt.most_common() if not re.search(r"제\s*\d+\s*회", n)]
        rep = plain[0] if plain else cnt.most_common(1)[0][0]
        if key == "청룡영화상":
            rep = "청룡영화상"
        for n in cnt:
            canon[n] = rep
        if len(cnt) > 1:
            merged_groups[rep] = sorted(n for n in cnt if n != rep)

    after = []
    seen = set()

    def add(t):
        k = edge_key(t)
        if k in seen:
            return False
        seen.add(k)
        after.append(t)
        return True

    dup_removed = 0
    for t in before:
        t2 = dict(t)
        if t["r"] == "WON_AWARD":
            t2["t"] = canon[t["t"]]
        if not add(t2):
            dup_removed += 1

    # ---------- 2. 시상식 회차 + Year 노드 ----------
    def parse_year(v):
        if v is None:
            return None
        m = re.fullmatch(r"\s*(\d{4})\s*", str(v))
        if m:
            return m.group(1)
        m = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", str(v))
        return m.group(1) if m else None

    with_year = no_year = bad_year_fixed = 0
    editions = set()
    for t in list(after):
        if t["r"] != "WON_AWARD":
            continue
        raw = t.get("props", {}).get("year")
        y = parse_year(raw)
        if y is None:
            no_year += 1
            continue
        if raw is not None and str(raw).strip() != y:
            bad_year_fixed += 1
        with_year += 1
        cer = t["t"]
        ed = f"{cer} {y}"
        base = {"props": {}, "source": t["source"], "origin": "schema-change"}
        add({**base, "h": t["h"], "h_type": t["h_type"], "r": "WON_AT", "t": ed, "t_type": "AwardEdition",
             "props": {k: v for k, v in t.get("props", {}).items() if k == "category"}})
        if ed not in editions:
            editions.add(ed)
            add({**base, "h": ed, "h_type": "AwardEdition", "r": "EDITION_OF", "t": cer, "t_type": "Award"})
            add({**base, "h": ed, "h_type": "AwardEdition", "r": "IN_YEAR", "t": y, "t_type": "Year"})

    # ---------- 3. Character 노드 (이름 있는 배역만) ----------
    acted = [t for t in after if t["r"] == "ACTED_IN" and t.get("props", {}).get("character")]
    who = defaultdict(set)  # (영화, 배역) -> 배우들
    for t in acted:
        who[(t["t"], t["props"]["character"])].add(t["h"])
    char_nodes = skipped_generic = 0
    skipped_names = Counter()
    for (film, ch), actors in who.items():
        if len(actors) != 1:
            skipped_generic += 1
            skipped_names[ch] += 1
            continue
        actor = next(iter(actors))
        cnode = f"{ch} ({film})"
        src = next(t["source"] for t in acted if t["h"] == actor and t["t"] == film)
        base = {"props": {}, "source": src, "origin": "schema-change"}
        add({**base, "h": actor, "h_type": "Person", "r": "PLAYED", "t": cnode, "t_type": "Character"})
        add({**base, "h": cnode, "h_type": "Character", "r": "APPEARS_IN", "t": film, "t_type": "Film"})
        char_nodes += 1

    with open("output/graph_after.json", "w", encoding="utf-8") as f:
        json.dump(after, f, ensure_ascii=False, indent=1)

    # ---------- 보고서 ----------
    def stats(g):
        nodes = {(t["h"], t["h_type"]) for t in g} | {(t["t"], t["t_type"]) for t in g}
        rel = Counter(t["r"] for t in g)
        typ = Counter(tp for _, tp in nodes)
        return len(nodes), len(g), rel, typ

    nb, eb, relb, typb = stats(before)
    na, ea, rela, typa = stats(after)
    L = []
    L.append("# 스키마 변경 결과 (A안)\n")
    L.append("| | 바꾸기 전 | 바꾼 뒤 |\n|---|---|---|")
    L.append(f"| 노드 | {nb:,} | {na:,} |\n| 엣지 | {eb:,} | {ea:,} |\n")
    L.append("## 관계별 엣지 수\n\n| 관계 | 전 | 후 |\n|---|---|---|")
    for r in sorted(set(relb) | set(rela), key=lambda r: -(rela.get(r, 0))):
        L.append(f"| {r} | {relb.get(r, 0):,} | {rela.get(r, 0):,} |")
    L.append("\n## 노드 타입별 수\n\n| 타입 | 전 | 후 |\n|---|---|---|")
    for r in sorted(set(typb) | set(typa), key=lambda r: -(typa.get(r, 0))):
        L.append(f"| {r} | {typb.get(r, 0):,} | {typa.get(r, 0):,} |")
    L.append(f"\n## 1. 시상식 표기 합치기\n\n- 시상식 노드 {len(set(t['t'] for t in awards))}개 -> {len(set(canon.values()))}개")
    L.append(f"- 합치면서 중복된 엣지 {dup_removed}개 제거\n")
    for rep, vs in sorted(merged_groups.items(), key=lambda x: -len(x[1])):
        L.append(f"- {rep} <- {', '.join(vs)}")
    L.append(f"\n## 2. 시상식 회차 + Year\n\n- 연도가 있어 회차에 붙인 수상 엣지 {with_year:,}개 (이 중 연도 표기를 고친 것 {bad_year_fixed}개)")
    L.append(f"- 연도가 없어 회차에 붙이지 못한 수상 엣지 {no_year:,}개 (원래 시상식 노드에 그대로 남음)")
    L.append(f"- 만들어진 회차 노드 {len(editions):,}개\n")
    L.append(f"## 3. Character\n\n- 이름 있는 배역 노드 {char_nodes:,}개 생성")
    L.append(f"- 일반 배역으로 보아 만들지 않은 (영화, 배역) 쌍 {skipped_generic:,}개. 예: "
             + ", ".join(f"{n}" for n, _ in skipped_names.most_common(8)))
    with open("output/change_report.md", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
