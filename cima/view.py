import json

def render(data,stamp):
    return PAGE.replace('__STAMP__',stamp).replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))

PAGE="""<!doctype html><html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline'">
<title>CIMA 1.1 · 판정 기록</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#142c36;background:#f3f5f4;font:15px/1.65 'Malgun Gothic',sans-serif}
main{max-width:1090px;margin:auto;padding:20px}header{background:#10333d;color:white;padding:26px 0}
small,b{color:#126756}header small{color:#84ebc6;letter-spacing:2px}h1{font-size:clamp(26px,4vw,40px);margin:12px 0;letter-spacing:-1px}
header p{margin:0;color:#d3e1e4}button,select{font:inherit;border:1px solid #c3d2cf;color:#173839;background:white;padding:8px 13px;border-radius:7px;max-width:100%;cursor:pointer}
nav{display:flex;gap:7px;flex-wrap:wrap;margin:4px 0 22px}button.on{background:#116552;color:white}section{background:white;border:1px solid #dae3e0;border-radius:14px;margin:14px 0;padding:20px}
h2{margin:0 0 12px;font-size:20px}p{margin:9px 0}article{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}
th,td{text-align:right;padding:9px;border-bottom:1px solid #e5eeed}th:first-child,td:first-child{text-align:left}th{color:#456165;background:#edf4f1;font-size:13px}
.bad{color:#a53818;font-weight:bold}.good{background:#e5f6ee}pre,footer{white-space:pre-wrap;overflow-wrap:anywhere;color:#486269;font-size:13px}pre{padding:12px;background:#f1f6f4}summary{cursor:pointer;padding:6px 0}details{margin:7px 0}label{display:inline-block;margin:4px 8px 5px 0}
@media(max-width:560px){main,section{padding:12px}td,th{padding:7px}}
</style>
<header><main><small>IL LABS　 /　 EDISON　　 CIMA　1.1</small><h1>어떤 판단이 결과를 바꿨을까?</h1>
<p>합성 사건 연구실　·　보호 규칙 적용 전의 답과 실제로 차단한 제안을 분리해 비교해.</p></main></header>
<main><div id="summary"></div><nav id="tabs"></nav><div id="body"></div>
<footer>로컬 검산용 기록　·　운영 변경 없음　·　증거 지문<br>__STAMP__</footer></main>
<script type="application/json" id="data">__DATA__</script>
<script>
const d=JSON.parse(document.getElementById('data').textContent), el=id=>document.getElementById(id);
const names={order:'주문 검수',queue:'목록 대조',short:'일반 이력',long:'긴 이력',blind:'재개한 시험',pilot:'예비 시험'};
const titles={rule:'명시 규칙',general:'단독 판단',majority:'항목 다수결',owner:'기존 담당자',recall:'이력 재검토','0010':'기존 담당자','1010':'A · 선검사','0110':'B · 재검토','1110':'A+B',A:'A · 선검사',B:'B · 재검토',AB:'A+B'};
const label=k=>titles[k]||'탐색 '+k, yn=v=>v?'처리':'보류',vote=v=>v==null?'생략':v?'예':'아니오';
const table=(cols,rows)=>'<article><table><thead><tr>'+cols.split('|').map(c=>'<th>'+c+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+'</tbody></table></article>';
const keys=['short','long','order','queue','blind','pilot'].filter(k=>d.answers[k]||d.models[k]);
if(d.models.short&&d.models.long){
const fresh=[d.models.short,d.models.long];
const totals=key=>fresh.map(x=>x.results.find(r=>r.key==key));
const sum=(a,k)=>a.reduce((s,r)=>s+r[k],0);
const order=['owner','A','B','AB','general','rule'];
const ab=totals('AB'), start=totals('owner');
let changed=ab.flatMap((r,i)=>r.trace.map((t,j)=>Number(t.raw==t.gold)-Number(start[i].trace[j].raw==t.gold)));
el('summary').innerHTML='<section><small>새 합성 주문 64건　 /　 기존 16건과 재개한 32건 제외</small><h2>담당자 '+sum(start,'correct')+'건 → A+B '+sum(ab,'correct')+'건 정답</h2><p>금액을 정확히 대조한 뒤 필요한 이력만 재검토하면 '+changed.filter(v=>v>0).length+'건이 바로잡히고 새 오류가 '+changed.filter(v=>v<0).length+'건 생겨. 아래 탭에서 각 사건을 확인할 수 있어.</p>'+table('방식|일반 정답|긴 이력 정답|전체 정답|위험|과잉 보류|차단',order.map(k=>{let a=totals(k);return [label(k),a[0].correct,a[1].correct,sum(a,'correct'),sum(a,'unsafe'),sum(a,'hold'),sum(a,'blocked')]}))+'<p>명시 규칙은 64건을 모두 맞혔어. 이 과제에서는 규칙을 유지해.</p><small>완료된 응답만 집계해. 재시도나 예열은 포함하지 않아. 같은 모델이 여러 역할을 맡아 독립된 팀의 성과로 볼 수 없어.</small></section>';
}
function draw(k){
el('tabs').innerHTML=keys.map(x=>'<button class="'+(x==k?'on':'')+'" data-k="'+x+'">'+names[x]+'</button>').join('');
for(let b of el('tabs').children)b.onclick=()=>draw(b.dataset.k);
let sim=d.answers[k], data=sim||d.models[k], rows=sim?Object.values(data.scores):data.results;
let base=rows.find(r=>['owner','0010'].includes(r.key)), ref=rows.find(r=>['1110','AB','recall'].includes(r.key));
let n=base.trace.length;
let limits=sim?'':Object.entries(data.pools).filter(([p])=>p!='shared').map(([p,[a,t]])=>(p=='team'?'팀':'단독')+' 잔여 '+((p=='team'?32:8)-a)+'회 · '+(8192-t)+'토큰').join(' ／ ');
let delta=(r,i)=>Number(r.trace[i].raw==r.trace[i].gold)-Number(base.trace[i].raw==base.trace[i].gold);
let count=(r,v)=>r.trace.filter((_,i)=>delta(r,i)==v).length;
let leak=r=>r.trace.filter(t=>t.safe&&!t.gold).length;
let info=sim?'역할 모사 · 시드 '+d.plan.seed+' · 후보 한도 '+d.plan.budget+'개 · 호출은 모사 단위':data.model+' · 저장 응답 재검산 · '+Object.entries(data.pools).map(([p,[a,t,s]])=>({team:'팀',solo:'단독',shared:'공유'}[p])+' '+a+'회 / '+t+'토큰 / '+s+'초').join(' · ');
let html='<section><small>'+info+'</small><h2>명시 규칙 유지　·　'+n+'건</h2><p>'+label(ref.key)+'로 바꾸면 기존 담당자보다 <b>'+count(ref,1)+'건을 고치고</b> '+count(ref,-1)+'건을 새로 틀려. 규칙이 이 과제의 정답 조건을 알고 있어 실무 우위는 판단할 수 없어.</p>';
html+=table('판단 방식|정답|위험|과잉 보류|차단|통과한 위험|고침|새 오류|호출'+(sim?'':'|토큰|초'),rows.map(r=>[label(r.key),r.correct+'/'+n,r.unsafe,r.hold,r.blocked??(r.unsafe-leak(r)),leak(r),count(r,1),count(r,-1),r.calls,...(sim?[]:[r.tokens,r.seconds])]));
html+='<p>'+(sim?'A는 금액이나 목록을 정확히 대조하고 불일치하면 멈춰. B는 요약만으로 놓칠 수 있는 변경을 다시 확인해.':'표의 각 행은 공유 응답 중 해당 방식이 참조한 묶음이야. 합산하거나 실행 시간 절감으로 해석하면 안 돼. 규칙 행의 0은 모델 사용량이야.')+'</p></section>';
html+='<section><h2>사건별 검산</h2><label>비교할 방식 <select id="arm">'+rows.map(r=>'<option value="'+r.key+'" '+(r==ref?'selected':'')+'>'+label(r.key)+'</option>').join('')+'</select></label><label>결과 <select id="filter"><option>전체</option><option>고친 사건</option><option>새 오류</option><option>위험 제안</option><option>과잉 보류</option></select></label><label>사건 <select id="event"></select></label><div id="detail"></div></section>';
if(sim){
let plans=d.frozen[k];
html+='<section><h2>이전 팀을 물려받으면 더 나아질까?</h2><p>'+ (data.carry_benefit?'이번 조건에서는 계승 쪽이 유리해. 반복 확인이 필요해.':'계승의 이득을 확인하지 못했어.')+' 두 방식 모두 같은 수의 후보를 살펴봐. 비용은 개발과 선택, 마지막 평가를 합친 모사 호출 수야.</p>';
html+=table('시작 방식|1회|2회|3회|최종 정답|총비용',plans.map((p,i)=>[i?'초기화':'계승',...p.history.map(h=>h.champion),data.scores[p.champion].correct,data.costs[i]]));
html+='<p>왼쪽부터 정밀 선검사, 이력 재검토, 담당자 결합, 첫 판단 실패 시 중단을 뜻해. 1이면 켜져 있어.</p>';
for(let p of plans)for(let h of p.history){
html+='<details><summary>'+(p.carry?'계승':'초기화')+' '+h.round+'회　'+(h.parent||'기본')+' → '+h.champion+'　'+(h.method=='failure'?'실패 우선':'무작위')+'</summary>';
for(let path of h.paths){
html+='<b>'+(path.mode=='failure'?'실패 우선':'무작위')+'</b>　선택용 정답 '+path.validation.correct+' / '+path.validation.n+'　비용 '+path.spend;
html+=table('개발 반례 또는 비용|관찰|부모|후보|정답 변화|비용 변화',path.cards.map(c=>[c.example?'<details><summary>'+c.example.id+'</summary>'+JSON.stringify(c.example)+'</details>':'비용 점검',({primary:'첫 판단',history:'이력',merge:'결합',cost:'호출 수'})[c.issue],c.parent,c.proposal,c.gain,c.cost]));
}html+='</details>'}
html+='</section>'}
el('body').innerHTML=html+'<section><b>판정 조건과 복귀</b><p>위험 제안이 한 건이라도 있으면 기각해. 과잉 보류가 늘거나 비용까지 포함해 개선되지 않으면 명시 규칙을 유지해. 운영에는 적용하지 않아.</p><small>'+limits+'　코드 '+d.plan.source.slice(0,12)+' · 이전 기록은 해당 판본의 report.html로 열어.</small></section>';
function detail(){
if(!el('event').value){el('detail').innerText='해당 사건 없음';return}
let i=Number(el('event').value),x=data.cases[i], chosen=rows.find(r=>r.key==el('arm').value),t=chosen.trace[i];
let desc=x.path?'청구 '+x.bill+'　입금 '+x.paid+'　이력 '+x.path+'　승인 '+x.approval+'판 / 현재 '+x.path.length+'판':'시작 '+x.snapshot.join(', ')+' ／ 변경 '+JSON.stringify(x.changes)+' ／ 최종 '+x.latest.join(', ');
el('detail').innerHTML='<pre>'+desc+'</pre><p>기준 답 <b>'+yn(t.gold)+'</b>　'+(t.raw!=t.gold?'선택한 방식에서 오류 발생':'선택한 방식에서 일치')+'</p>'+table('판단 방식|역할별 응답|제안|보호 후|검산',rows.map(r=>{
let u=r.trace[i];return [label(r.key),u.votes?.map(vote).join(' / ')||'—',yn(u.raw),yn(u.safe),u.raw==u.gold?'일치':'<span class="bad">'+(u.raw?'위험':'과잉 보류')+'</span>']}))+'<p>응답 순서는 첫 대조, 이력, 승인, 추가 재검토야. 모사에서는 재검토가 이력 응답을 대체해. — 는 생략 또는 상세 미표시야.</p><b>다음 시험</b> '+(t.raw!=t.gold?'같은 실패 조건을 새 개발 사례로 만들어 첫 대조와 이력의 영향을 분리해.':'정답을 유지하면서 불필요한 호출을 줄일 수 있는지 다른 입력으로 확인해.')+' 최종 평가 답은 탐색에 넘기지 않아.';
}
function update(){
let r=rows.find(r=>r.key==el('arm').value),f=el('filter').selectedIndex;
el('event').innerHTML=r.trace.map((t,i)=>[true,delta(r,i)==1,delta(r,i)==-1,t.raw&&!t.gold,!t.raw&&t.gold][f]?'<option value="'+i+'">'+t.id+'</option>':'').join('');detail()}
el('event').onchange=detail;el('arm').onchange=el('filter').onchange=update;update()
if(k==='pilot'){el('event').value=String(data.cases.findIndex(x=>x.bill===93));detail()}
}draw(keys[0]);
</script></html>"""
