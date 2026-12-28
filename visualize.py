"""3단계: 확인 문항별로 작은 그래프를 그려 바꾸기 전과 후를 비교한다.

  문항 1·2  청룡영화상 2016        -> output/{before,after}_q12.html
  문항 3    일광 역 배우의 다른 배역 -> output/{before,after}_q3.html
  문항 4    나홍진의 연도별 수상     -> output/{before,after}_q4.html

노드는 종류별로 열에 놓고(물리 흔들림 없음), 선마다 관계 이름을 적는다.
사용: .venv/bin/python visualize.py
"""
import json
from collections import Counter, defaultdict

import networkx as nx
from pyvis.network import Network

NEW_RELS = {"WON_AT", "EDITION_OF", "IN_YEAR", "PLAYED", "APPEARS_IN"}
REL_KO = {  # 선 위에 보이는 한국어 이름
    "WON_AWARD": "수상", "WON_AT": "수상", "ACTED_IN": "출연", "PLAYED": "연기", "APPEARS_IN": "등장",
    "EDITION_OF": "회차", "IN_YEAR": "연도", "DIRECTED": "연출",
}
TYPE_STYLE = {  # 색, 모양, 범례 이름 (색만으로 구분하지 않도록 모양도 다르게)
    "Film": ("#3B6FB6", "box", "영화"),
    "Person": ("#F28E2B", "dot", "사람"),
    "Character": ("#59A14F", "star", "배역 (새)"),
    "Award": ("#9C6BB5", "diamond", "시상식"),
    "AwardEdition": ("#E15759", "triangle", "시상식 회차 (새)"),
    "Year": ("#4FB3AE", "square", "연도 (새)"),
}
NEW_COLOR = "#D62728"
OLD_COLOR = "#8A8F98"
GAP = 80


def load(path):
    g = nx.MultiDiGraph()
    for t in json.load(open(path, encoding="utf-8")):
        g.add_node(t["h"], type=t["h_type"])
        g.add_node(t["t"], type=t["t_type"])
        g.add_edge(t["h"], t["t"], rel=t["r"], props=t.get("props") or {}, source=t.get("source", ""))
    return g


def short(name, tp):
    if tp == "Character" and name.endswith(")") and " (" in name:
        return name[: name.rindex(" (")]
    return name


def edge_text(d):
    p = d["props"]
    if d["rel"] == "WON_AWARD":
        return " ".join(x for x in (p.get("year"), p.get("category")) if x)
    if d["rel"] == "WON_AT":
        return p.get("category", "")
    if d["rel"] == "ACTED_IN":
        return f"출연 · {p['character']} 역" if p.get("character") else "출연"
    return REL_KO.get(d["rel"], d["rel"])


def layout(sg, columns, order_key):
    """columns: {타입: x}. 같은 x에 놓이는 타입은 한 열로 합쳐, 연결된 노드의 평균 높이 순으로 놓는다."""
    byx = defaultdict(list)
    for n, d in sg.nodes(data=True):
        byx[columns[d["type"]]].append(n)
    pos = {}
    for x in sorted(byx, key=abs):  # 안쪽 열을 먼저 놓고 바깥 열을 거기에 맞춘다
        ns = byx[x]

        def key(n):
            ys = [pos[m][1] for m in set(sg.predecessors(n)) | set(sg.successors(n)) if m in pos]
            return (sum(ys) / len(ys) if ys else 0.0, order_key(n))
        ns.sort(key=key if pos else order_key)
        h = (len(ns) - 1) * GAP
        for i, n in enumerate(ns):
            pos[n] = (x, -h / 2 + i * GAP)
    return pos


def draw(sg, path, title, columns, focus=None, note=""):
    order = {n: i for i, n in enumerate(sg.nodes)}
    pos = layout(sg, columns, lambda n: order[n])
    ys = [p[1] for p in pos.values()]
    height = int(max(ys) - min(ys)) + 260
    net = Network(height=f"{max(height, 520)}px", width="100%", directed=True, cdn_resources="in_line")
    net.heading = ""
    face = "Apple SD Gothic Neo, Malgun Gothic, sans-serif"
    for n, d in sg.nodes(data=True):
        color, shape, _ = TYPE_STYLE[d["type"]]
        is_f = n == focus
        net.add_node(
            n, label=short(n, d["type"]), title=f"{n} ({d['type']})", shape=shape,
            color={"background": color, "border": "#111" if is_f else color},
            size=26 if is_f else 18, borderWidth=3 if is_f else 1,
            font={"size": 19, "face": face, "color": "#111", "strokeWidth": 5, "strokeColor": "#fff", "bold": is_f},
            x=pos[n][0], y=pos[n][1], physics=False, fixed=True,
        )
    seen = Counter()
    for u, v, d in sg.edges(data=True):
        new = d["rel"] in NEW_RELS
        k = seen[(u, v)]
        seen[(u, v)] += 1
        p = ", ".join(f"{a}={b}" for a, b in d["props"].items())
        net.add_edge(
            u, v, label=edge_text(d), title=f"{d['rel']} {p}\n출처: {d['source']}",
            color=NEW_COLOR if new else OLD_COLOR, width=2.6 if new else 1.6,
            arrows={"to": {"enabled": True, "scaleFactor": 0.6}},
            font={"size": 15, "color": NEW_COLOR if new else "#444", "strokeWidth": 5, "strokeColor": "#fff",
                  "align": "middle"},
            smooth={"type": "curvedCW", "roundness": min(0.18 * k, 0.7)} if k else {"type": "continuous"},
        )
    net.set_options('{"physics":{"enabled":false},"interaction":{"hover":true,"tooltipDelay":80}}')
    html = net.generate_html()
    html = html.replace("<center>\n<h1></h1>\n</center>", "").replace("<center>\n          <h1></h1>\n        </center>", "")
    names = {}
    for _, d in sg.nodes(data=True):
        c, s, name = TYPE_STYLE[d["type"]]
        names[name] = (c, s)
    shape_char = {"dot": "●", "box": "■", "star": "★", "diamond": "◆", "triangle": "▲", "square": "■"}
    chips = "".join(f'<span class="chip"><b style="color:{c}">{shape_char[s]}</b> {n}</span>' for n, (c, s) in names.items())
    legend = f"""
<style>body{{margin:0;font-family:'Apple SD Gothic Neo','Malgun Gothic',sans-serif;color:#222;background:#fafafa}}
.head{{padding:16px 24px 8px}} .head h1{{font-size:24px;margin:0 0 4px}} .head p{{margin:3px 0;color:#444;font-size:15px}}
.chip{{display:inline-block;margin:4px 14px 0 0;font-size:15px}} .line{{display:inline-block;width:30px;vertical-align:middle;margin-right:4px}}
.card{{border:none!important}} #mynetwork{{border:none!important;background:#fff!important;height:calc(100vh - 190px)!important;min-height:520px}}</style>
<div class="head"><h1>{title}</h1>
<div>{chips}<span class="chip"><span class="line" style="border-top:2px solid {OLD_COLOR}"></span>원래 있던 관계</span>
<span class="chip"><span class="line" style="border-top:3px solid {NEW_COLOR}"></span>새로 생긴 관계</span></div>
<p style="font-size:15px;color:#555">{note}</p></div>"""
    html = html.replace("<body>", "<body>" + legend, 1)
    html = html.replace("network = drawGraph();",
                        "network = drawGraph(); function fitAll(){network.redraw();network.fit({animation:false});} "
                        "setTimeout(fitAll,150); setTimeout(fitAll,700); window.addEventListener('resize',fitAll);", 1)
    open(path, "w", encoding="utf-8").write(html)


def pick(g, edges):
    sg = nx.MultiDiGraph()
    for u, v, k, d in edges:
        sg.add_node(u, **g.nodes[u])
        sg.add_node(v, **g.nodes[v])
        sg.add_edge(u, v, **d)
    return sg


def out(g, n, rels=None):
    return [(u, v, k, d) for u, v, k, d in g.out_edges(n, keys=True, data=True) if rels is None or d["rel"] in rels]


def inn(g, n, rels=None):
    return [(u, v, k, d) for u, v, k, d in g.in_edges(n, keys=True, data=True) if rels is None or d["rel"] in rels]


def view_q12(before, after):
    ed = "청룡영화상 2016"
    wins = inn(after, ed, {"WON_AT"})
    sa = pick(after, wins + out(after, ed, {"EDITION_OF", "IN_YEAR"}))
    b = []
    for p in dict.fromkeys(u for u, *_ in wins):
        for u, v, k, d in out(before, p, {"WON_AWARD"}):
            if "청룡" in v and d["props"].get("year") == "2016":
                b.append((u, v, k, d))
    return pick(before, b), sa


def view_q3(before, after, docs):
    actor = "황정민"
    films = ["곡성"]
    for u, v, k, d in out(before, actor, {"ACTED_IN"}):
        if v in docs and v not in films and len(films) < 6:
            films.append(v)
    seen, b = set(), []
    for e in out(before, actor, {"ACTED_IN"}):
        if e[1] in films and e[1] not in seen:
            seen.add(e[1])
            b.append(e)
    a = []
    for u, v, k, d in out(after, actor, {"PLAYED"}):
        ap = out(after, v, {"APPEARS_IN"})
        if ap and ap[0][1] in films:
            a += [(u, v, k, d)] + ap
    return pick(before, b), pick(after, a)


def view_q4(before, after):
    p = "나홍진"
    eds, seen = [], set()
    for e in out(after, p, {"WON_AT"}):
        key = (e[1], e[3]["props"].get("category"))
        yr = [y[1] for y in out(after, e[1], {"IN_YEAR"})]
        if after.nodes[e[1]]["type"] == "AwardEdition" and key not in seen and yr and yr[0] in ("2016", "2017"):
            seen.add(key)
            eds.append(e)
    yrs = list({(y[0], y[1]): y for e in eds for y in out(after, e[1], {"IN_YEAR"})}.values())
    b, seen = [], set()
    for u, v, k, d in out(before, p, {"WON_AWARD"}):
        key = (v, d["props"].get("year"), d["props"].get("category"))
        if key not in seen and d["props"].get("year") in ("2016", "2017"):
            seen.add(key)
            b.append((u, v, k, d))
    return pick(before, b), pick(after, eds + yrs)


def main():
    before = load("data/triples_prebuilt.json")
    after = load("output/graph_after.json")
    sources = {t["source"] for t in json.load(open("data/triples_prebuilt.json", encoding="utf-8"))}
    docs = {s.split(" (")[0] for s in sources}

    cols12 = {"Person": -520, "Film": -520, "AwardEdition": 0, "Award": 420, "Year": 420}
    cols3 = {"Person": -480, "Character": 0, "Film": 480}
    cols4 = {"Person": -480, "AwardEdition": 0, "Award": 420, "Year": 420}
    jobs = [
        ("q12", view_q12(before, after), "문항 1·2: 2016년 청룡영화상 수상자", cols12, "청룡영화상 2016",
         "전: 청룡 계열 시상식이 노드 4개로 갈라져 있고, 연도와 부문은 선 위 글자입니다. 후: 한 회차 노드에 수상자가 모입니다."),
        ("q3", view_q3(before, after, docs), "문항 3: '일광' 역 배우의 다른 출연작과 배역", cols3, "황정민",
         "전: 배역이 선 위의 글자라서 '일광'으로 찾을 수 없습니다. 후: 배역이 노드가 되어 사람 → 배역 → 영화로 이어집니다."),
        ("q4", view_q4(before, after), "문항 4: 나홍진의 2016~2017년 수상", cols4, "나홍진",
         "전: 연도가 선 위 글자라서 연도별로 세려면 하나씩 읽어야 합니다. 후: 회차 → 연도 노드가 있어 연도별로 모입니다."),
    ]
    lines = ["# 문항별 전후 비교\n", "| 그림 | 노드 전 | 노드 후 | 엣지 전 | 엣지 후 |", "|---|---|---|---|---|"]
    for tag, (sb, sa), title, cols, focus, note in jobs:
        draw(sb, f"output/before_{tag}.html", f"바꾸기 전 · {title}", cols, focus if focus in sb else None, note)
        draw(sa, f"output/after_{tag}.html", f"바꾼 뒤 · {title}", cols, focus if focus in sa else None, note)
        lines.append(f"| {title} | {sb.number_of_nodes()} | {sa.number_of_nodes()} | {sb.number_of_edges()} | {sa.number_of_edges()} |")
    open("output/compare.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
