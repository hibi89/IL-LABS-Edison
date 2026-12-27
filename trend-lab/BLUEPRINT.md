# T01~T03 비교 실험 설계 v1

[일정 최적화](T01.md) · [오류 탐지](T02.md) · [코드 축소](T03.md) · [고정 설정](protocol.json) · [보고 양식](REPORT.md)

## 구현 계약

아래는 코덱스가 새로 구현할 인터페이스다. 기존 lab.py는 예비 실험 전용이다. trend-lab에서 실행한다.

```sh
python -m unittest discover -s tests -v
python run_study.py doctor
python run_study.py prepare --split dev
python run_study.py run --split dev --track all
python run_study.py verify --run RUN_ID
python run_study.py report --run RUN_ID
```

- doctor는 Python, OS, CPU, RAM, 사용 가능한 패키지·버전·외부 실행 파일과 차단 이유를 기록한다. 자동 설치하지 않는다. 의존성은 실험별로 분리하고 실제 동작한 버전을 고정한다.
- prepare는 protocol.json을 읽고 dev, test, recheck 중 하나를 생성한다. run은 all 또는 T01/T02/T03을 받는다. test와 recheck에도 prepare부터 report까지 같은 인터페이스를 사용한다. 모든 명령은 잘못된 인수와 누락 입력을 거부한다.
- 공통 코드, 실험별 어댑터, 생성기, 독립 채점기, tests를 분리한다. 어댑터는 입력과 실행 제한만 받는다. 정답·채점기 내부값·타 방식 결과 접근을 차단한다. 생성기와 별도의 검증 함수 및 손계산 정답 예제로 상호 검사한다.
- 실행 폴더 .runs/<UTC-ID>/ 안에 manifest.json, inputs/, truth/, rows.jsonl, errors.jsonl, summary.json, REPORT.md를 보존한다. 정답과 원시 자료는 로컬 전용이다. 외부 도구는 고정된 인수 배열로만 호출한다.
- manifest에 소스 SHA와 변경 여부, 패키지 버전, 설정·입력·정답 SHA-256, 시드, 환경, 시작·종료 시각, 실행 명령, 부모 run ID를 남긴다. 미커밋 코드로 얻은 결과는 개발 측정으로만 취급한다.
- 각 행은 track/split/case_id/variant/repeat/input_hash/status/elapsed_ns/peak_rss_bytes/metrics/error_code를 갖는다. verify는 예상 행 수, 중복 키, 짝 누락, 입력 해시 불일치, 단위 오류, NaN, 무한대, 누락값의 0 대체, 실패 행 삭제를 탐지한다. 비정상 fixture로 검사기가 실제 실패하는지 확인한다.

## 공정한 비교

1. 각 트랙별 분포와 난이도를 유지하면서 시드를 달리한다. 같은 split 안에서 중복 사례와 분할 간 입력 중복을 검사한다. 동일 구조의 변형은 묶음으로 표시한다. 공개 시드 시험은 비공개 독립 평가로 부르지 않는다.
2. dev에서만 조정한다. test 평가 전 실행 코드·기준선·정답 생성 규칙·허용오차를 고정한다. test를 보고 수정했다면 최초 결과를 남기고 수정 버전을 새 SHA로 고정해 recheck에서 비교한다. 수정이 없어도 재현성을 확인한다. recheck를 본 후 다시 튜닝하면 별도 신규 시드 시험이 필요하다.
3. 동일 장비에서 한 번에 한 방식만 실행한다. 동일 입력에 예열 1회 후 7회, 반복마다 방식 순서를 순환하고 사례별 시작 순서를 균형 배분한다. 준비 시간과 처리 시간을 분리한다. T03은 소스 변환을 한 번 고정한 후 렌더만 반복한다. 반복을 새 사례로 세지 않는다.
4. perf_counter_ns로 측정한다. 짧은 작업은 동일 배치로 반복해 측정하고 배치 크기와 환산식을 적는다. 별도 프로세스에서 RSS 최고치와 수집 주기를 기록한다. tracemalloc은 Python 할당으로만 표시한다. 수집 불가 시 null과 원인을 쓴다.
5. 사례별 중앙값을 구한 뒤 분포의 p50/p95와 짝별 차이를 보고한다. p95는 정렬 후 ceil(0.95n)번째 값이다. 건수와 승·무·패, 최악 사례, 오류·시간 초과를 모두 제시한다. 기준값이 0이면 비율은 생략한다. 속도비는 기준 시간/후보 시간이다. 서로 다른 트랙의 수치를 합산하지 않는다.
6. 판정은 정확성 위반 시 REGRESSION, 필수 근거 부족 시 INCONCLUSIVE, 동일 시 TIE, 이득과 손실이 섞이면 TRADEOFF, 품질 조건을 통과하고 두 평가 분할에서 주지표가 개선되며 다른 핵심 지표의 악화가 없을 때만 IMPROVED다. 시간·메모리 차이 ±5% 이내는 실용상 동률로 사전 지정한다. 통계적 유의성으로 해석하지 않는다.
7. 실행 상태 RAN/ERROR/TIMEOUT/NOT_RUN과 품질 판정을 분리한다. 공식 경로 차단 시 대체 구현을 별도 행으로 기록한다. 공식 결과는 NOT_RUN으로 유지한다. 일부 실패 시 남은 셀을 마치고 불완전한 실행임을 종료 코드와 보고서에 표시한다.
