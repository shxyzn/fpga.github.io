# FPGA Experiment Monitor

FPGA 실험 결과를 기록하고 추이를 모니터링하는 GitHub Pages 사이트입니다.

## 실험 분석

**[2026년 12월 30일 · 회로 교체를 미루면 얼마나 늦어질까?](reports/2026-12-30/index.md)**

[웹에서 읽기](https://shxyzn.github.io/fpga.github.io/reports/2026-12-30/) · [PDF 내려받기](https://shxyzn.github.io/fpga.github.io/reports/2026-12-30/report.pdf) · [비교 데이터와 검산 코드](reports/2026-12-30/)

12월 30일 오전까지 본실험 3/24회차, 실물 492회를 마쳤습니다. 29일에는 큰 작업부터 주면 회로 교체를 미룬 데 따른 지연이 작은 작업부터 줄 때보다 **2.116초** 컸습니다. 오전과 오후가 모두 있는 날은 아직 하루입니다. 이번 중간 보고서는 과거 실험과 연결해 무엇을 더 확인해야 하는지 설명합니다.

저장소 루트에서 `python reports/2026-12-30/verify.py`를 실행하면 함께 공개한 CSV 4개로 회로 교체, 명령 묶음, 음성 전송 결과를 재계산합니다.

**[2026년 12월 28일 · 같은 3억 개를 나누자 회로 선택의 승패가 바뀌었다](reports/2026-12-28/index.md)**

12월 21~27일 14회차에서 **27,392회**를 검증했습니다. 누적량으로 회로를 바꾸는 정책은 같은 3억 개를 한 번에 받으면 A 유지보다 40쌍 모두 빨랐고, 둘로 나누면 40쌍 모두 느렸습니다. 제어 명령을 묶으면 총시간이 17.78% 줄었습니다. 실제 음성의 전송 순서와 CPU 대조 결과도 함께 공개했습니다.

[조건별 비교 그래프](https://shxyzn.github.io/fpga.github.io/reports/2026-12-28/explore.html) · [원자료와 검산 코드](reports/2026-12-28/) · [후속 설계](reports/2026-12-28/protocol.md) · [사전 순서표](reports/2026-12-28/schedule.csv)

저장소 루트에서 `python reports/2026-12-28/verify.py`로 결과를, `python reports/2026-12-28/design.py`로 다음 실험의 배치를 검산할 수 있습니다. 두 명령 모두 보드를 제어하지 않습니다. 12월 10~18일 본 측정과 이번 주를 합치면 43,056회입니다. 서로 다른 입력과 방법이 포함돼 있어 실험별로 분석합니다.

**[2026년 12월 21일 종합 보고서 · 회로 선택을 앞당겨 줄인 37초는 어디서 왔나](reports/2026-12-21/index.md)**

12월 18일까지 마친 본 측정 **15,664회**를 정리했습니다. 새 입력 224쌍 중 186쌍에서 첫 블록 전에 결정한 쪽이 빨랐고, 총시간은 2.50% 줄었습니다. 양쪽 모두 빠른 회로 B를 선택한 구간이 순절감의 86.1%를 차지했습니다. B의 최초 적재 비용, CPU 대조와 원격 요청 비용을 별도 분석했습니다.

[입력 크기와 적재 비용을 바꿔 보기](https://shxyzn.github.io/fpga.github.io/reports/2026-12-21/explore.html) · [연표와 데이터 사전](reports/2026-12-21/methods.md) · [비교 자료 7개와 검산 코드](reports/2026-12-21/)

저장소 루트에서 `python reports/2026-12-21/verify.py`를 실행하면 공개한 CSV만으로 비교 통계와 모형 집계를 대조합니다. 초기 비교 1,751회와 CPU·시뮬레이션은 본 측정 합계에서 제외했습니다. 12월 15일 보고서의 8,496회는 위 합계에 포함됩니다.

**[2026년 12월 15일 최종 · 회로 교체와 데이터 전송](reports/2026-12-15/index.md)**

Mizar-Z7과 UNO Q에서 검증한 8,496회 실측을 정리했습니다. 새 입력 3억 개에서 연결을 유지하면 12회 중 11회 빨랐습니다. [오전·오후 검증 결과](reports/2026-12-15/holdout.csv)에는 승수와 시간 차이, 가장 느렸던 시행의 응답 시간이 담겨 있습니다.

[그래프](reports/2026-12-15/crossover.png) · [입력 크기별 비교](reports/2026-12-15/crossover.csv) · [세션별 비용](reports/2026-12-15/sessions.csv) · [버퍼 전송](reports/2026-12-15/buffer.csv)

## 실험 모니터

- 사이트 주소: **https://shxyzn.github.io/fpga.github.io/**
- 별도 빌드 도구 없음 — GitHub Pages(Jekyll)가 `_data/results/` 의 파일들을 모아 `results.json` 을 만들고, `index.html` 이 그걸 읽어 표/차트로 보여줍니다.

## 결과 올리는 법

`_data/results/` 에 실험 1건당 파일 1개(`.yml` 또는 `.json`)를 추가하고 `main` 에 푸시하면 1–2분 뒤 사이트에 반영됩니다.
GitHub 웹에서 **Add file → Create new file** 로 `_data/results/2026-12-10_my_exp.yml` 처럼 만들어도 됩니다.

```yaml
name: FIR pipelined          # 표시 이름
date: 2026-12-03             # YYYY-MM-DD (차트 x축)
design: fir_filter           # 같은 design끼리 차트에서 선으로 연결
board: ZCU104                # 선택
status: pass                 # pass | fail | running
tags: [pipeline, timing]     # 선택
metrics:                     # 숫자면 아무 키나 OK → 표 열/차트 지표로 자동 추가
  lut: 19105
  ff: 26870
  bram: 16
  dsp: 96
  fmax_mhz: 312.8
  wns_ns: 0.087
  power_w: 3.02
notes: |                     # 선택, 행을 누르면 보임
  MAC 체인에 2단 파이프라인 추가.
links:                       # 선택
  - label: timing report
    url: https://...
```

`lut, ff, bram, dsp, uram, fmax_mhz, wns_ns, tns_ns, whs_ns, power_w, latency_cycles, latency_us, throughput_gbps, accuracy` 는 보기 좋은 이름으로 표시되고, 그 외 키는 키 이름 그대로 표시됩니다.

### 커맨드라인 도우미

```bash
python3 scripts/new_result.py "FIR pipelined v2" --design fir_filter --board ZCU104 \
  --status pass --tags pipeline -m lut=19105 -m fmax_mhz=312.8 -m wns_ns=0.087 \
  --notes "2단 파이프라인"
git add _data/results && git commit -m "result: FIR pipelined v2" && git push
```

`_data/results/`에는 실제 실험 기록이 들어 있습니다. 예비 검증과 본 측정의 범위는 [실험 연표](reports/2026-12-21/methods.md)를 참고하세요.

## 로컬 미리보기 (선택)

```bash
gem install jekyll && jekyll serve
```
