"""Pluggable TotalSegmentator execution: CLI (WSL2/Linux), optional Docker, optional remote HTTP."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from config import get_settings

logger = logging.getLogger(__name__)


def resolve_totalsegmentator_cli(cli_name: str | None = None) -> str:
    """Prefer the venv entrypoint next to the running Python (avoids broken Windows PATH wrappers)."""
    settings = get_settings()
    name = cli_name or settings.totals_segmentator_cli or "TotalSegmentator"
    if Path(name).is_absolute():
        return name
    # Do not resolve sys.executable: venv python is often a symlink into /usr/bin.
    venv_cli = Path(sys.executable).parent / name
    if venv_cli.is_file():
        return str(venv_cli)
    found = shutil.which(name)
    return found or name


class SegmentationRunner(ABC):
    @abstractmethod
    def run(self, input_dir: Path, output_dir: Path) -> Path:
        ...


class CliTotalSegmentatorRunner(SegmentationRunner):
    """Call `TotalSegmentator` on PATH or TOTALS_SEGMENTATOR_CLI (recommended on WSL2/Linux)."""

    def __init__(self) -> None:
        settings = get_settings()
        self.cli = resolve_totalsegmentator_cli(settings.totals_segmentator_cli)
        self.mode = settings.totals_segmentator_mode
        self.task = settings.totals_segmentator_task
        self.timeout_sec = settings.totals_segmentator_timeout_sec

    def run(self, input_dir: Path, output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            self.cli,
            "-i",
            str(input_dir),
            "-o",
            str(output_dir),
            "--task",
            self.task,
        ]
        if self.mode == "fast":
            cmd.append("--fast")

        logger.info("Running CLI: %s", " ".join(cmd))
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=self.timeout_sec,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"TotalSegmentator CLI failed (code {result.returncode}): {result.stderr or result.stdout}"
            )
        return output_dir


class DockerTotalSegmentatorRunner(SegmentationRunner):
    """Optional: docker run wasserth/totalsegmentator (not recommended on Windows)."""

    def __init__(self) -> None:
        settings = get_settings()
        self.image = settings.totals_segmentator_image
        self.mode = settings.totals_segmentator_mode
        self.task = settings.totals_segmentator_task
        self.timeout_sec = settings.totals_segmentator_timeout_sec
        self.work_dir = Path(settings.work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)

    def run(self, input_dir: Path, output_dir: Optional[Path] = None) -> Path:
        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp(dir=self.work_dir, prefix="seg_output_"))
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        cmd = [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{input_dir.absolute()}:/input:ro",
            "-v",
            f"{output_dir.absolute()}:/output",
            self.image,
            "-i",
            "/input",
            "-o",
            "/output",
            "--task",
            self.task,
        ]
        if self.mode == "fast":
            cmd.append("--fast")

        logger.info("Running Docker TotalSegmentator image=%s", self.image)
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout_sec)
        if result.returncode != 0:
            raise RuntimeError(f"TotalSegmentator docker failed: {result.stderr}")

        return output_dir


def get_runner() -> SegmentationRunner:
    settings = get_settings()
    backend = (settings.totals_segmentator_backend or "cli").lower()
    if backend == "docker":
        return DockerTotalSegmentatorRunner()
    if backend == "cli":
        return CliTotalSegmentatorRunner()
    raise ValueError(f"Unknown TOTALS_SEGMENTATOR_BACKEND={backend} (use cli|docker)")


def get_segment_list(output_dir: Path) -> list[Path]:
    seg_files = sorted(output_dir.glob("*.nii.gz"))
    return seg_files
