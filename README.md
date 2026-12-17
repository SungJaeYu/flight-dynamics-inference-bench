# Flight History Bench

**항공기의 위치와 속도를 한 시점씩 관측하면, 5초 뒤 위치를 얼마나 정확히 예측할 수 있을까?**

A reproducible benchmark for five-second aircraft position forecasts. It contains simulated observations, three kinematic baselines and an isolated evaluation runner. All reported results come from numerical methods.

[영상](Flight-History.mp4) · [60개 비행 리플레이](index.html) · [결과 표와 그래프](Flight-History.pdf) · [실험 방법](PROTOCOL.md) · [선행연구](REFERENCES.md)

[<img alt="가속 후 감속하며 선회하는 항공기의 5초 후 위치 예측" src="Cover.png" width="410">](Flight-History.mp4)

`index.html`을 내려받아 브라우저로 열면 비행과 시점을 고를 수 있다. 원 안의 점은 수평 위치, 아래 막대는 고도까지 포함한 3차원 오차다. 영상은 120초 관측을 압축 재생한다.

## 5초 뒤 위치 오차

기동 조합 30개와 JSBSim 30기종에서 각각 13번 예측했다. 세 방법에 동일한 위치와 속도, 동일한 잡음, 동일한 정답 시점을 적용했다.

| 방법 | 중앙값 | 90백분위 | 20 m 이내 |
|---|---:|---:|---:|
| CV · 등속 | 24.6 m | 77.0 m | 286/780 (36.7%) |
| CA · 등가속 | 22.3 m | 56.5 m | 323/780 (41.4%) |
| CT · 일정 선회율 | 19.7 m | 50.5 m | 395/780 (50.6%) |

선회가 반복되는 기동 조합에서 CT의 이점이 컸다. JSBSim만 보면 CT와 CV의 중앙값은 각각 19.04 m와 19.12 m였다. 기종별 한 번씩 모의한 결과라 실제 비행 전체에 적용하기 어렵다. [그룹별 결과](summary.csv)

## 과거를 얼마나 볼까?

60개 비행 모두 120초에 예측을 끝내고 같은 125초 위치로 채점했다. 속도에 직선을 맞추는 별도 등가속 추정기에서 이력 길이만 바꿨다.

| 관측 이력 | 현재만 | 10초 | 20초 | 40초 | 60초 | 90초 | 120초 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 관측 수 | 1 | 2 | 3 | 5 | 7 | 10 | 13 |
| 중앙 오차 (m) | 28.7 | 26.8 | 33.6 | 46.5 | 79.3 | 128.4 | 185.4 |

오래된 관측에 같은 가중치를 주면 선회나 가감속 전환 전의 속도까지 하나의 직선에 맞추게 된다. 이 표는 해당 추정기의 한계를 보여준다. 다른 추정기의 적정 이력 길이는 별도로 확인해야 한다. [조건별 결과](history.csv)

## 질량과 힘

궤적만으로는 질량과 힘의 절대 크기를 하나로 정하기 어렵다. 예를 들어 질량과 모든 힘을 1.5배로 바꿔도 같은 가속도를 얻는다. [계산 예제](forces.py)는 공기 밀도와 항공기 질량, 항력 계수를 알고 있다고 가정한 수평비행에서만 양력·추력·항력을 추정한다. [가정 및 식](PROTOCOL.md#질량과-힘)

## 재현

Python 3.12에서 다음 명령으로 공개된 표를 다시 계산할 수 있다. 수치 계산에는 NumPy만 필요하다.

```bash
python -m pip install numpy==2.3.5
python kinematics.py
python history.py
python forces.py
python build_demo.py
```

시뮬레이터부터 재생성하거나 모의 서버로 격리를 검증하려면 [실험 방법](PROTOCOL.md)을 참고한다. 기본 명령은 유료 모델을 호출하지 않는다. 모델 평가 계획과 실행 코드를 포함하며 모델 성능은 보고하지 않는다.

SungJae Yu · v1.0.0 · [인용 정보](CITATION.cff) · [파일 검증](SHA256SUMS)
