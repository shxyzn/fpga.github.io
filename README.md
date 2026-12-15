# FPGA Experiment Monitor

FPGA 실험 결과를 기록하고 추이를 모니터링하는 GitHub Pages 사이트입니다.

## 실험 분석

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

`_data/results/` 안의 `2026-12-0*` 예시 파일들은 지워도 됩니다.

## 로컬 미리보기 (선택)

```bash
gem install jekyll && jekyll serve
```
