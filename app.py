"""6단계: 데모 화면. 질문을 넣으면 LangGraph 에이전트가 그래프를 조회하고, 답과 경로, 조회한 삼중항과 그 부분 그래프를 보여 준다.

사용: .venv/bin/python app.py   ->  http://127.0.0.1:8770
LLM 키(OPENAI_API_KEY 또는 ANTHROPIC_API_KEY)는 이 서버의 환경변수로만 읽는다. 화면(브라우저)에는 키가 전달되지 않는다.
"""
import json
import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import pyvis

from agent import ask, fmt, get_kg

VIS_JS = os.path.join(os.path.dirname(pyvis.__file__), "templates", "lib", "vis-9.1.2", "vis-network.min.js")
if not os.path.exists(VIS_JS):  # pyvis 버전에 따라 위치가 다를 수 있다
    for root, _, files in os.walk(os.path.dirname(pyvis.__file__)):
        if "vis-network.min.js" in files:
            VIS_JS = os.path.join(root, "vis-network.min.js")
            break

EXAMPLES = [
    "곡성이 2016년 청룡영화상에서 받은 상과 수상자는 누구인가요?",
    "2016년 청룡영화상 수상자는 누구인가요?",
    "곡성에서 일광 역을 맡은 배우는 다른 영화에서 어떤 역을 맡았나요?",
    "곡성 관련 인물 중 2016년에 두 곳 이상의 시상식에서 상을 받은 사람은 누구인가요?",
    "곡성의 상영 시간과 관객 수는 얼마인가요?",
]

PAGE = """<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>곡성 인물·수상 탐색 에이전트</title>
<style>
body{margin:0;font-family:'Apple SD Gothic Neo','Malgun Gothic',sans-serif;background:#fafafa;color:#222}
header{padding:16px 24px 4px} h1{font-size:22px;margin:0 0 4px} p.sub{margin:0;color:#555;font-size:14px}
main{display:grid;grid-template-columns:minmax(380px,520px) 1fr;gap:16px;padding:12px 24px 24px}
@media(max-width:1000px){main{grid-template-columns:1fr}}
.card{background:#fff;border:1px solid #ddd;border-radius:10px;padding:14px 16px;margin-bottom:12px}
h2{font-size:15px;margin:0 0 8px;color:#444}
textarea{width:100%;box-sizing:border-box;font:inherit;font-size:15px;padding:8px;border:1px solid #bbb;border-radius:8px;height:70px}
select,button{font:inherit;font-size:15px;padding:7px 12px;border-radius:8px;border:1px solid #888;background:#fff;cursor:pointer}
button.go{background:#1f4e8c;color:#fff;border-color:#1f4e8c;font-weight:700}
.ex button{display:block;width:100%;text-align:left;margin:4px 0;border:1px solid #ddd;font-size:13px;background:#f7f7f7}
.ans{font-size:16px;line-height:1.6;white-space:pre-wrap}
.trace span{display:inline-block;background:#eef3fb;border:1px solid #c5d4ec;border-radius:12px;padding:2px 9px;margin:2px 3px 2px 0;font-size:13px}
.ev{white-space:pre-wrap;max-height:260px;overflow:auto;font-size:13px;font-family:ui-monospace,Menlo,monospace;background:#fbfbfb;border:1px solid #eee;padding:8px}
#net{height:460px;border:1px solid #ddd;border-radius:8px;background:#fff}
.note{font-size:13px;color:#666}
</style></head><body>
<header><h1>곡성 인물·수상 탐색 에이전트</h1>
<p class="sub">한국 영화 위키 문서 80건에서 뽑은 지식 그래프를 따라가며 답합니다. 그래프를 바꾸기 전과 바꾼 뒤에 같은 에이전트를 씁니다.</p></header>
<main><div>
<div class="card"><h2>질문</h2><textarea id="q" placeholder="질문을 입력하세요"></textarea>
<p style="margin:8px 0">그래프: <select id="g"><option value="after">바꾼 뒤</option><option value="before">바꾸기 전</option></select>
<button class="go" id="go">질문하기</button></p>
<div class="ex"><h2 style="margin-top:10px">예시 질문 (눌러서 넣기)</h2>__EX__</div></div></div>
<div>
<div class="card"><h2>답</h2><div id="ans" class="ans note">질문을 넣고 [질문하기]를 눌러 주세요.</div></div>
<div class="card"><h2>에이전트가 지나간 길</h2><div id="trace" class="trace note">-</div></div>
<div class="card"><h2>조회한 삼중항 (<span id="n">0</span>개 중 앞 40개)</h2><div id="ev" class="ev">-</div></div>
<div class="card"><h2>조회한 부분 그래프</h2><div id="net"></div>
<p class="note">주황 원=사람, 파랑 네모=영화, 초록 별=배역, 보라 마름모=시상식, 빨강 삼각형=시상식 회차, 청록 네모=연도. 모양과 이름으로 구분합니다.</p></div>
</div></main>
<script src="/vis.js"></script>
<script>
const STYLE={Film:['#3B6FB6','box'],Person:['#F28E2B','dot'],Character:['#59A14F','star'],Award:['#9C6BB5','diamond'],AwardEdition:['#E15759','triangle'],Year:['#4FB3AE','square']};
document.querySelectorAll('.ex button').forEach(b=>b.onclick=()=>{document.getElementById('q').value=b.textContent});
document.getElementById('go').onclick=async()=>{
  const q=document.getElementById('q').value.trim(); if(!q) return;
  const ans=document.getElementById('ans'); ans.textContent='조회 중...';
  const r=await (await fetch('/ask?g='+document.getElementById('g').value+'&q='+encodeURIComponent(q))).json();
  ans.textContent=r.answer;
  document.getElementById('trace').innerHTML=r.trace.map(t=>'<span>'+t.replace(/</g,'&lt;')+'</span>').join('');
  document.getElementById('n').textContent=r.evidence_total;
  document.getElementById('ev').textContent=r.evidence.join('\\n')||'(조회한 삼중항 없음)';
  const nodes={},edges=[];
  r.edges.forEach((e,i)=>{[[e.h,e.ht],[e.t,e.tt]].forEach(([n,tp])=>{if(!nodes[n]){const s=STYLE[tp]||['#888','dot'];nodes[n]={id:n,label:n.replace(/ \\(.*\\)$/,''),color:s[0],shape:s[1],font:{size:14,strokeWidth:4,strokeColor:'#fff'}};}});
    edges.push({from:e.h,to:e.t,label:e.label,arrows:'to',font:{size:11,strokeWidth:4,strokeColor:'#fff'},color:'#8A8F98',smooth:{type:'continuous'}});});
  new vis.Network(document.getElementById('net'),{nodes:Object.values(nodes),edges:edges},{physics:{solver:'forceAtlas2Based',stabilization:{iterations:200}},interaction:{hover:true}});
};
const P=new URLSearchParams(location.search);if(P.get('q')){document.getElementById('q').value=P.get('q');if(P.get('g'))document.getElementById('g').value=P.get('g');document.getElementById('go').click();}
</script></body></html>"""


def edge_label(t):
    p = t.get("props") or {}
    return p.get("category") or p.get("character") or t["r"]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/":
            ex = "".join(f"<button>{q}</button>" for q in EXAMPLES)
            return self.send(PAGE.replace("__EX__", ex), "text/html; charset=utf-8")
        if u.path == "/vis.js":
            return self.send(open(VIS_JS, "rb").read(), "application/javascript")
        if u.path == "/ask":
            qs = urllib.parse.parse_qs(u.query)
            g, q = qs.get("g", ["after"])[0], qs.get("q", [""])[0]
            if g not in ("before", "after") or not q:
                return self.send(json.dumps({"answer": "질문이 비어 있습니다.", "trace": [], "evidence": [], "edges": [], "evidence_total": 0}), "application/json")
            r = ask(q, g)
            ev = r.get("evidence", [])
            kg = get_kg(g)
            edges = [{"h": t["h"], "ht": t["h_type"], "t": t["t"], "tt": t["t_type"], "label": edge_label(t)} for t in ev[:40]]
            return self.send(json.dumps({"answer": r["answer"], "trace": r["trace"], "evidence": [fmt(t) for t in ev[:40]],
                                         "evidence_total": len(ev), "edges": edges}, ensure_ascii=False), "application/json; charset=utf-8")
        self.send_response(404)
        self.end_headers()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8770"))
    print(f"http://127.0.0.1:{port}  (LLM 키: {'있음' if os.environ.get('OPENAI_API_KEY') or os.environ.get('ANTHROPIC_API_KEY') else '없음, 근거만 표시'})")
    HTTPServer(("127.0.0.1", port), H).serve_forever()
