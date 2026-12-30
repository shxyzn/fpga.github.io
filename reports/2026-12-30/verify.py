"""Recalculate the three December 2026 visits using the four public CSV files.

Run python verify.py with Python 3.9 or later. The script reads only adjacent
CSVs. It checks the public comparisons, not the original instrument readings.
The second date has no afternoon observation in this snapshot.
"""
from collections import defaultdict
import csv
import itertools
import math
from pathlib import Path
import re
from statistics import mean, median

HERE = Path(__file__).resolve().parent
VISITS = {1: ("2026-12-29", "am"), 2: ("2026-12-29", "pm"), 3: ("2026-12-30", "am")}
POLICIES = ("stay", "always_B", "early", "cumulative")
H_SET = {("A", x) for x in ("300", "83+217", "133+167", "150+150", "167+133", "217+83")}
H_SET.add(("B", "150+150"))
Q_SET = set(itertools.product(("device", "echo"), (130, 260), (1, 4), (1, 10), (1, 10),
                              ("1", "3", "5", "all")))
Q_METRICS = ("wall_s", "requests", "blocks", "cycles", "cpu_s", "tcl_s", "py_wait_s",
             "tcl_wait_s", "vio_wait_s", "py_polls", "tcl_polls", "vio_waits",
             "vio_commits", "vio_refreshes")
FIELDS = {
    "h": ("visit", "initial", "setting", "order", *(p+"_s" for p in POLICIES)),
    "q": ("visit", "mode", "n_m", "lane", "py_ms", "tcl_ms", "width", *Q_METRICS),
    "c": ("visit", "clip", "reduced", "order", "standard_frames", "packed_frames",
          *(f"t{i}_s" for i in range(1, 7))),
    "visits": ("visit", "date", "slot", "groups", "fpga", "echo", "H_s", "immediate_s",
               "small_s", "device_s", "device_residual_s", "echo_s", "echo_residual_s")
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(name):
    with (HERE/(name+".csv")).open(encoding="utf-8", newline="") as stream:
        table = csv.DictReader(stream)
        check(tuple(table.fieldnames)==FIELDS[name], "Header mismatch in "+name)
        rows = list(table)
    check(all(None not in row and all(row.values()) for row in rows), "Missing or extra field in "+name)
    check({int(r["visit"]) for r in rows}==set(VISITS), "Visit numbers in "+name)
    return rows


def duration(value):
    t = float(value)
    check(math.isfinite(t) and t>0, "Invalid elapsed time")
    return t


def h_results(rows):
    h = {(r["initial"], r["setting"]): r for r in rows}
    check(len(rows)==len(h) and set(h)==H_SET, "H coverage")
    jobs = 0
    for (_, setting), r in h.items():
        check(sorted(r["order"].split("|"))==sorted(POLICIES), "H order")
        parts = [int(x)*1_000_000 for x in setting.split("+")]
        check(sum(parts)==300_000_000 and sum(math.ceil(n/16_777_215) for n in parts)==18, "H length")
        jobs += len(parts)*len(POLICIES)
        for p in POLICIES:
            duration(r[p+"_s"])

    def immediate(setting):
        return float(h["A", setting]["always_B_s"])

    def excess(setting):
        return float(h["A", setting]["cumulative_s"]) - immediate(setting)

    return jobs, dict(H_s=excess("217+83")-excess("83+217"),
                      immediate_s=immediate("217+83")-immediate("83+217"),
                      small_s=excess("167+133")-excess("133+167"))


def q_results(rows):
    q = {}
    for r in rows:
        mode, width = r["mode"], r["width"]
        n, lane, py, tcl = (int(r[k]) for k in ("n_m", "lane", "py_ms", "tcl_ms"))
        key = (mode, n, lane, py, tcl, width)
        check(key in Q_SET and key not in q, "Q coverage")
        q[key] = duration(r["wall_s"])
        blocks = int(r["blocks"])
        sizes = [min(16_777_215, n*1_000_000-i) for i in range(0, n*1_000_000, 16_777_215)]
        check(len(sizes)==blocks and int(r["cycles"])==sum(math.ceil(b/lane) for b in sizes), "Q cycles")
        calls = 2 if width=="all" else 1+math.ceil((blocks-1)/int(width))
        check(int(r["requests"])==calls, "Q requests")
        check(all(math.isfinite(float(r[k])) and float(r[k])>=0 for k in Q_METRICS), "Q counters")
        writes, reads, waits = (int(r[k]) for k in ("vio_commits", "vio_refreshes", "vio_waits"))
        if mode=="echo":
            check(writes==reads==waits==float(r["vio_wait_s"])==0, "Echo touched VIO")
        else:
            check(writes==blocks and reads==2*blocks+waits, "VIO counters")
    check(q.keys()==Q_SET, "Q missing cells")
    result = {}
    for mode in ("device", "echo"):
        def gain(ms):
            return q[mode,260,4,ms,ms,"1"]-q[mode,260,4,ms,ms,"all"]
        result[mode+"_s"] = gain(10)-gain(1)
        result[mode+"_residual_s"] = gain(1)
    return sum(k[0]=="device" for k in q), sum(k[0]=="echo" for k in q), result


def c_results(rows):
    clips = {}
    for r in rows:
        name = r["clip"]
        check(re.fullmatch(r"v1[1-4]-p([1-9]|1[0-9]|2[0-4])",name) and name not in clips, "Clip label")
        a, b = int(r["standard_frames"]), int(r["packed_frames"])
        check(a>=b>0 and r["reduced"]==str(int(a>b)), "Frame counts")
        patterns = r["order"].split("|")
        check(len(patterns)==2 and any(p in ("AA","BB") for p in patterns)
              and any(p in ("ABBA","BAAB") for p in patterns), "Speech order")
        values = {}
        pos = 1
        for p in patterns:
            elapsed = [duration(r[f"t{i}_s"]) for i in range(pos, pos+len(p))]
            pos += len(p)
            if len(p)==2:
                values[p] = elapsed[0]-elapsed[1]
            else:
                values[p] = (mean(t for m,t in zip(p,elapsed) if m=="A") -
                             mean(t for m,t in zip(p,elapsed) if m=="B"))
        clips[name] = (a,b,values)
    check(len(clips)==8, "Speech panel size")
    return clips


def summary(v, tables):
    h,q,c = ([r for r in tables[name] if int(r["visit"])==v] for name in ("h","q","c"))
    hj,hvals = h_results(h)
    qj,replays,qvals = q_results(q)
    clips = c_results(c)
    fpga = hj+qj+6*len(clips)
    check((hj,qj,6*len(clips),fpga,replays)==(52,64,48,164,64), "Visit totals")
    date, slot = VISITS[v]
    return dict(visit=v,date=date,slot=slot,groups=len(h)+len(q)//4+len(c),
                fpga=fpga,echo=replays,**hvals,**qvals), clips


def paired(first, second):
    check(first.keys()==second.keys(), "AM and PM clips")
    pairs = []
    for clip in first:
        a,b,one = first[clip]
        c,d,two = second[clip]
        x = {**one, **two}
        check((a,b)==(c,d) and set(x)=={"AA","BB","ABBA","BAAB"}, "Unpaired speech")
        pairs.append(dict(reduced=a>b, gain=mean((x["ABBA"],x["BAAB"])), **x))
    return pairs


def show_ms(items):
    return " ".join(f"{k}={1000*x:+.3f}" for k,x in items.items())+" ms"


def headline(tables):
    a = [r for r in tables["h"] if r["initial"]=="A"]
    check(len(a)==18, "A-start count")
    wins = sum(float(r["always_B_s"])<float(r["stay_s"]) for r in a)
    print(f"H immediate B vs stay: {wins}/18 wins")
    for split in (False, True):
        delta = [float(r["stay_s"])-float(r["cumulative_s"]) for r in a
                 if ("+" in r["setting"])==split]
        print(f"H cumulative, split={split}: {sum(x>0 for x in delta)}/{len(delta)} wins")
    for setting in ("83+217","217+83"):
        runs = [r for r in a if r["setting"]==setting and r["visit"] in ("1","2")]
        times = [mean(float(r[k]) for r in runs) for k in ("always_B_s","cumulative_s")]
        print("H day 1",setting,"immediate, cumulative, gap (s):",
              *(f"{x:.6f}" for x in [*times,times[1]-times[0]]))
    by_width = defaultdict(dict)
    for r in tables["q"]:
        if r["mode"]=="device":
            k = tuple(r[i] for i in ("visit","n_m","lane","py_ms","tcl_ms"))
            by_width[r["width"]][k] = r
    one, all_rest = by_width["1"], by_width["all"]
    check(one.keys()==all_rest.keys() and len(one)==48,"Unmatched Q")
    diff = [float(one[k]["wall_s"])-float(all_rest[k]["wall_s"]) for k in one]
    base = sum(float(r["wall_s"]) for r in one.values())
    print(f"Q {sum(x>0 for x in diff)}/48 wins, median {1000*median(diff):.2f} ms, "
          f"{base:.3f} to {base-sum(diff):.3f} s, saved {sum(diff):.3f} s ({100*sum(diff)/base:.2f}%)")
    for key in ("requests","vio_commits"):
        print("Q",key,*(sum(int(r[key]) for r in group.values()) for group in (one,all_rest)))


def main():
    tables = {k:read(k) for k in FIELDS}
    check(len(tables["visits"])==3, "Visit count")
    summary_by_visit = {}
    clips = {}
    for v, source in zip(VISITS,tables["visits"]):
        row, clips[v] = summary(v,tables)
        for k, value in row.items():
            ok = abs(value-float(source[k]))<1e-10 if k.endswith("_s") else str(value)==source[k]
            check(ok, f"Visit {v} discrepancy in {k}")
        summary_by_visit[v] = {k[:-2]:x for k,x in row.items() if k.endswith("_s")}
        print(row["date"],row["slot"],show_ms(summary_by_visit[v]))
    print("3 visits, 492 FPGA jobs, 192 echo jobs. Complete days: 1/12.")
    headline(tables)
    daily = {k:median((summary_by_visit[1][k],summary_by_visit[2][k])) for k in summary_by_visit[1]}
    print("2026-12-29", show_ms(daily))
    check(not clips[1].keys() & clips[3].keys(), "Reused panel across days")
    pairs = paired(clips[1],clips[2])
    for flag in (True, False):
        group = [p for p in pairs if p["reduced"]==flag]
        check(len(group)==4,"Day 1 stratum count")
        print("C", "reduced" if flag else "same", len(group),
              show_ms({k:median(p[k] for p in group) for k in ("ABBA","BAAB","gain")}))
    print("C all 8 pairs",show_ms({k:median(p[k] for p in pairs) for k in ("gain","AA","BB")}))
    for channel in ("py","tcl","vio"):
        for target in ((5,) if channel=="vio" else (1,10)):
            jobs = [r for r in tables["q"] if r["mode"]=="device" and
                    (channel=="vio" or int(r[channel+"_ms"])==target)]
            sleeps = sum(int(r["vio_waits"]) if channel=="vio" else
                         int(r[channel+"_polls"])-int(r["requests"]) for r in jobs)
            delay = sum(float(r[channel+"_wait_s"]) for r in jobs)
            print(f"Q device {channel} {target} ms -> {1000*delay/sleeps:.3f} ms per wait")
    print("PASS. Afternoon 2026-12-30 excluded, no final hypothesis decision.")


if __name__=="__main__":
    main()
