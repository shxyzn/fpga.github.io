"""Recompute the published results from the adjacent CSVs, Python 3.9+."""
import csv
from collections import Counter
from math import isclose, isfinite
from pathlib import Path
from statistics import median, quantiles

ROOT = Path(__file__).resolve().parent


def check(test, label):
    if not test:
        raise ValueError(label)


def rows(file, count, key, methods=()):
    with (ROOT / file).open(encoding="utf-8", newline="") as f:
        values = list(csv.DictReader(f))
    check(len(values) == count, file)
    check(len({tuple(r[k] for k in key.split()) for r in values}) == count, file + " duplicate")
    for r in values:
        for name, item in r.items():
            if name.endswith(("_s", "_ms", "_pct")):
                check(isfinite(float(item)), file + " invalid number")
        if methods:
            check(sorted(r["order"].split("|")) == sorted(methods), file + " order")
            check(all(float(r[m + "_s"]) > 0 for m in methods), file + " time")
    return values


def summary(data, candidate, baseline):
    times = [float(r[baseline + "_s"]) for r in data]
    gains = [b - float(r[candidate + "_s"]) for r, b in zip(data, times)]
    losses = [-1000 * g for g in gains]
    return dict(pairs=len(data), wins=sum(g > 0 for g in gains), ties=gains.count(0),
                gain_s=sum(gains), baseline_s=sum(times), gain_pct=100 * sum(gains) / sum(times),
                median_gain_ms=1000 * median(gains), max_loss_ms=max(losses),
                p95_loss_ms=quantiles(losses, n=20, method="inclusive")[18])


def subset(scope, level, group):
    def match(r):
        if scope == "all":
            return level in ("confirm", "all")
        if scope in ("n", "size"):
            return r["n"] == level
        if scope in ("lanes", "early_then_late_lane"):
            return f"{r['early_lane']}-{r['late_lane']}" == level.replace("_", "-")
        if scope.startswith("primary_") and r["n"] != "260000000":
            return False
        if scope.endswith("visit"):
            return r["visit"] == level
        if scope.endswith("first"):
            order = r["order"].split("|")
            return min(("early", "pc"), key=order.index) == level
        raise ValueError(scope)
    return [r for r in group if match(r)]


def verify_table(table, early):
    for spec in table:
        phase = [r for r in early if r["phase"] == spec.get("phase", "confirm")]
        group = subset(spec.get("scope", spec.get("by")), spec.get("level", spec.get("value")), phase)
        stats = summary(group, spec.get("candidate", "early"), spec.get("baseline", "pc"))
        if "by" in spec:
            pred = [float(r["predicted_gain_s"]) for r in group]
            stats.update(predicted_sum_s=sum(pred), predicted_median_ms=median(pred)*1000,
                         median_abs_residual_ms=median(abs(float(r["residual_s"])) for r in group)*1000)
        for k, v in stats.items():
            if k in spec:
                # The CSVs independently round seconds and milliseconds.
                check(isclose(v, float(spec[k]), rel_tol=0, abs_tol=0.00002), (spec, k, v))


def main():
    fixed = rows("pilot-fixed.csv", 179, "series n rep")
    generated = rows("pilot-generated.csv", 40, "n rep")
    buf = rows("buffer-pairs.csv", 1440, "batch n rep", ("direct","buffer1","buffer3","cached"))
    switch = rows("switch-pairs.csv", 572, "stage n rep",
                  ("keep1","forced1to4","warm4","pc","uno_persistent","uno_fresh"))
    early = rows("early-pairs.csv", 896, "n rep",
                 ("keep1","forced1to4","pc","early","uno_persistent","uno_fresh",
                  "gated_uno_persistent","gated_uno_fresh"))
    check(Counter(x["stage"] for x in switch) ==
          dict(same_day=20, prior=96, train=396, holdout=60), "switch split")
    check(Counter(x["phase"] for x in early) == dict(explore=672, confirm=224), "early split")
    check(Counter(x["batch"] for x in buf) == {str(i):20 for i in range(1,73)}, "buffer batches")
    check(len({x["session"] for x in buf}) == 73, "buffer sessions")
    guard = [x for x in fixed if x["series"] == "uno_guard"]
    check(len(guard) == 60 and all(x["origin"] == "keep_before_query" for x in guard), "UNO guard")
    main_switch = [x for x in switch if x["stage"] in ("train", "holdout")]
    pilots = len(fixed)*5 + len(generated)*4 + (len(switch)-len(main_switch))*6
    count = len(buf)*4 + len(main_switch)*6 + len(early)*8
    check((pilots, count) == (1751, 15664), "denominators")
    print(f"Separate early comparisons {pilots:,} / Main FPGA executions {count:,}")
    for mode in ("buffer3","cached"):
        wins = sum(float(x["cpu_s"]) < float(x[mode+"_s"]) for x in buf)
        print("CPU vs",mode,wins,"/",len(buf))
        check(wins == {"buffer3":1440,"cached":1423}[mode], "buffer wins")
    big = [x for x in buf if x["n"] == "4096"]
    print("4096 items, median upload share %.2f%%" % (100*median(
        float(x["buffer3_upload_s"])/float(x["buffer3_s"]) for x in big)))
    for stage in ("train","holdout","both"):
        part = [r for r in main_switch if stage in ("both",r["stage"])]
        for charge in (0,1):
            gain = [float(r["pc_s"])-float(r["warm4_s"])-charge*float(r["B_load_s"]) for r in part]
            print(f"B vs PC, {stage}, charge B load {charge}: {sum(g>0 for g in gain)}/{len(gain)}, median {median(gain):.5f}s")
    for x in early:
        n, c = int(x["n"]), float(x["cal_s"])
        first = 16777215
        gain = float(x["pc_s"])-float(x["early_s"])
        model = max(0,n*15e-9-c) - max(0,(n-first)*15e-9-c)
        check((int(x["visit"]) <= 6) == (x["phase"] == "explore"), "phase")
        check(abs(gain-float(x["measured_gain_s"])) < 2e-8, "gain")
        check(abs(model-float(x["predicted_gain_s"])) < 2e-8, "model")
        check(abs(gain-model-float(x["residual_s"])) < 3e-8, "residual")
        for key, length in (("early_lane",n), ("late_lane",n-first)):
            check(int(x[key]) == (4 if length*15e-9 > c else 1), "lane")
    verify_table(rows("early-comparisons.csv", 213, "candidate baseline scope level"), early)
    verify_table(rows("mechanism.csv", 44, "phase by value"), early)
    confirm = [r for r in early if r["phase"] == "confirm"]
    check(len({r["cal_s"] for r in confirm}) == 1, "frozen policy")
    p = summary(subset("n","260000000",confirm), "early","pc")
    print("260M: {wins}/{pairs}, median gain {median_gain_ms:.2f}ms, p95 loss {p95_loss_ms:.2f}ms".format(**p))
    total = summary(confirm,"early","pc")
    bb = summary(subset("lanes","4-4",confirm),"early","pc")
    print("All sizes: {wins}/{pairs}, gain {gain_s:.4f}s ({gain_pct:.2f}%)".format(**total))
    print("B/B share %.1f%%" % (100*bb["gain_s"]/total["gain_s"]))
    for route in ("fresh","persistent"):
        s = summary(confirm,"gated_uno_"+route,"uno_"+route)
        print(route, "skipped",sum(int(r["bypass_"+route]) for r in confirm), "gain %.2f%%" % s["gain_pct"])
    print("Verified 213 policy comparisons and 44 model summaries.")


if __name__ == "__main__":
    main()
