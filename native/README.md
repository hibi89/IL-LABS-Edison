# 실제 조합 어댑터의 입출력 계약

한 조합은 `native/NN-slug/adapter.py` 한 개를 진입점으로 가진다. 전체 실행기는 일곱 고정 경로만 순차 호출한다. 초기 상태에서는 공통 검사와 파일 작성 보조 함수만 제공한다. 실험을 맡은 Codex가 각 조합의 실제 호출 코드를 작성한다.

## 실행

```sh
python -B run_all.py --stage full --timeout 1800
python -B run_all.py --stage audit --evidence .runs/RUN_ID/native
```

호출 형태는 `python -B <adapter.py> --out <절대출력경로> --run-id <고유ID>`다. 현재 디렉터리는 새 출력 폴더다. 경로는 `Path(__file__).resolve().parents[2]`를 기준으로 계산한다. 별도 런타임 `.local/NN/Scripts/python.exe` 또는 `.local/NN/bin/python`이 있으면 우선한다. 필요에 따라 어댑터 자체에서 검토한 고정 로컬 바이너리를 구체적 인수로 호출한다. 자동으로 다른 저장소를 수정하거나 의존성을 설치하지 않는다.

- 환경 전달은 OS 기본 항목으로 줄이고 모델은 오프라인 모드로 시작한다. 사용자 브라우저·운영 토큰·공유 인덱스·클라우드 추적 설정을 재사용하지 않는다. 홈과 임시 캐시가 필요한 도구에는 실험 전용 경로를 명시한다. 실험이 생성한 자식 프로세스는 종료 및 시간 초과 시 정리한다.
- 정상 완료와 설명 가능한 차단은 `manifest.json`을 남기고 0으로 끝낸다. 미실행·부분 결과·실패는 `native/pack.py`의 `unfinished`에 실제 사유를 넘긴다. 프로그램이 중단되면 해당 조합만 FAIL로 기록된다. `process.log`는 로컬 보관한다.
- 실측은 `save(out, item, tested_commit, components, arms, files)`로 보관할 수 있다. 항목은 `suite.json`의 해당 행이다. `tested_commit`은 테스트한 test-lab 소스의 40자리 커밋이다. 깨끗한 상태에서 실행하거나 미커밋 변경을 별도 지문과 패치로 보관한다.
- 전체 실행을 여러 번 해도 이전 결과를 재사용하지 않는다. 이전 증거만 검사할 때는 audit 모드를 쓴다. 직접 생성한 합성 자료이고 외부 쓰기가 0회인 실험에만 이 보조 함수를 쓴다.

## 공통 명세

|필드|값 및 검증|
|---|---|
|schema, id, state|정수 1, 두 자리 문자열, MEASURED 또는 NOT_RUN / PARTIAL / BLOCKED / FAIL|
|tested_commit, synthetic, external_writes|테스트한 40자리 SHA, true, 0|
|components|조합별 구성요소 이름을 키로 하고 `mode`와 공백이 아닌 `version`을 기록|
|arms|A·S·B, 07은 C 포함. 군별 `inputs_sha256`, `cases`, `failures`, `wall_s`|
|artifacts|아래 공통 5종과 전용 3종 각각에 상대경로 `path`와 64자리 `sha256`|
|reason|미실행·부분·차단·실패에 필요한 구체적 이유. 공개 전에는 경로와 개인 정보를 지운다.|

판정 실패가 있더라도 실험의 조건과 측정이 온전하면 MEASURED다. 성공 사례만 기록하지 않는다. 어댑터가 원본 라이브러리 실행을 자체 흉내로 바꾸면 PARTIAL이다. 논문 근거에 따른 방법 적용은 paper-protocol, 동일 모델·예산 비교는 method-control, 실제 도구를 호출한 단계만 runtime이다.

## 관측 파일

1. `inputs`는 순서를 동결한 UTF-8 JSONL이다. 한 줄에 `case_id`와 `payload_sha256`, 선택적으로 `family_id`를 쓴다. 변형과 반복 번호를 ID에 넣는다. 군마다 실제 투입한 입력 목록의 파일 SHA-256을 독립 계산한다. 이 값을 모든 군의 `inputs_sha256`과 대조한다.
2. `ledger-of-scores`는 JSONL이다. 한 줄에 `case_id, payload_sha256, arm, outcome`을 쓴다. 군별 한 사례당 한 줄이다. `PASS, FAIL, HOLD_OK, HOLD_BAD, ERROR, TIMEOUT, PENDING` 중 하나를 쓴다. FAIL, HOLD_BAD, ERROR, TIMEOUT 합계가 failures다. PENDING은 미결이고 성공이 아니다. 07의 연속값에는 예측·공개 시각과 실제값, 계획한 오차 기준을 별도 열로 남긴다.
3. `environment`는 실행한 도구별 실제 버전·커밋·모델 판본·하드웨어·의존성 목록·명령과 정상 대조 결과를 담는다.
4. `limits`에는 시험 전 확정한 비용·시간·호출 상한, 실제 사용량, 누락 수와 이유를 둔다.
5. `regressions`는 A와 S에 비해 B·C가 악화한 ID와 원인, 재현 명령을 담는다. 없더라도 검사 분모와 0건인 사실을 쓴다.

|ID|실행 방식과 구성요소|추가 근거 세 종류|
|---|---|---|
|01|Waza · runtime<br>Harness Leaderboard · method-control<br>PEB · paper-protocol|recovery, receipts, calls|
|02|AutoRAG · runtime<br>TRIDENT · paper-protocol|retrieval, citations, abstention|
|03|Proof-Carrying Claims · paper-protocol<br>Remit · paper-protocol|claims, rule-map, decisions|
|04|IntentGuard · runtime<br>Badgers · runtime|data-lineage, faults, independent-total|
|05|autoQA · runtime<br>AG-UI · runtime|browser, events, ledger|
|06|Cohere Transcribe 2 Nano · runtime|audio-index, transcripts, turns|
|07|MLflow Tracking · runtime|tracking-runs, delayed-outcomes, rollback|

## 파일 작성 예시

```python
from pathlib import Path
import sys
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
from native.pack import unfinished, save

# 조건이 충족되지 않은 경우에만 사용한다.
# unfinished(out, "06", "no approved Korean audio inputs", "BLOCKED")

# 실측이 끝난 경우에만 사용한다. 모든 경로는 out 기준이다.
# save(out, item, tested_commit, actual_components, measured_arms, relative_files)
```

`lab/evidence.py`는 입력 동일성, 사례 누락·중복, 실패 수, 경로, 형식과 파일 지문을 검사한다. 문헌 재현 수준, 실험의 의미와 실제 도구가 동작했는지는 사람이 원본 출력과 코드를 대조한다. 파일을 갖췄다는 이유만으로 PASS로 승격하지 않는다.
