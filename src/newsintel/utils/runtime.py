import importlib.metadata as md
import platform
import subprocess
import sys
from pathlib import Path


def runtime_metadata(root: Path) -> dict:
    versions = {}
    for name in ("newsintel", "numpy", "pandas", "pyarrow", "pydantic", "torch", "transformers",
                 "scikit-learn", "tokenizers", "Sastrawi"):
        try:
            versions[name] = md.version(name)
        except md.PackageNotFoundError:
            versions[name] = None
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root,
                                         text=True, stderr=subprocess.DEVNULL).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True).strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = None, None
    gpu = {"torch_installed": False, "cuda_available": None, "devices": []}
    try:
        import torch
        available = torch.cuda.is_available()
        gpu = {"torch_installed": True, "cuda_available": available,
               "cuda_version": torch.version.cuda,
               "devices": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]}
    except ModuleNotFoundError as exc:
        if exc.name != "torch":
            raise
    return {"python": sys.version, "platform": platform.platform(), "cpu": platform.processor(),
            "git_commit": commit, "git_dirty": dirty, "versions": versions, "gpu": gpu}
