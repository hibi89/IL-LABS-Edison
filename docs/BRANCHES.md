# 브랜치 안내

실험 시작 당시 모든 브랜치를 같은 준비 커밋에서 분기했다. 따라서 최초에는 내용이 같다. 역할과 변경 경로가 다르다. 처음 온 한 명의 테스터는 `run/all-v1`만 사용하면 된다.

|브랜치|담당과 목적|수정 범위|
|---|---|---|
|[main](https://github.com/hibi89/test-lab/tree/main)|진입 문서와 배포 기준|신규 실험은 직접 반영하지 않는다.|
|[baseline/v1](https://github.com/hibi89/test-lab/tree/baseline/v1)|비교 시작선|변경하지 않는 참조. GitHub 보호 정책을 설정한 것은 아니다.|
|[run/all-v1](https://github.com/hibi89/test-lab/tree/run/all-v1)|1명 전체 수행 및 통합|일곱 어댑터, 공통 코드와 검사|
|[exp/01-recovery](https://github.com/hibi89/test-lab/tree/exp/01-recovery)|[TRACEBACK · QE](../plans/01-recovery.md)|`native/01-recovery/`와 담당 시험|
|[exp/02-rag](https://github.com/hibi89/test-lab/tree/exp/02-rag)|[RuleLens](../plans/02-rag.md)|`native/02-rag/`와 담당 시험|
|[exp/03-approval](https://github.com/hibi89/test-lab/tree/exp/03-approval)|[SOVIA BOA](../plans/03-approval.md)|`native/03-approval/`와 담당 시험|
|[exp/04-sql](https://github.com/hibi89/test-lab/tree/exp/04-sql)|[MatchDesk · QE](../plans/04-sql.md)|`native/04-sql/`와 담당 시험|
|[exp/05-orbit](https://github.com/hibi89/test-lab/tree/exp/05-orbit)|[ORBIT](../plans/05-orbit.md)|`native/05-orbit/`와 담당 시험|
|[exp/06-speech](https://github.com/hibi89/test-lab/tree/exp/06-speech)|[Second Count](../plans/06-speech.md)|`native/06-speech/`와 담당 시험|
|[exp/07-tracking](https://github.com/hibi89/test-lab/tree/exp/07-tracking)|[SOVIA ML](../plans/07-tracking.md)|`native/07-tracking/`와 담당 시험|
|[results/v1](https://github.com/hibi89/test-lab/tree/results/v1)|공개 검토 결과|`reports/<run-id>/REPORT.md`와 비식별 집계만|

## 혼선 방지

- `python -B run_all.py --where`로 현재 브랜치와 담당 설계를 확인한다. 클라우드에서 브랜치가 분리된 경우 실제 SHA와 원격 분기를 대조한다. 실행 폴더 아래에 다른 프로젝트를 클론하지 않는다.
- 개별 개발로 분리할 때는 담당자, 시작 SHA, 허용 경로, 소유 파일을 먼저 기록한다. 한 파일을 다른 방에서 동시에 수정하지 않는다. 이미 전체 브랜치가 진행 중이면 해당 시점 SHA에서 전용 `trial/NN-<run-id>`를 만들고 시작점을 남긴다.
- 통합자는 기준 SHA에 대한 차이만 검토하고 명시적으로 선택한 커밋을 `run/all-v1`에 가져온다. 병합 후 가정이 깨지지 않았는지 공개 시험과 관련 새 사례를 재실행한다. 각 방의 결과를 합친 것만으로 통합 시험을 대신하지 않는다.
- 결과를 게시할 때는 필요 시 `git worktree add ../test-lab-results results/v1`로 별도 경로를 만들고 검토한 요약 파일만 복사한다. 결과 문서에 시험한 소스 SHA와 원본 버전, 보고서 자체의 저장 위치를 구분한다.
- 브랜치가 이미 사용 중이면 원격 내용을 확인한다. 다른 사람의 변경을 덮지 않는다. 승인 없는 main 병합·기준 이동·강제 푸시는 하지 않는다.
