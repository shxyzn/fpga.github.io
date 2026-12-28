"""Generate and validate an offline run sheet. No connection to a device or scheduler."""
import argparse
import csv
import hashlib
import io
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
SEED = 20261228
M = 1_000_000
COST = 3.7667196
PATTERNS = ("0132", "1203", "2310", "3021")
PARTS = ("300", "83+217", "133+167", "150+150", "167+133", "217+83")
POLLS = ("1/1", "1/10", "10/1", "10/10")
WIDTHS = ("1", "3", "5", "all")
POLICIES = ("stay", "always_B", "early", "cumulative")


def require(value, message):
    if not value:
        raise ValueError(message)


def block_count(n):
    b = min(16_777_215, (n+3)//4)
    return (n+b-1)//b


def balanced(options, index):
    return "|".join(options[int(i)] for i in PATTERNS[index % 4])


def make():
    rng = Random(SEED)
    with (ROOT/"speech.csv").open(encoding="utf-8",newline="") as stream:
        clips = [r for r in csv.DictReader(stream) if r["split"]=="test-clean"]
    require(len(clips)==96,"speech panel")
    # Interleave all four source visits, preserve the same clip for the two time slots.
    panels = []
    for v in range(11,15):
        part = [r for r in clips if int(r["visit"])==v]
        rng.shuffle(part)
        require(len(part)==24,"source size")
        panels.append(part)
    offsets = {key:rng.randrange(4) for key in (*PARTS,"Bcontrol",*POLLS)}
    rows = []
    for v in range(24):
        day, slot = divmod(v,2)
        # Cycle through all six stage orders four times.
        order = ("HQC","QCH","CHQ","HCQ","CQH","QHC")[(day+3*slot)%6]
        index = (day + 2*slot) % 4
        def put(stage,setting,methods,trials,*,initial="",input_seed="",clip="",sim=0):
            rows.append(dict(visit=v+1,day=day+1,slot=("am","pm")[slot],stage=stage,
                             setting=setting,initial=initial,input_seed=input_seed,clip=clip,
                             order=methods,fpga_jobs=trials,echo_jobs=sim))
        for stage in order:
            if stage=="H":
                traces=list(PARTS)+["Bcontrol"]
                rng.shuffle(traces)
                for key in traces:
                    cfg = "150+150" if key=="Bcontrol" else key
                    put("H",cfg,balanced(POLICIES,index+offsets[key]),4*len(cfg.split("+")),
                        initial=("B" if key=="Bcontrol" else "A"),input_seed=78001+v)
            elif stage=="Q":
                for wait in balanced(POLLS,index).split("|"):
                    settings=[(n,lane) for n in (130,260) for lane in (1,4)]
                    rng.shuffle(settings)
                    for n,lane in settings:
                        hardware_first=(day//2+slot+(lane==4)+(n==260)+POLLS.index(wait))%2==0
                        modes=("device","echo") if hardware_first else ("echo","device")
                        for kind in modes:
                            put("Q",f"{kind}:{n}:{lane}:{wait}",
                                balanced(WIDTHS,index+offsets[wait]+(lane==4)+(n==260)),
                                4 if kind=="device" else 0,sim=4 if kind=="echo" else 0,
                                input_seed=81001+2*v+(n==260))
            else:
                panel=[row for col in panels for row in col[2*day:2*day+2]]
                # Assign order before shuffling so each source visit contributes both orders.
                cells=[]
                for j,r in enumerate(panel):
                    pattern=("ABBA","BAAB")[(j+slot+day)%2]
                    control=("AA","BB")[(j//2+slot+day)%2]
                    seq=[pattern,control]
                    if (j//4+slot+day)%2:
                        seq.reverse()
                    cells.append((r,seq))
                rng.shuffle(cells)
                for r,seq in cells:
                    put("C","speech","|".join(seq),6,clip=f"v{r['visit']}-p{r['pair']}")
    return rows


def verify(rows):
    arms=defaultdict(list)
    voice=defaultdict(list)
    per_visit=Counter()
    totals=Counter()
    for r in rows:
        stage,s,v = r["stage"],r["setting"],r["visit"]
        modes=r["order"].split("|")
        per_visit[v]+=r["fpga_jobs"]
        totals[stage]+=r["fpga_jobs"]
        totals["echo"]+=r["echo_jobs"]
        if stage=="H":
            sizes=[int(x)*M for x in s.split("+")]
            require(sum(sizes)==300*M and sum(map(block_count,sizes))==18,"unmatched block count")
            require(set(modes)==set(POLICIES) and len(modes)==4,"policies")
            if len(sizes)==2:
                require(max(sizes)*15e-9<COST<sum(sizes)*15e-9,"switch point")
            arms[stage,s,r["initial"]].append(modes)
        if stage=="Q":
            kind,n,lane,polls=s.split(":")
            require(set(modes)==set(WIDTHS) and polls in POLLS and block_count(int(n)*M) in (8,16),"command setup")
            arms[stage,s].append(modes)
        if stage=="C":
            voice[r["clip"]].append((r["day"],modes))
    for key,orders in arms.items():
        require(len(orders)==24 and all(set(Counter(pos).values())=={6} for pos in zip(*orders)), key)
        for slot in (0,1):
            require(all(set(Counter(pos).values())=={3} for pos in zip(*orders[slot::2])),key)
        pairs=Counter((a,b) for order in orders for a,b in zip(order,order[1:]))
        require(len(pairs)==12 and set(pairs.values())=={6}, "carryover")
    require(len(voice)==96,"voice coverage")
    for visits in voice.values():
        require(len(visits)==2 and visits[0][0]==visits[1][0],"paired day")
        require(sorted(x for _,parts in visits for x in parts)==["AA","ABBA","BAAB","BB"],"orders")
    require(len(per_visit)==24 and set(per_visit.values())=={164},"unbalanced visits")
    require(totals=={"H":1248,"Q":1536,"C":1152,"echo":1536},"totals")
    return totals


def render(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",type=Path,help="write to a new file, refuse to overwrite")
    args=parser.parse_args()
    rows=make()
    print("Plan only:",dict(verify(rows)))
    text=render(rows)
    if args.save:
        with args.save.open("x",encoding="utf8",newline="") as out:
            out.write(text)
    else:
        require(text==(ROOT/"schedule.csv").read_text(encoding="utf8"), "schedule changed")
    print(f"{len(rows)} blocks, 24 visits, 3936 FPGA jobs planned. SHA256",hashlib.sha256(text.encode()).hexdigest())
