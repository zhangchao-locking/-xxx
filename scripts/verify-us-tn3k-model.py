#!/usr/bin/env python3
"""Check TN3K weight paths and optional torch load."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INF = ROOT / "inference-service"
sys.path.insert(0, str(INF))
os.chdir(INF)

def main() -> int:
    from us_tn3k.us_tn3k_loader import weights_status

    print("US_TN3K_ROOT_DIR", os.environ.get("US_TN3K_ROOT_DIR", "(unset)"))
    for seg in ("nnunet", "mkunet", "yolo"):
        st = weights_status(seg)
        print(seg, json.dumps(st, ensure_ascii=False))
    nn = weights_status("nnunet")
    if not nn.get("weights_ready"):
        print("nnunet not ready — set US_TN3K_ROOT_DIR to external project root")
        return 1
    try:
        import torch
        from us_tn3k.us_tn3k_pipeline import load_segmentation_model

        dev = torch.device("cpu")
        load_segmentation_model("nnunet", nn["path"], dev)
        print("nnunet load_state_dict OK")
    except Exception as e:
        print("load failed:", e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())