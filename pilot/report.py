"""Single-file report. Native details and section links work with JavaScript disabled."""
from html import escape as e
from replay import NAMES

def grid(head,rows):
    t='<div class="x"><table><thead><tr>'+''.join('<th>'+e(c)+'</th>' for c in head)+'</tr></thead><tbody>'
    for row in rows:
        t+='<tr>'+''.join('<td data-head="'+e(head[j])+'">'+e(str(v))+'</td>' for j,v in enumerate(row))+'</tr>'
    return t+'</tbody></table></div>'

def render(d,events):
    original=d['datasets']['v1']['overall']
    check=d['datasets']['v2']['overall']
    sq,vo=d['totals']['SQL'],d['totals']['CALL']
    first=original['special'];later=check['special'];allshift=check['delayed']
    def show_batches(data,arms):
        return grid(['시험 조건']+[a+' 평균 오차' for a in arms]+['5분 초과 과대','5분 초과 과소'],
            [[NAMES[k]]+[format(r[a]['mae'],'.3f') for a in arms]+[' / '.join(str(r[a][m]) for a in arms) for m in ['over5','under5']] for k,r in data.items()])
    def changes(family):
        pick=[r for r in events if r['id'].startswith(family)]
        return grid(['사례','기대값','기존 A','조합 B','변화'],[
            [r['id'],r['expected'],r['A'],r['B'],{'win':'개선','loss':'악화','same_bad':'둘 다 오류','same_ok':'둘 다 일치'}[r['change']]] for r in pick])
    def cases(names):
        return grid(['입력 조건','기존 A 일치','조합 B 일치','개선','악화'],
          [[title, str(d['cases'][k]['A']['correct'])+' / '+str(d['cases'][k]['n']),
            str(d['cases'][k]['B']['correct'])+' / '+str(d['cases'][k]['n']),d['cases'][k]['win'],d['cases'][k]['loss']] for k,title in names])
    def bars(label,r):
        t='<article class="bars"><h3>'+e(label)+'</h3><small>평균 절대오차 · 분 / 짧을수록 좋음</small>'
        for key,text in [('A','기존'),('B','전체 보정'),('C','유형별 보정')]:
            val=r[key]['mae']
            t+=f'<div class="bar"><span>{key}　{text}</span><div class="track"><i class="c{key}" style="width:{val/8*100:.2f}%"></i></div><b>{val:.2f}</b></div>'
        return t+'</article>'
    def repo(fam,path):
        src=d['sources'][fam]
        return f'<a href="https://github.com/{src["repo"]}/blob/{src["commit"]}/{path}" target="_blank" rel="noreferrer noopener">{src["repo"]} ↗</a><code>{src["commit"]}</code>'
    body=f"""
<header><div class="wrap">
<div class="row"><strong>IL LABS　 /　 COMPARISON LAB</strong><span>2026.12.26　·　로컬 합성 실험 01</span></div>
<div class="hero"><small>SOVIA　 /　 기존 방식과 조합 방식 비교</small>
<h1>어떤 조건에서 새 방식이<br>기존 방식보다 나을까?</h1>
<p>원본 3개의 버전을 고정하고 동일한 합성 입력을 두 방식으로 처리했다. 전표를 확인할 수 있는 경우와 확인할 수 없는 경우, 정상 입력과 장애 입력을 구분해 판단한다.</p></div>
</div></header>
<main class="wrap"><div class="tiles">
<a href="#db"><small>01　/　QE 데이터 집계</small><b>{sq['A']['correct']} → {sq['B']['correct']} <em>/ {sq['n']}건</em></b><p>새로 추가한 재전송 조건에서 개선</p></a>
<a href="#call"><small>02　/　Second Count</small><b>{vo['win']}건 개선 · {vo['loss']}건 악화</b><p>질문 번호가 없으면 정상 접수도 보류</p></a>
<a href="#ml"><small>03　/　SOVIA ML</small><b>{later['B']['over5']} → {later['C']['over5']}<em>건</em></b><p>특정 유형 지연 시 5분 초과 과대 예측</p></a></div>
<div class="intro"><b>이 결과를 읽는 법</b>　A는 고정한 기존 코드다. B는 원본 옆에 새 규칙을 붙인 실험판이다. ML에는 후속 후보 C도 있다. 세 결과를 한 점수로 합산하지 않는다. 해당 외부 제품이나 논문의 공식 구현은 실행하지 않았다. 실제 제품 반영은 모두 보류했다.</div>
<section id="db"><small>01　/　QUALITY ENGINE · SQLite</small><h2>주문이 새로 들어온 걸까, 같은 전표가 다시 온 걸까?</h2>
<div class="grid"><article><h3>A · 기존 거래 ID 기준</h3><p>같은 거래 ID로 들어온 행을 한 번만 더한다. 기존에 제공되던 식별자가 안정적인 사례에서는 모두 맞았다.</p></article><article><h3>B · 전표 기준을 선택하는 어댑터</h3><p>공급 시스템이 전송마다 다른 ID를 쓰는 경우에만 공급사·전표·행 번호로 묶는다. 증거가 없거나 같은 전표에서 수량이 바뀌면 보류한다.</p></article></div>
{cases([('stable','기존의 안정적인 거래 ID'),('attempt','전송마다 다른 ID · 확장 조건')])}
<p class="verdict">전송마다 새 번호가 생기는 연동에 한정해 추가 검증할 가치가 있다. 식별자 의미가 다른 입력을 추가한 실험이다. 기존 제품의 결함 개수나 MatchDesk 전체 정확도로 해석할 수 없다.</p>
<p>11종 상황에 수량 8종을 바꿔 총 88건을 만들었다. 독립된 88개 장애 유형은 아니다. ID를 바꿔 재전송한 76개 주문, 같은 수량의 별도 주문, 늦은 반품과 누락된 전표를 각각 비교했다.</p>
<details><summary>88건의 기대값과 실제 출력 보기</summary>{changes('SQL')}</details></section>
<section id="call"><small>02　/　SECOND COUNT · 세션 로직</small><h2>정정 전에 한 “네”를 새 질문에 적용해도 될까?</h2>
<p>A는 기존 영문 텍스트 세션을 그대로 사용했다. B는 확인 메시지의 질문 번호가 현재 질문과 일치할 때만 전달했다. 실제 수량 변경이나 통화 없이 모의 검토 요청이 기록되는지만 관찰했다.</p>
{cases([('linked','질문 번호를 제공하는 조건'),('unlinked','질문 번호가 없는 조건')])}
<p class="verdict caution">잘못된 접수 {vo['A']['false_commit']}건은 사라졌지만 정상 동의 {vo['B']['excess_hold']}건도 막혔다. 질문 번호를 신뢰할 수 없는 환경에서는 재질문하고 그 답을 새 확인에 연결하는 시험이 필요하다.</p>
<p>마지막 두 사례는 입력 문자열이 같고 화자가 동의하려던 질문이 다르다. 세션이 그 의도를 알 수 있는 정보가 빠져 있다. 이 두 사례는 단순 분류기의 정확도보다 어떤 정보를 더 받아야 하는지 보여준다. 한국어 음성 인식·Cohere·실통화 성능은 미측정이다.</p>
<details><summary>16건의 접수 결과 보기</summary><p>NEW는 신규 물량 검토, SAME은 같은 상자 확인, HOLD는 기록 보류다.</p>{changes('CALL')}</details></section>
<section id="ml"><small>03　/　SOVIA ML · 검토 시간 예측</small><h2>업무 한 종류만 느려졌는데 전부 늦춰 잡으면 생기는 일</h2>
<p>원본의 검토 시간 예측 A에 최근 완료된 사례의 오차를 더했다. B는 전체 업무의 최근 20건을 본다. C는 같은 유형의 최근 20건만 본다. 직전 10건과 그 앞 10건의 오차 중앙값이 같은 방향으로 각각 2분 이상일 때만 보정한다. 보정 폭은 최대 10분이다.</p>
<p>1차에서는 특수 유형만 늦어진 조건에서 B가 5분 넘게 길게 예측한 건이 {first['B']['over5']}건이었다. 이 결과를 보고 C를 만들었다. 아래는 처음과 다른 8개의 시드로 세 후보를 동시에 비교한 결과다.</p>
<div class="grid">{bars('특수 유형만 8분 늦을 때',later)}{bars('모든 유형이 8분 늦을 때',allshift)}</div>
<p class="verdict">특수 유형만 늦으면 C의 과대 예측이 B의 {later['B']['over5']}건에서 {later['C']['over5']}건으로 줄었다. 전체 업무가 늦으면 B가 오차가 작았다. 지연이 자주 바뀌면 C의 과대 예측이 {check['wave']['C']['over5']}건까지 늘었다. 자동 전환은 보류한다.</p>
<h3 class="gap">2차 · 새 시드에서 A, B, C 재비교</h3>
<p>매 조건에 동일한 2,400건을 재사용했다. 완료 {later['n']:,}건만 오차에 반영했고 미결 {later['pending']}건은 제외했다. 마지막 두 열의 건수는 A / B / C 순서다.</p>
{show_batches(check,'ABC')}
<details><summary>1차 실험과 단순 보정 방식 확인</summary><p>첫 표본의 완료 {first['n']:,}건과 미결 {first['pending']}건. 마지막 두 열은 A / S / B 순서다. S는 두 구간의 일관성을 확인하지 않고 최근 20건의 오차 중앙값을 바로 더한다. 단순한 방법도 경쟁력이 있다.</p>{show_batches(original,'ASB')}</details>
<details><summary>평가 시점과 시나리오를 어떻게 고정했나</summary>
<p>원본의 공개 시드 4213에서 286건 완료와 14건 미결, 평균 절대오차 1.3650분과 7.8341분을 재현했다. 이 시드는 비교 성적에서 제외했다. 이후 1차 87231~87238, 2차 94351~94358을 사용했다. 같은 생성기의 다른 난수 표본이며 독립된 실제 고객 데이터는 없다.</p>
<p>시간순으로 매 시드의 앞 500시간까지 학습 자료를 제한한다. 다음 300시간에 대해 해당 시점보다 먼저 결과를 확인한 사례만 활용했다. 처리 시간 수치만 바꾸고 결과를 볼 수 있는 시각은 고정했다. 실제 지연과 관측 지연의 결합 효과는 평가하지 않았다.</p>
<p>일시 지연은 순번 61~160에만 8분을 더하고, 전환 조건은 10건 단위로 0분과 8분을 번갈아 더한다. 점진적 지연은 30건마다 1분씩 최대 8분을 더한다. 과소·과대는 실제 시간과의 차이가 5분을 초과한 건수다.</p>
</details></section>
<section><small>04　/　다음 단계</small><h2>나머지 네 조합도 같은 방식으로 비교한다</h2>
{grid(['대상 · 미실행','고정할 입력','실험판에서 바꿀 것','함께 볼 손해'],[
['TRACEBACK · QE','같은 장애 순서·재시작 지점','재시작 후 늦은 반품까지 재대조','추가 조회 수·과잉 보류'],
['RuleLens','규정 판본·질문·근거표','답변의 각 조건별 근거 요구','정답도 거절한 수'],
['BOA','동일 총액·다른 지급처와 승인 이력','업무별 규칙과 권한 재검사','정상 승인 차단'],
['ORBIT','같은 화면·API 응답·원장 시각','세 출처의 사건 번호와 판본 확인','거짓 경보와 처리 지연']])}
<p>실제 작업과 분리된 별도 폴더에서 합성 입력과 정답을 고정한다. 후보 B를 만들고 어느 쪽 출력인지 가린 채 같은 기준으로 채점한다. 처음 보는 표본에서 재확인한 뒤 개선된 부분만 도입 후보로 남긴다.</p>
<details><summary>원본 코드 3개와 재현 방법</summary>
<p>GitHub의 고정 버전을 읽어 실험 폴더의 임시 복사본에서 실행했다. 저장소나 운영 데이터에는 기록하지 않았다. 대상별 메타데이터는 ZIP의 design/sources.json에 있다.</p>
{repo('q','examples/sqlite_pilot.py')}{repo('v','dialog.mjs')}{repo('ml','sovia_ml/operations.py')}
<p>ZIP에서 RUN.bat으로 저장한 관측값을 다시 채점하고 ML 보정을 재계산할 수 있다. 원본 코드 자체를 다시 실행하려면 별도 고정본이 필요하다. 사용한 원본 함수, 재현 명령과 제한은 README.md에 정리했다.</p></details></section>
<footer>IL LABS　 /　 독립 실험 폴더　 ·　 동일 작성자가 설계·실행한 합성 시험　 ·　 공개 배포 및 원본 반영 없음</footer>
</main>"""
    return '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>SOVIA · 세 가지 비교 실험</title><style>'+CSS+'</style></head><body>'+body+'</body></html>'

CSS="""
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:#f4f6f7;color:#172e3b;font:16px/1.7 'Malgun Gothic','Apple SD Gothic Neo',sans-serif;letter-spacing:-.025em;word-break:keep-all;overflow-wrap:anywhere}header{background:#112c3b;color:#fff;padding:22px 0 73px}.wrap{width:min(1070px,92%);margin:auto}.row{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;border-bottom:1px solid #ffffff25;padding-bottom:15px;font-size:13px;letter-spacing:.04em}.hero{max-width:770px;padding-top:27px}.hero small{color:#86e1c9}.hero p{color:#ddedf2;max-width:680px}h1,h2,h3,p{margin:0}h1{font-size:clamp(30px,4vw,46px);line-height:1.24;margin:10px 0 17px;letter-spacing:-.05em}h2{font-size:clamp(23px,2.8vw,30px);line-height:1.4;letter-spacing:-.045em;margin:6px 0 17px}h3{font-size:18px;line-height:1.5;margin-bottom:4px}small{font-size:13px;font-weight:bold;letter-spacing:.03em;color:#096a62}.tiles,.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin-top:-42px}.tiles a,article{padding:20px;background:white;color:inherit;border-radius:14px;border:1px solid #d8e3e8;text-decoration:none}.tiles a:hover{border-color:#007c78}.tiles b{display:block;line-height:1.3;font-size:clamp(20px,2.5vw,27px);margin:9px 0 5px}.tiles em{font-size:16px;font-style:normal}.tiles p,.intro,article p,footer{font-size:14px;color:#496170}.intro{margin-top:16px}.grid{grid-template-columns:1fr 1fr;margin:16px 0}section{margin-top:39px;padding-top:24px;border-top:1px solid #cbd9df}section>p,details p{font-size:15px;margin:10px 0}.x{overflow-x:auto;border:1px solid #d7e3e8;background:white;border-radius:12px;margin-top:14px}table{border-collapse:collapse;width:100%;text-align:left;font-size:14px;line-height:1.55;font-variant-numeric:tabular-nums}td,th{padding:12px 14px;border-bottom:1px solid #e4eaed}th{font-size:13px;background:#e3ebee;color:#395667}td:first-child{font-weight:700}tr:last-child td{border:none}.verdict{border-left:4px solid #147767;color:#0f534b;background:#e0f1ec;border-radius:0 9px 9px 0;padding:15px 18px;font-weight:600;margin:16px 0}.caution{border-color:#ab602b;color:#814519;background:#fff0db}details{border:1px solid #d3e0e8;border-radius:10px;background:#fff;padding:13px 17px;margin-top:14px}summary{cursor:pointer;font-weight:700;font-size:15px;color:#1c546c}summary::marker{color:#008574}.bar{display:grid;grid-template-columns:108px 1fr 42px;align-items:center;gap:10px;margin-top:14px;font-size:14px}.track{height:12px;background:#ebf0f2;border-radius:4px}.track i{height:100%;display:block;border-radius:4px}.cA{background:#6a7e8e}.cB{background:#3379bc}.cC{background:#068571}.bar b{text-align:right}.bars small{color:#5d727e;font-weight:400}code{display:block;font-size:12px;margin:4px 0 12px;word-break:break-all}a{color:#175c9d}footer{margin:39px 0 24px;border-top:1px solid #cbd9df;padding-top:16px}.gap{margin-top:22px}
@media(max-width:750px){.tiles,.grid{grid-template-columns:1fr;gap:9px}header{padding-bottom:56px}.tiles a,article{padding:15px}.tiles b{margin:4px 0;font-size:21px}.wrap{width:91%}.hero p{font-size:15px}section{margin-top:27px;padding-top:19px}thead{display:none}table,tbody,tr{display:block}tr{padding:11px 14px;border-bottom:1px solid #dae4ea}tr:last-child{border:0}td{display:flex;gap:12px;justify-content:space-between;padding:4px 0;text-align:right;border:0}td:before{content:attr(data-head);flex-shrink:0;color:#4b6572;font-size:13px;font-weight:400}td:first-child{color:#046b61}.bar{grid-template-columns:101px 1fr 37px}.bars{padding:14px}.verdict{padding:13px}.row{font-size:11px}}
@media print{*{print-color-adjust:exact}body{background:white}section{break-inside:avoid}.tiles{margin-top:12px}header{padding:15px}details{display:none}.x{overflow:visible}td,th{padding:7px}article{padding:10px}}
"""
