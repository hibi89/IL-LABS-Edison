# 코덱스 본시험 지시서 · trend/v1

목표는 T01~T03의 실제 구현, 실행, 결함 수정, 새 입력 재시험, 재현 가능한 결과 인계까지다. 계획 작성이나 예비 실행만으로 종료하지 않는다.

1. hibi89/test-lab의 원격 trend/v1 HEAD, 현재 브랜치, 작업 트리를 확인한다. 충돌하면 보존한 채 분리 작업본을 사용한다. AGENTS.md와 최신 중앙 기준을 확인한다.
2. [인계](HANDOFF.md) → [현황](STATUS.md) → [공통 설계](trend-lab/BLUEPRINT.md) → [고정 설정](trend-lab/protocol.json) → [T01](trend-lab/T01.md) → [T02](trend-lab/T02.md) → [T03](trend-lab/T03.md) → [예비 코드](trend-lab/lab.py)와 [검사](trend-lab/test_lab.py)를 읽는다. 루트 docs/BLUEPRINT.md와 run_all.py는 기존 01~07용이다.
3. 예비 결과를 재현한 뒤 공통 실행기와 검증기를 구현한다. T01 → T02 → T03 순서로 각 실제 후보와 대조군을 연결한다. 설치 차단은 해당 후보만 기록하고 다음 실험까지 수행한다.
4. 개발 입력에서 오류를 고치고 평가 코드와 설정을 커밋해 SHA를 고정한다. test와 recheck를 분리 실행한다. 실패나 악화도 보고한다. 원본을 훼손하거나 판정선을 사후 조정하지 않는다.
5. [보고 양식](trend-lab/REPORT.md)에 따라 결과와 재현 명령을 남긴다. 로컬 원본을 제외한 코드·검사·공개 집계·STATUS·HANDOFF를 trend/v1에 순차 반영하고 원격 SHA와 반영 파일을 재확인한다. 마지막 응답에는 실험별 실측/미실행, 이득과 손실, 최초 실패와 수정, 잔여 차단, 링크를 쓴다.

허용 경로는 trend-lab/ 및 루트 STATUS.md, HANDOFF.md다. 전역 설정·권한 변경, 원격 모델 호출, 외부 데이터 전송, 계정 생성, 배포, 다른 브랜치 쓰기는 하지 않는다. 새 명령과 경로는 구현 후 --help와 실제 실행으로 검증한다.
