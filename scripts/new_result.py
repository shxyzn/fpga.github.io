#!/usr/bin/env python3
"""실험 결과 파일(_data/results/*.yml)을 만드는 도우미.

예)
  python3 scripts/new_result.py "FIR pipelined v2" --design fir_filter --board ZCU104 \
      --status pass --tags pipeline,timing \
      -m lut=19105 -m ff=26870 -m dsp=96 -m fmax_mhz=312.8 -m wns_ns=0.087 \
      --notes "2단 파이프라인" --link "report=https://..."

만든 뒤:  git add _data/results && git commit -m "result: ..." && git push
"""
import argparse, datetime, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "_data" / "results"


def num(v):
    try:
        f = float(v)
        return int(f) if f.is_integer() and "." not in v else f
    except ValueError:
        sys.exit(f"metric 값이 숫자가 아닙니다: {v}")


def q(s):  # YAML-safe string (JSON string is valid YAML)
    return json.dumps(s, ensure_ascii=False)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("name")
    p.add_argument("--date", default=datetime.date.today().isoformat())
    p.add_argument("--design", required=True)
    p.add_argument("--board", default="")
    p.add_argument("--status", default="pass", choices=["pass", "fail", "running"])
    p.add_argument("--tags", default="")
    p.add_argument("-m", "--metric", action="append", default=[], metavar="KEY=VALUE")
    p.add_argument("--notes", default="")
    p.add_argument("--link", action="append", default=[], metavar="LABEL=URL")
    a = p.parse_args()

    slug = re.sub(r"[^a-z0-9]+", "_", f"{a.design}_{a.name}".lower()).strip("_")[:60]
    path = OUT / f"{a.date}_{slug}.yml"
    i = 2
    while path.exists():
        path = OUT / f"{a.date}_{slug}_{i}.yml"; i += 1

    lines = [f"name: {q(a.name)}", f"date: {a.date}", f"design: {q(a.design)}"]
    if a.board: lines.append(f"board: {q(a.board)}")
    lines.append(f"status: {a.status}")
    tags = [t.strip() for t in a.tags.split(",") if t.strip()]
    if tags: lines.append(f"tags: {json.dumps(tags, ensure_ascii=False)}")
    if a.metric:
        lines.append("metrics:")
        for kv in a.metric:
            k, _, v = kv.partition("=")
            lines.append(f"  {k.strip()}: {num(v.strip())}")
    if a.notes:
        lines.append("notes: |")
        lines += ["  " + l for l in a.notes.splitlines()]
    if a.link:
        lines.append("links:")
        for kv in a.link:
            label, _, url = kv.partition("=")
            lines += [f"  - label: {q(label)}", f"    url: {q(url)}"]

    OUT.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
