# IL LABS 에디슨 · CIMA

**AI 열 명의 일을 세 명에게 맡겨도 판단의 질을 유지할 수 있을까? 다음번에는 그 세 명을 고르는 방법까지 더 나아질 수 있을까?**

CIMA(Collective Intelligence Meta-Architect)는 팀의 구성, 근거를 나누는 방법, 팀을 고르는 규칙을 비교하는 독립 연구실이다. 이 브랜치에서 에디슨은 CIMA 자체를 개발한다. 제품 통합과 운영은 해총이 맡는다.

[전체 설계도](cima/DESIGN.md) · [현재 구현과 검증 기록](cima/README.md) · [연구 소스](cima/)

**CIMA 1.2 · 팀 설계 연구실**　주문 검수와 한국어 고객 문의에서 설계자가 정한 팀과 자동 선택한 팀을 비교한다. 세대마다 후보 탐색 예산을 다시 나누고 실제로 필요한 역할만 호출해 비용을 확인한다. [실험 방법](cima/ARENA.md) · [검증 결과와 한계](cima/ARENA_RESULTS.md)

모델 없이 시험하려면 Python 3.11 이상에서 `cd cima` 후 `python -B -m unittest test_arena`를 실행한다. 1.1의 [독립 모사판](cima/README.md)은 `python lab.py run --open`으로 열 수 있다.

---

## 기존 test-lab · 일곱 가지 비교 연구

**같은 업무를 두 방식으로 처리했을 때, 무엇이 개선되고 무엇을 새로 놓치는가?**  
일곱 조합을 한 자리에서 실험한다. 기존 제품은 고정 사본으로 읽고, 실험 코드와 증거는 이 저장소와 별도 로컬 폴더에 둔다.

**[전체 시험 지시서](CODEX_START.md)　·　[상세 설계](docs/BLUEPRINT.md)　·　[브랜치 지도](docs/BRANCHES.md)　·　[현재 상태](STATUS.md)　·　[결과 양식](templates/REPORT.md)**

## 처음 온 테스터

1. [run/all-v1](https://github.com/hibi89/test-lab/tree/run/all-v1)에서 작업한다. 처음부터 끝까지 이 브랜치 한 곳에서 일곱 실험을 다룰 수 있다.
2. `AGENTS.md`와 `CODEX_START.md`를 읽는다. 아래 명령은 공개 합성 시험과 이전 결과 재채점이다. Python 3.11 이상 표준 라이브러리를 쓴다.
3. 외부 도구를 사용하는 실제 조합 시험은 각 설계의 실행 조건에 맞춰 어댑터를 준비하고 `--stage full`로 실행한다. 누락된 조합은 자동으로 미실행 상태를 유지한다.

```sh
python -B run_all.py --where
python -B run_all.py
```

Windows에서는 `py -3.11 -B run_all.py`를 쓸 수 있다. 로컬 결과는 `.runs/<run-id>/REPORT.md`와 `summary.json`에 있다. 시험 실행이 끝나도 제품을 변경하거나 보고서를 전송하지 않는다.

## 실험 목록

| 번호 | 상세 설계 | 조합 | 담당 브랜치 |
|---|---|---|---|
| 01 | [TRACEBACK · QE](plans/01-recovery.md) | Waza + Harness Leaderboard + PEB | [exp/01-recovery](https://github.com/hibi89/test-lab/tree/exp/01-recovery) |
| 02 | [RuleLens](plans/02-rag.md) | AutoRAG + TRIDENT | [exp/02-rag](https://github.com/hibi89/test-lab/tree/exp/02-rag) |
| 03 | [SOVIA BOA](plans/03-approval.md) | Proof-Carrying Claims + Remit | [exp/03-approval](https://github.com/hibi89/test-lab/tree/exp/03-approval) |
| 04 | [MatchDesk · QE](plans/04-sql.md) | IntentGuard + Badgers | [exp/04-sql](https://github.com/hibi89/test-lab/tree/exp/04-sql) |
| 05 | [ORBIT](plans/05-orbit.md) | autoQA + AG-UI | [exp/05-orbit](https://github.com/hibi89/test-lab/tree/exp/05-orbit) |
| 06 | [Second Count](plans/06-speech.md) | Cohere Transcribe 2 Nano | [exp/06-speech](https://github.com/hibi89/test-lab/tree/exp/06-speech) |
| 07 | [SOVIA ML](plans/07-tracking.md) | MLflow Tracking | [exp/07-tracking](https://github.com/hibi89/test-lab/tree/exp/07-tracking) |

번호는 실험의 고정 ID다. 같은 번호를 문서, 브랜치, 실행 명세와 보고서에서 쓴다. 01~06의 작은 공개 예제, 04·06·07의 기존 코드 관측값, 실도구 시험, 새 비공개 평가를 분리한다. **외부 구성요소 전체를 실제로 시험한 조합은 초기 인계 시점 0/7이다.**

## 결과를 읽을 때

- A는 기준 동작, S는 단순하고 강한 대안, B는 새 조합이다. 07에는 유형별 보정 C가 있다. 과거 실험과 문자가 다른 곳은 개별 설계의 대응표가 우선한다.
- `PUBLIC_MECHANISM`은 공개 조건을 축소해 구현한 예제다. `FROZEN_FORECAST_REPLAY`는 고정한 예측을 시간순으로 재채점한다. 두 방식 모두 고객 성과와 구분한다.
- `READY_FOR_REVIEW`는 제출된 파일의 형식과 지문을 확인했다는 뜻이다. 기술의 우수성이나 공식 벤치마크 재현을 보증하지 않는다.
- [기존 합성 실험](pilot/README.md) · [근거와 원본 버전](docs/SOURCES.md) · [증거 계약](native/README.md) · [인계 상태](HANDOFF.md)

저장소는 공개다. 재현 가능한 합성 자료, 독자 작성한 코드와 공개 원문 링크만 다룬다. 원본 저장소의 소스·비밀·실데이터·비공개 정답을 복사해 게시하지 않는다.
