import random
from pathlib import Path
from typing import Optional

import nibabel as nib
import numpy as np

SEGMENT_LABELS = {
    "liver": [255, 0, 0, 128],
    "spleen": [0, 255, 0, 128],
    "kidney_left": [0, 0, 255, 128],
    "kidney_right": [255, 255, 0, 128],
    "stomach": [255, 0, 255, 128],
    "aorta": [0, 255, 255, 128],
    "pancreas": [128, 0, 0, 128],
    "adrenal_gland_right": [0, 128, 0, 128],
    "adrenal_gland_left": [0, 0, 128, 128],
    "lung_upper_lobe_left": [128, 128, 0, 128],
    "lung_lower_lobe_left": [128, 0, 128, 128],
    "lung_upper_lobe_right": [0, 128, 128, 128],
    "lung_middle_lobe_right": [255, 128, 0, 128],
    "lung_lower_lobe_right": [128, 255, 0, 128],
    "vertebrae_L5": [0, 255, 128, 128],
    "vertebrae_L4": [128, 0, 255, 128],
    "vertebrae_L3": [255, 0, 128, 128],
    "vertebrae_L2": [0, 128, 255, 128],
    "vertebrae_L1": [255, 128, 255, 128],
    "vertebrae_T12": [128, 255, 255, 128],
}


def parse_segmentation_results(
    output_dir: Path,
    study_instance_uid: str,
    series_instance_uid: Optional[str],
    model_type: str = "default_organ",
) -> dict:
    segments = []
    total_volume = 0.0
    max_diameter = 0.0
    artifact_paths: list[str] = []

    seg_idx = 1
    for seg_path in sorted(output_dir.glob("*.nii.gz")):
        label = seg_path.stem.replace(".nii", "")
        color = SEGMENT_LABELS.get(label, [128, 128, 128, 128])
        artifact_paths.append(str(seg_path.name))

        try:
            img = nib.load(str(seg_path))
            data = img.get_fdata()
            voxel_volume_mm3 = float(np.prod(img.header.get_zooms()))
            voxel_count = int(np.count_nonzero(data))
            volume_mm3 = float(voxel_count * voxel_volume_mm3)
            diameter_mm = float(np.cbrt(max(voxel_count, 1)) * np.mean(img.header.get_zooms()))

            if volume_mm3 > 0:
                segments.append(
                    {
                        "id": seg_idx,
                        "label": label,
                        "color": color,
                        "statistics": {
                            "volume_mm3": round(volume_mm3, 2),
                            "max_diameter_mm": round(diameter_mm, 2),
                        },
                    }
                )
                total_volume += volume_mm3
                max_diameter = max(max_diameter, diameter_mm)
                seg_idx += 1
        except Exception:
            continue

    if not segments:
        segments.append(
            {
                "id": 1,
                "label": "total_segmentator_result",
                "color": [255, 0, 0, 128],
                "statistics": {"volume_mm3": 0.0, "max_diameter_mm": 0.0},
            }
        )

    return {
        "mask": {
            "format": "totalsegmentator_v1",
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "model_type": model_type,
            "artifact_dir": str(output_dir),
            "artifacts": artifact_paths,
        },
        "overlay": {
            "type": "Segmentation",
            "schema": "medimg.annotation.v1",
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "segments": segments,
        },
        "metrics": {
            "volume_mm3": round(total_volume, 2),
            "max_diameter_mm": round(max_diameter, 2),
            "mean_hu": 0.0,
            "model_type": model_type,
            "source": "totalsegmentator",
            "segment_count": len(segments),
        },
    }


def generate_mock_results(
    study_instance_uid: str,
    series_instance_uid: Optional[str],
    model_type: str = "default_organ",
) -> dict:
    segments = []
    total_volume = 0.0
    max_diameter = 0.0

    selected_organs = random.sample(list(SEGMENT_LABELS.keys()), k=random.randint(5, 10))

    for idx, organ in enumerate(selected_organs, 1):
        volume = random.uniform(5000, 50000)
        diameter = random.uniform(30, 100)

        segments.append(
            {
                "id": idx,
                "label": organ,
                "color": SEGMENT_LABELS[organ],
                "statistics": {
                    "volume_mm3": round(volume, 2),
                    "max_diameter_mm": round(diameter, 2),
                },
            }
        )
        total_volume += volume
        max_diameter = max(max_diameter, diameter)

    return {
        "mask": {
            "format": "mock_v1",
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "model_type": model_type,
        },
        "overlay": {
            "type": "Segmentation",
            "schema": "medimg.annotation.v1",
            "study_instance_uid": study_instance_uid,
            "series_instance_uid": series_instance_uid,
            "segments": segments,
        },
        "metrics": {
            "volume_mm3": round(total_volume, 2),
            "max_diameter_mm": round(max_diameter, 2),
            "mean_hu": round(random.uniform(-100, 100), 1),
            "model_type": model_type,
            "source": "mock",
            "segment_count": len(segments),
        },
    }
