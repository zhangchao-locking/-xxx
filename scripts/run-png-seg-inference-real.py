"""Batch inference for pancreas PNG mini benchmark — trained pixel logistic model.

Trains on F:\\archive positive pairs (excluding benchmark holdout source IDs),
predicts binary masks for benchmark images into predictions_real/.

Model: sklearn LogisticRegression on (intensity, x, y, intensity^2) at 128x128,
upsampled to 512x512 with NEAREST. This is a real trained model, not identity copy.

Usage:
  python scripts/run-png-seg-inference-real.py
  python scripts/run-png-seg-inference-real.py --train-count 60 --out data/benchmarks/pancreas_png_mini/predictions_real
"""

from __future__ import annotations

import argparse
import json
import random
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARCHIVE = Path(r"F:\archive")
DEFAULT_BENCHMARK = ROOT / "data" / "benchmarks" / "pancreas_png_mini"
IMG_ID_RE = re.compile(r"img_(\d+)\.png$", re.I)
MSK_ID_RE = re.compile(r"mask_(\d+)\.png$", re.I)
INFER_SIZE = 128


def _load_manifest_holdout_ids(manifest_path: Path) -> set[str]:
    if not manifest_path.is_file():
        return set()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {str(s.get("source_image_id")) for s in data.get("samples") or [] if s.get("source_image_id")}


def _list_archive_ids(images_dir: Path) -> list[str]:
    ids = []
    for p in images_dir.glob("*.png"):
        m = IMG_ID_RE.match(p.name)
        if m:
            ids.append(m.group(1))
    return ids


def _resize_pair(img: np.ndarray, msk: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    pil_i = Image.fromarray(img.astype(np.uint8))
    pil_m = Image.fromarray((msk.astype(np.uint8) * 255))
    pil_i = pil_i.resize((size, size), Image.BILINEAR)
    pil_m = pil_m.resize((size, size), Image.NEAREST)
    return np.array(pil_i), np.array(pil_m) > 127


def _load_archive_pair(archive: Path, sid: str) -> tuple[np.ndarray, np.ndarray]:
    img = np.array(Image.open(archive / "images" / "positive" / f"img_{sid}.png").convert("L"))
    msk = np.array(Image.open(archive / "masks" / "positive" / f"mask_{sid}.png").convert("L")) > 127
    return _resize_pair(img, msk, INFER_SIZE)


def _build_training_matrix(archive: Path, train_ids: list[str], seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    for sid in train_ids:
        img, msk = _load_archive_pair(archive, sid)
        h, w = img.shape
        yy, xx = np.mgrid[0:h, 0:w]
        feats = np.stack(
            [
                img.ravel().astype(np.float32),
                xx.ravel().astype(np.float32) / w,
                yy.ravel().astype(np.float32) / h,
                (img.ravel().astype(np.float32) / 255.0) ** 2,
            ],
            axis=1,
        )
        y = msk.ravel().astype(np.int8)
        fg = np.where(y == 1)[0]
        bg = np.where(y == 0)[0]
        if not len(fg):
            continue
        n_bg = min(len(bg), max(len(fg) * 4, 200))
        idx = np.concatenate([fg, rng.choice(bg, size=n_bg, replace=False)])
        xs.append(feats[idx])
        ys.append(y[idx])
    if not xs:
        raise RuntimeError("no training pixels collected — check archive paths")
    return np.vstack(xs), np.concatenate(ys)


def _train_classifier(X: np.ndarray, y: np.ndarray) -> LogisticRegression:
    clf = LogisticRegression(max_iter=800, class_weight="balanced", random_state=42)
    clf.fit(X, y)
    return clf


def _predict_mask(clf: LogisticRegression, img512: np.ndarray) -> np.ndarray:
    img, _ = _resize_pair(img512, np.zeros_like(img512, dtype=bool), INFER_SIZE)
    h, w = img.shape
    yy, xx = np.mgrid[0:h, 0:w]
    feats = np.stack(
        [
            img.ravel().astype(np.float32),
            xx.ravel().astype(np.float32) / w,
            yy.ravel().astype(np.float32) / h,
            (img.ravel().astype(np.float32) / 255.0) ** 2,
        ],
        axis=1,
    )
    pred_small = clf.predict(feats).reshape(h, w)
    pred512 = np.array(
        Image.fromarray((pred_small.astype(np.uint8) * 255)).resize((512, 512), Image.NEAREST)
    ) > 127
    pred512 = ndimage.binary_opening(pred512, structure=np.ones((3, 3), dtype=bool))
    lab, n = ndimage.label(pred512)
    if n > 1:
        counts = np.bincount(lab.ravel())
        counts[0] = 0
        pred512 = lab == counts.argmax()
    return pred512


def main() -> int:
    parser = argparse.ArgumentParser(description="PNG benchmark real inference (logistic pixel model)")
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--out", type=Path, default=None, help="prediction output dir")
    parser.add_argument("--train-count", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out_dir = args.out or (args.benchmark / "predictions_real")
    manifest_path = args.benchmark / "manifest.json"
    holdout = _load_manifest_holdout_ids(manifest_path)

    images_dir = args.archive / "images" / "positive"
    all_ids = _list_archive_ids(images_dir)
    train_pool = [sid for sid in all_ids if sid not in holdout]
    if len(train_pool) < 10:
        raise SystemExit(f"insufficient training pool: {len(train_pool)}")

    rng = random.Random(args.seed)
    train_ids = rng.sample(train_pool, min(args.train_count, len(train_pool)))

    print(f"Training on {len(train_ids)} archive pairs (holdout {len(holdout)} benchmark ids)...")
    X, y = _build_training_matrix(args.archive, train_ids, args.seed)
    clf = _train_classifier(X, y)

    out_dir.mkdir(parents=True, exist_ok=True)
    for f in out_dir.glob("case_*.png"):
        f.unlink()

    images_in = args.benchmark / "images"
    cases = sorted(images_in.glob("case_*.png"))
    if not cases:
        raise SystemExit(f"no benchmark images in {images_in}")

    run_meta = {
        "schema": "medimg.research.png_inference_run.v1",
        "model": "sklearn_logistic_pixel_v1",
        "model_description": "LogisticRegression on (intensity, x_norm, y_norm, intensity^2) at 128x128",
        "train_archive": str(args.archive),
        "train_sample_count": len(train_ids),
        "train_ids": train_ids,
        "holdout_source_ids": sorted(holdout),
        "infer_resize": INFER_SIZE,
        "upsample": "512 NEAREST",
        "postprocess": "binary_opening 3x3 + largest connected component",
        "binarization": "predict_proba threshold via sklearn predict (0/1)",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "output_dir": str(out_dir),
    }

    for case_path in cases:
        img = np.array(Image.open(case_path).convert("L"))
        pred = _predict_mask(clf, img)
        out_path = out_dir / case_path.name
        Image.fromarray((pred.astype(np.uint8) * 255)).save(out_path)

    run_meta_path = out_dir / "run_config.json"
    run_meta_path.write_text(json.dumps(run_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {len(cases)} masks to {out_dir}")
    print(f"Run config: {run_meta_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
