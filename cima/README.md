# CIMA · 에디슨의 독립 연구실

**최신 1.2**　[팀 설계와 실측 방법](ARENA.md) · [검증 결과](ARENA_RESULTS.md)

## 1.1 독립 모사판

한 사건에서 어떤 판단이 틀렸고 팀을 어떻게 바꾸면 되는지 비교한다. [실험 결과](RESULTS.md) · [설계 기준](DESIGN.md)

## 실행

Python 3.11 이상과 브라우저를 사용한다. 이 폴더에서 아래 명령을 실행하거나 Windows에서 start.cmd를 연다. 기본 실행에는 별도 설치나 네트워크가 필요 없다.

    python -B lab.py run --open
    python -B lab.py verify
    python -B -m unittest
    python -B benchmark.py

첫 화면에서 과제를 고르고 비교할 방식과 ‘고친 사건’ 또는 ‘새 오류’를 선택한다. 원래 입력과 보호 전후 판단이 표시된다. 계승 표 아래 각 회차를 펼치면 개발 반례 ID, 부모와 자식, 비용과 정답 변화가 나온다. 최종 평가의 사건은 다음 탐색에 넣지 않는다. 보고서는 외부 자원 없이 한 파일로 열린다.

## 중단과 복귀

    python lab.py freeze --root runs --seed 71 --cases 128 --budget 5
    python lab.py run --root runs --seed 71 --cases 128 --budget 5
    python lab.py verify --root runs --seed 71 --cases 128 --budget 5

시드는 0 이상 2³¹ 미만, 사건 수는 128·256·512·1024, 경로별 후보 수는 5~16이다. 같은 인수를 쓰면 계획과 실행을 다시 계산해 기존 파일과 대조한다. run은 사라진 파일만 복구하고 충돌하면 정지한다. verify는 누락도 거부한다. 손상된 폴더를 보존하고 새 --root로 다시 실행한다. runs 아래 코드와 조건별 폴더에 계획, 증거, 보고서, 검산용 지문이 남는다. 이전 결과는 해당 폴더의 report.html로 복귀한다. 지문은 서명이나 외부 인증이 아니다. 1.0 원장은 변경하지 않는다.

## 실모델과 모사의 경계

공개판은 합성 역할을 모사한다. 주문은 금액과 이력·승인, 목록은 한 번의 삭제와 추가가 최종 목록에 정확히 반영됐는지를 본다. 일부러 정밀도를 낮춘 대조군과 정답 조건을 아는 규칙을 함께 둔다. 후보 16종 안에서 실패 원인을 먼저 바꾸는 방법과 무작위 변경을 비교한다. 계승 시 이전 우승 후보와 개발 반례 유형을 받는다. 오류가 없으면 호출 비용을 점검한다. 각 경로는 개발 n/2건 × 후보 수, 선택 n/2건, 최종 n건을 사용하며 건당 최대 4단위다. 공통 상한에서 실제 사용량은 달라진다. 탐색은 모델을 학습시키지 않는다.

새 로컬 모델 시험은 선택 사항이다. 이 PC에 Ollama와 qwen3:4b-instruct가 이미 설치됐을 때 빈 전용 폴더로 실행한다. 내려받기나 유료 호출은 없다.

    python -B warmup.py
    python -B fresh.py local-study
    python -B lab.py run --model-dir local-study --open
    python -B lab.py verify --model-dir local-study

한 폴더에 한 프로세스만 실행한다. STOP 파일이 있으면 다음 호출 전에 멈춘다. 재개할 때 STOP을 치우고 같은 명령을 쓴다. 완전히 기록한 묶음만 재사용한다. 응답 저장 전 강제 종료나 부분 기록이 생기면 실제 비용이 누락될 수 있어 별도 보존 후 확인한다. 공개 저장소에 실행 폴더를 올리지 않는다. 개인용 묶음의 records는 로컬 재검산 전용이다. 해당 묶음에서 --model-dir records를 붙이면 과거 시험과 새 비교를 함께 확인한다. 기존 32건은 archive.py가 원래 판본과 대조한 뒤 읽는다.

[cycle.py](cycle.py)는 탐색과 모사, [fresh.py](fresh.py)는 새 시험, [archive.py](archive.py)는 기록 읽기, [lab.py](lab.py)는 원장, [view.py](view.py)는 최종 화면을 담당한다. engine.py와 trial.py의 예전 탐색 정의는 1.1 비교에 섞지 않는다.
