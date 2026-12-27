> 이 문서는 예비 실행용이다. 본시험은 [코덱스 시작](../CODEX_START.md)과 [공통 설계](BLUEPRINT.md)를 따른다.

# 트렌드 실험실

새 기술이 같은 입력에서 무엇을 개선하고 무엇을 악화시키는지 측정한다. 실험 ID는 T01부터 순차 추가한다. 기존 01~08은 별도 관리한다.

## 실행과 인계

브랜치 `trend/v1`의 `trend-lab`에서 Python 3.11 이상을 사용한다. Windows PowerShell 기준이다.

```powershell
cd trend-lab
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ortools==9.15.6755
.\.venv\Scripts\python.exe -m pip install --no-deps agent-learning-kit==0.3.9
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe lab.py
```

Linux에서는 python3 -m venv .venv 후 .venv/bin/python을 쓴다. 단독 실행 예는 `python lab.py T03`. T03과 단위 검사는 표준 라이브러리만 쓴다. T02는 전용 환경에서 의존성 없이 설치한 배포본의 표준 라이브러리 기반 assertions 하위 모듈만 불러온다. 전체 CLI는 이 환경에서 실행하지 않는다.

매 실행마다 .runs/UTC시각/report.json 생성. RAN은 측정 완료를 뜻한다. 누락된 모듈은 NOT_RUN, 예외는 ERROR로 남기고 나머지를 계속한다. 결과가 달라지면 원인과 해당 입력을 먼저 기록한다. 원시 기록은 로컬에 보존한다.

## 실험 설계

|ID|비교|판정 기준|
|---|---|---|
|[T01 Google OR-Tools](https://github.com/google/or-tools)|긴 작업 우선 배정과 CP-SAT 단일 스레드 최적화. 시드 4213, 작업 6~25개, 동일 작업자 3명|모든 작업을 한 번씩 배정하고 최적성 증명 후 마지막 작업 종료 시점을 비교한다. 배정 계산 시간은 별도 기록한다.|
|[T02 Future AGI](https://github.com/future-agi/agent-learning-kit)|성공 상태 단독 검사, Python 4항목 검사, 공식 AssertionEvaluator의 4항목 통과율 비교|정상 4건과 단일 실패 16건. 성공·승인 순서·형식·근거의 사전 계산된 참거짓을 집계한다. TP/FN/FP/TN과 동일 조건 실행 시간을 비교한다.|
|[T03 NVIDIA nanolize](https://github.com/NVlabs/nanolize)|전체 픽셀 순회와 경계 상자 순회로 동일한 원을 그린다. 원리 재현|96×54 회색조 60프레임을 바이트 단위로 비교한다. 한 픽셀이라도 바뀌면 축소 성공에서 제외한다. 함수 소스 UTF-8 바이트와 렌더 시간을 함께 본다.|

각각 예열 후 순서를 교대로 바꿔 전체 입력을 7회 처리한다. 중앙값과 개별 시간, 별도 실행에서 tracemalloc이 본 Python 할당 최고치를 기록한다. 네이티브 메모리와 GPU 메모리는 포함하지 않는다. 합성 입력의 호출 수는 기록된 값이고 외부 호출은 없다.

## 다음 실험

- T01은 작업자별 자격과 선행 관계를 넣고 두 방식에 같은 제약 검증기를 적용한다.
- T02는 원시 이벤트로부터 검사값을 추출하는 단계를 추가한다. 중복 호출, 순서 역전, 누락이 섞인 새 입력으로 오탐과 미탐을 재확인한다.
- T03은 공식 절차와 버전을 고정하고 서로 다른 장면에서 토큰 수와 프레임 차이를 재검증한다. 원리 재현과 별도 행으로 남긴다.
- T04 이후에는 가설, 출처와 버전, 동일 입력, 기준선, 실패 조건, 새 입력 재시험, 개선과 악화, 재현 명령을 함께 남긴다. 기존 결과를 덮어쓰지 않는다.

[첫 실행 기록](STATUS.md)
