# 선행연구와 인용

| 연구 | 관련성 |
|---|---|
| [Alligier, Gianazza & Durand (2013)](https://doi.org/10.1016/j.trc.2013.08.006) | 상승 궤적을 예측하기 위해 과거 자료에서 추력과 질량에 관한 정보를 학습했다. |
| [Sun, Blom, Ellerbroek & Hoekstra (2018)](https://repository.tudelft.nl/record/uuid:2b02d90b-9c33-49af-82bb-d32fd4061919) | ADS-B와 Mode S에서 얻은 위치·속도·바람을 기체 성능 모형 및 입자 필터와 결합해 질량과 추력 설정을 추정했다. 측정 잡음의 영향과 실측 비행 검증을 다뤘다. |
| [Luo & Zhou (2025), FTP-LLM](https://arxiv.org/abs/2501.17459) | ADS-B 자료를 이용해 언어모델을 비행 궤적 예측에 맞게 미세조정했다. 단일 단계 및 다단계 예측을 평가했다. |

이 개인 프로젝트는 관측 공개 순서와 정답 시각을 고정하고 계산법을 바꿔 볼 수 있는 작은 실험이다. 선행연구와 입력 정보, 예측 시간, 학습 여부가 달라 수치를 직접 비교하지 않는다. 연구 주제의 최초성을 주장하지 않는다.

논문으로 확장하려면 기종마다 여러 기동과 중량 조건을 교차 배정하고, 잡음과 모델 실행을 독립적으로 반복해야 한다. 비행 단위 불확실성, 가용 정보가 동일한 비교 기법, 학습에 쓰이지 않은 실제 항적, 검증 가능한 질량·추력 정답도 필요하다.

## 인용

SungJae Yu (2026). *Flight History Bench*, v1.0.0. https://github.com/SungJaeYu/flight-history-bench

[CITATION.cff](CITATION.cff)는 저자와 버전을, [SHA256SUMS](SHA256SUMS)는 파일별 해시를 기록한다. 공개 이력은 원격 저장소의 커밋과 함께 확인할 수 있다. 해시는 파일 동일성을 검증하는 데 쓴다.

[GitHub 인용 파일 안내](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files) · [JSBSim](https://github.com/JSBSim-Team/jsbsim)
