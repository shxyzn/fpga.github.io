"""Recompute this week's report from the four public CSV files (Python 3.9+)."""
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median, quantiles

ROOT = Path(__file__).resolve().parent


def require(ok, name):
    if not ok:
        raise ValueError(name)


def read(name, count, keys):
    with (ROOT / (name + ".csv")).open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    require(len({tuple(r[k] for k in keys.split()) for r in rows}) == len(rows) == count, name)
    for r in rows:
        for k, val in r.items():
            if k.endswith("_s") and val:
                r[k] = float(val)
                require(math.isfinite(r[k]), (name, k))
            elif val.isdigit():
                r[k] = int(val)
    return rows


def groups(rows, key):
    result = defaultdict(list)
    for row in rows:
        result[key(row)].append(row)
    return result


def diff(rows, base, candidate):
    return [r[base] - r[candidate] for r in rows]


def report(label, rows, base, candidate):
    gain = diff(rows, base, candidate)
    pct = 100 * sum(gain) / sum(r[base] for r in rows)
    print(f"{label}: {sum(g>0 for g in gain)}/{len(gain)}, median {1000*median(gain):+.2f}ms,"
          f" total {sum(gain):+.4f}s, {pct:+.3f}%")
    return gain


def circuits(data):
    check = Counter()
    cpu = {}
    for r in data:
        modes = r["order"].split("|")
        expected = {"stay","always_B","early","late" if r["stage"]=="P0" else "cumulative"}
        require(len(modes)==4 and set(modes)==expected, "policy set")
        check[r["stage"]] += 4*r["jobs"]
        key = (r["visit"],r["trace"])
        times = r["cpu1_wall_s"], r["cpu4_wall_s"]
        require(cpu.setdefault(key,times)==times, "CPU trace")
        require(max(times)<min(r[k+"_s"] for k in modes), "CPU comparison")
    require(check=={"P0":736,"H":23520} and len(cpu)==580, "workload totals")
    print("CPU traces per variant",len(cpu),"policy comparisons",4*len(data))
    control = [r for r in data if r["initial"]=="B"]
    require(len(control)==60 and all(r[m+"_switch_s"]==0 for r in control for m in r["order"].split("|")), "B reload")
    jitter = list(map(abs,diff(control,"stay_s","always_B_s")))
    print("B control |difference| median, p95 (ms)",round(1000*median(jitter),2),
          round(1000*quantiles(jitter,n=20,method="inclusive")[18],2))
    a = [r for r in data if r["initial"]=="A"]
    h = [r for r in a if r["stage"]=="H"]
    require(len(h)==560, "H cells")
    sets = groups(a,lambda r:r["trace"].split("_")[-1])
    for key in ("short","repeat","primary"):
        report(key,sets[key],"stay_s","always_B_s")
    for l,r,c in (("n08","n09","always_B_s"),("n16","n17","cumulative_s")):
        daily = []
        for key in (l,r):
            sub = sets[key]
            require(len(sub)==40, key)
            z = report(key,sub,"stay_s",c)
            print("  win / tie / loss at 50ms",sum(v>.05 for v in z),sum(abs(v)<=.05 for v in z),sum(v<-.05 for v in z))
            daily.append({k:median(diff(v,"stay_s",c)) for k,v in groups(sub,lambda x:x["day"]).items()})
        for margin in (0,.05,median(jitter)):
            print("  days across both thresholds",round(1000*margin,2),"ms",sum(
                val < -margin and daily[1][day] > margin for day,val in daily[0].items()), "/",len(daily[0]))
    print("median absolute errors (ms): load, end-to-end model",
          round(1000*median(abs(r["always_B_switch_s"]-3.7667196) for r in h),2),
          round(1000*median(abs(r["stay_s"]-r["always_B_s"]-(r["n"]*15e-9-3.7667196)) for r in h),2))
    key = lambda r:(r["visit"],r["trace"].split("_")[0])
    ref = {key(r):r for r in sets["s01"]}
    for label in ("s01","s02","s03","s06","n10"):
        sub = sets[label]
        require(len(sub)==40 and all(r["n"]==300000000 for r in sub), label)
        report(label,sub,"stay_s","cumulative_s")
        print("  extra vs s01 (ms), immediate B and cumulative", *[
            round(1000*median(r[m]-ref[key(r)][m] for r in sub),2) for m in ("always_B_s","cumulative_s")])
    return sum(check.values())


def commands(rows):
    require(Counter(x["visit"] for x in rows)=={i:24 for i in range(1,15)}, "command visits")
    for x in rows:
        # Each command starts a new block; unused lanes cannot cross that boundary.
        limit = 16_777_215
        chunks = [min(limit,x["n"]-i) for i in range(0,x["n"],limit)]
        cycles = sum((n+x["lane"]-1)//x["lane"] for n in chunks)
        require(x["individual_requests"]==x["individual_commits"]==x["grouped_commits"]==x["blocks"]
                and x["blocks"]==len(chunks) and x["grouped_requests"]==2 and x["cycles"]==cycles, "matched work")
        for arm in ("individual","grouped"):
            require(abs(x[arm+"_s"]-x[arm+"_tcl_s"]-x[arm+"_outside_tcl_s"])<1e-7, "timings")
    total = report("all commands",rows,"individual_s","grouped_s")
    for label,sub in [("replication",[r for r in rows if r["visit"]>4]),
                      *groups(rows,lambda r:r["lane"]).items(),*groups(rows,lambda r:r["order"]).items()]:
        report(str(label),sub,"individual_s","grouped_s")
    outside = sum(diff(rows,"individual_outside_tcl_s","grouped_outside_tcl_s"))
    removed = sum(diff(rows,"individual_requests","grouped_requests"))
    print(f"outside Tcl {outside:.6f}s, {100*outside/sum(total):.2f}% of savings; {removed} fewer requests")
    require(min(total)>0 and removed==4816, "P1 result")
    return 2*len(rows)


def transport(synthetic,voice):
    for rows,count in ((synthetic,64),(voice,24)):
        require(Counter(r["visit"] for r in rows)=={i:count for i in range(1,15)}, "transport visits")
        require(all(0 < r["cpu_s"] < r["packed_s"] and 0 < r["packed_frames"] <= r["standard_frames"] for r in rows), "transfer")
    part = [r for r in synthetic if r["phase"]=="holdout"]
    require(len(part)==256, "synthetic holdout")
    report("synthetic holdout",part,"standard_s","packed_s")
    report("unchanged frames",[r for r in part if r["standard_frames"]==r["packed_frames"]],"standard_s","packed_s")
    speakers = set()
    for split,sub in groups(voice,lambda x:x["split"]).items():
        by_speaker = groups(sub,lambda x:x["speaker"])
        require(len(by_speaker)==40 and speakers.isdisjoint(by_speaker), "speaker isolation")
        speakers.update(by_speaker)
        report(split,sub,"standard_s","packed_s")
        g = [median(diff(v,"standard_s","packed_s")) for v in by_speaker.values()]
        print("  speaker median (ms), positive", round(1000*median(g),2),sum(z>0 for z in g))
        for first,ss in groups(sub,lambda x:x["first"]).items():
            report("  first "+first,ss,"standard_s","packed_s")
            print("    frames removed",sum(diff(ss,"standard_frames","packed_frames")))
        same = [r for r in sub if r["packed_frames"]==r["standard_frames"]]
        second = [(r["standard_s"]-r["packed_s"])*(1 if r["first"]=="standard" else -1) for r in same]
        print("  same frames, second faster",sum(z>0 for z in second),"/",len(second),round(1000*median(second),2),"ms")
        report("  fewer frames",[r for r in sub if r["packed_frames"]<r["standard_frames"]],"standard_s","packed_s")
    return 2*(len(synthetic)+len(voice))


if __name__=="__main__":
    jobs = circuits(read("traces",640,"visit block"))
    jobs += commands(read("commands",336,"visit n lane rep"))
    jobs += transport(read("synthetic",896,"visit pair"),read("speech",336,"visit pair"))
    require(jobs==27392,"job count")
    print(f"Verified {jobs:,} FPGA jobs in the public tables.")
