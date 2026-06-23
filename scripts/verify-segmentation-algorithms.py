#!/usr/bin/env python3
import argparse
import sys
import httpx


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8002")
    args = p.parse_args()
    h = {"X-Clinical-User-Id": "1", "X-Clinical-Role": "radiologist"}
    with httpx.Client(timeout=15.0, headers=h) as c:
        r = c.get(f"{args.base.rstrip('/')}/api/clinical/segmentation/algorithms")
    print("status", r.status_code)
    if r.status_code != 200:
        print(r.text[:400])
        return 1
    data = r.json()
    algs = data.get("algorithms") or []
    print("source", data.get("source"), "count", len(algs))
    for a in algs[:8]:
        print(" -", a.get("model_type"), a.get("modality"), a.get("engine"))
    demo = [a for a in algs if "demo" in str(a.get("model_type", ""))]
    print("demo_models", [x.get("model_type") for x in demo])
    return 0 if algs else 2


if __name__ == "__main__":
    sys.exit(main())