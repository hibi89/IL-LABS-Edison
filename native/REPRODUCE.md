# IL LABS · 일곱 실험 재현

Windows x64, CPython 3.11.9와 Node 24.22.3 기준. 실험 실행기에는 외부 제품 계정이나 API 키가 필요 없다. 작업 전 sources.json, native/resources.json, 각 requirements.txt, AutoRAG의 lockfile을 검토한다. 승인된 실험용 사본에서만 실행한다. .local의 의존성과 .runs의 원문은 배포하지 않는다.

## 준비

아래 준비 단계만 공개 배포처에서 읽는다. 설치 스크립트를 실행하지 않고 도구와 자료를 저장소 안에서 분리한다. GitHub 원본은 커밋 및 Git 객체 또는 파일 SHA-256을 확인한다. 실행 도중 새 의존성을 받지 않는다.

```powershell
python -B native/prepare.py --fetch-public
$env:UV_CACHE_DIR="$pwd/.local/cache"
foreach($id in '04','05','06','07'){
  $req=(Get-ChildItem "native/$id-*/requirements.txt").FullName
  uv venv --python 3.11 ".local/$id"
  uv pip install --only-binary :all: --python ".local/$id/Scripts/python.exe" -r $req
}
New-Item -ItemType Directory -Force .local/02 | Out-Null
Copy-Item native/02-rag/package*.json .local/02/
npm.cmd ci --prefix .local/02 --cache .local/npm --ignore-scripts --no-fund --no-audit
```

05는 PC에 있던 Playwright Chromium headless shell 1248을 읽기 전용 실행 파일로 사용했다. 브라우저 세션은 매번 새로 만든다. 06은 Windows PowerShell의 System.Speech와 Microsoft Heami Desktop이 필요하다. 04의 공개 검사기는 저자가 안내한 오프라인 검사 용도에 한정한다. 라이선스가 명시되지 않아 상업적 사용·소스 이식과 재배포는 미확인이다. 사용 권리가 확인되지 않는 환경에서는 해당 실험을 실행하지 않는다.

## 원본 대조와 일괄 시험

```powershell
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s pilot/tests -v
python -B run_all.py --stage reference
python -B pilot/capture.py .local/src .runs/local-capture
python -B run_all.py --stage full --id fresh02 --timeout 1800
python -B run_all.py --stage audit --evidence .runs/fresh02/native
python -B native/audit_all.py .runs/fresh02/native
```

fresh02가 이미 있다면 그 원장을 보존한다. 같은 입력 재현은 같은 ID와 새 사본, 새 입력 검사는 새 ID로 수행한다. Windows SAPI, CPU, 스레드와 로컬 버전 차이는 파형·시각·수치에 영향을 줄 수 있다. 과거 forecasts.jsonl은 CPython 3.12.14에서 대조했다. 로컬 사본을 새로 만드는 예시는 아래와 같다.

```powershell
uv python install 3.12.14 --install-dir .local/runtime --no-bin --no-registry
$py=(Get-ChildItem .local/runtime/cpython-*/python.exe|Select-Object -First 1).FullName
& $py -B pilot/capture.py .local/src .runs/check312
Get-FileHash .runs/check312/forecasts.jsonl,pilot/frozen/v1/forecasts.jsonl
```

## 결과 읽기

- 입력 시드는 SHA-256([실행 ID, 번호]) 앞 7자리에서 계산한다. 공개 입력을 재채점한 reference와 어댑터 실행분을 합치지 않는다. 개발용 dev 입력과 실제 검증용 fresh 입력은 구분한다. 미리 설계한 합성 규칙의 변형이다. 독립 블라인드 표본은 아니다.
- scores.jsonl과 additional.jsonl을 합쳐 군별 분모를 확인한다. 기본 계약에는 07만 C가 포함되므로 나머지 C와 모든 제거군은 additional에 보존한다. limits.json에 군별 실패·미결·보류·거짓 완료와 시간, environment.json에 모델 및 전용 관측을 둔다. private.jsonl, oracle.jsonl은 로컬 대조용이다.
- 검증기는 잘못된 입력 연결·누락·일부 파일 변조를 찾는다. 산출물 구조가 맞아도 사업 채택이나 독립 승인을 뜻하지 않는다. 01의 X에 대한 Waza 종료 1은 의도된 거부다.
- 각 군의 벽시계 시간은 정책 일괄 실행이며 시험 준비·채점은 분리했다. Python peak는 누적 프로세스 작업 집합 최고치다. Node, 브라우저, 음성 합성 등 별도 프로세스 사용량을 포함한 전 시스템 피크로 해석하지 않는다. 저수준 캐시와 다른 사용자 프로세스는 통제하지 않았다.
- 모델·자산이 모두 준비되지 않으면 해당 번호의 process.log를 확인하고 원인을 제거한 뒤 새 ID에서 재검증한다. 테스트 입력을 통과하도록 기준을 변경하지 않는다. 별도 메타인지 연구는 이 브랜치와 실행 공간을 공유하지 않는다.
