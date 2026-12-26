# 확인한 원본과 연구 자료

2026년 12월 26일 KST 기준. 전체 SHA는 [sources.json](../sources.json), 이전에 실행한 원본 파일별 Git 객체 지문은 [pilot/design/sources.json](../pilot/design/sources.json)에 있다. 링크는 가능한 한 고정 커밋을 가리킨다.

## 소유 프로젝트의 읽기 전용 출처

|기호|공개 저장소|당시 브랜치|고정 커밋|
|---|---|---|---|
|qe|hibi89/IL-LABS-Quality-Engine|main|[9c9876eaa0fc](https://github.com/hibi89/IL-LABS-Quality-Engine/tree/9c9876eaa0fc1c1f0a97ce88c715d761d25e361b)|
|ml|hibi89/IL-LABS-SOVIA|feature/sovia-ml|[69681de60544](https://github.com/hibi89/IL-LABS-SOVIA/tree/69681de60544850d6e25272e568207302f7746da)|
|sp|hibi89/IL-LABS-SOVIA|main|[32bc245cf5ff](https://github.com/hibi89/IL-LABS-SOVIA/tree/32bc245cf5ff81a951504eca2dd2994ac44f0502)|
|vc|hibi89/second-count-voice|main|[56c37f6877e3](https://github.com/hibi89/second-count-voice/tree/56c37f6877e35ee57f1a6d70208dc4ba10c31b18)|
|tr|hibi89/SOVIA-TRACEBACK|main|[0302a4694c5b](https://github.com/hibi89/SOVIA-TRACEBACK/tree/0302a4694c5b0884871bf3d465c27664c2538cda)|
|ne|hibi89/Nebius-AI-Builder-2027|main|[2141415229df](https://github.com/hibi89/Nebius-AI-Builder-2027/tree/2141415229df72c35b89aa609682b19d8953797a)|
|ma|hibi89/Machine-Age-2027|main|[beba20def67b](https://github.com/hibi89/Machine-Age-2027/tree/beba20def67bbf09e0ee7a102f03a6f3025550d8)|
|co|hibi89/Cognizant-Open-Agentic-Web-2027|main|[1d98c5dc33cc](https://github.com/hibi89/Cognizant-Open-Agentic-Web-2027/tree/1d98c5dc33cc0141bc0174c93106339d2e4a5ce3)|
|ar|hibi89/Arbitrum-Robinhood-Buildathon-2027|main|[60c157637c97](https://github.com/hibi89/Arbitrum-Robinhood-Buildathon-2027/tree/60c157637c97c1333d3abb36e111c623e9342e05)|
|tw|hibi89/Twilio-Voice-AI-Hackathon-2027|main|[0fd41e7d47a1](https://github.com/hibi89/Twilio-Voice-AI-Hackathon-2027/tree/0fd41e7d47a1d6079b610bbbb064f9a5ea78e290)|

사용할 범위는 공개 계약과 합성 시험에 필요한 파일이다. 소스가 없는 기능은 재구성이라고 밝힌다. 비공개 제품 파일은 이 저장소로 가져오지 않는다. 위 해커톤 관련 프로젝트는 설계 참조이며 출품작 간 실행 의존성이 생기지 않게 한다.

## 외부 구현의 조사 시점

|구현|검토할 원본|주의점|
|---|---|---|
|microsoft/waza|[5b1fa2dffcfa](https://github.com/microsoft/waza/tree/5b1fa2dffcfa5bf66ae966ced5c16d88db8c9baa)|오프라인 검사와 실제 작업자 실행 분리|
|Marker-Inc-Korea/AutoRAG|[38bbb4804340](https://github.com/Marker-Inc-Korea/AutoRAG/tree/38bbb48043403a7658bdb17d24b01981002f0763)|동명 과거 버전과 구분. Lite의 임시 인덱스만 사용|
|kilianhuang/intentguard|[16f3e9d41c98](https://github.com/kilianhuang/intentguard/tree/16f3e9d41c9836fbe2da03c535856b0cdf2aaa25)|검사기와 벤치마크 버전, 지원 SQL·라이선스 확인|
|Fraunhofer-IESE/badgers|[427b06c4607a](https://github.com/Fraunhofer-IESE/badgers/tree/427b06c4607a32629133073ce69ad62db7ea7a03)|원인 구조와 독립 잡음의 생성 실험 분리|
|VerDevWeb/autoQA|[8cb0988ddbf7](https://github.com/VerDevWeb/autoQA/tree/8cb0988ddbf78916eb97c5461263b9a428f42967)|실제 사이트 대신 자체 합성 화면으로 제한|
|ag-ui-protocol/ag-ui|[3b3b0dec306e](https://github.com/ag-ui-protocol/ag-ui/tree/3b3b0dec306e39ab0cda61db0a4e4c05efadc170)|이벤트 형식 버전 고정 및 업무 판정과 구분|
|mlflow/mlflow|[3f12af5aa13e](https://github.com/mlflow/mlflow/tree/3f12af5aa13e6a4769afe76c8129d81a26b7a735)|로컬 추적·파일 경로만 사용하고 기록 비용 측정|

실행에 쓰는 배포판과 이 조사 커밋은 다를 수 있다. 사용한 실제 버전을 별도 고정하고 예상과 다른 API는 해당 판본에서 재확인한다. 코드·가중치·데이터의 라이선스를 각각 검토한다. 원문 링크가 설치·상업적 사용·재배포 허용을 보증하지 않는다.

## 방법론·모델

- **01**　[Waza 오프라인 시작점](https://github.com/microsoft/waza/blob/5b1fa2dffcfa5bf66ae966ced5c16d88db8c9baa/site/src/content/docs/quick-start.mdx) · [Harness Leaderboard](https://huggingface.co/spaces/harness-hub/harness-leaderboard) · [PEB, 2612.37838](https://arxiv.org/abs/2612.37838). 같은 모델 비교와 지연·재시작 확인을 각각 적용한다. 외부 순위표에 제출하지 않는다.
- **02**　[TRIDENT, 2612.25259](https://arxiv.org/abs/2612.25259). 실제 검색 이후 선택된 근거를 대상으로 판단한다.
- **03**　[Proof-Carrying Claims, 2612.18116](https://arxiv.org/abs/2612.18116) · [Remit, 2612.14628](https://arxiv.org/abs/2612.14628). 주장 검증과 행동별 규칙 연결을 가상 승인에 응용한다.
- **04**　[IntentGuard, 2612.38209](https://arxiv.org/abs/2612.38209) · [Badgers, 2612.38777](https://arxiv.org/abs/2612.38777). 쿼리 변환과 결함 발생 과정을 각각 시험한다.
- **05**　[AG-UI 개요](https://docs.ag-ui.com/introduction). 관측 순서와 최종 업무 판정을 구분한다.
- **06**　[Cohere Transcribe 2 Nano 모델 카드](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano). 가중치 revision, 언어 설정, 전사 옵션, 모델 권리와 메모리 요구량을 실제 실행 전에 기록한다.
- **07**　[MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/). 로깅 자체의 비용과 예측 정책의 성능을 분리한다.

참조한 문서·초록의 아이디어를 실험 설계에 반영했다. 논문의 공식 구현·데이터·전체 성적을 재현했다는 주장은 포함하지 않는다.
