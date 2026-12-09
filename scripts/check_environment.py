from __future__ import annotations

import os
import platform
import subprocess
import sys


def windows_display_name() -> str:
    """Windows 11 still reports NT version 10.0; use the build number to label it."""
    if platform.system() != "Windows":
        return f"{platform.system()} {platform.release()}"
    try:
        version = sys.getwindowsversion()
        major, minor, build = version.major, version.minor, version.build
        if major == 10 and build >= 22000:
            return f"Windows 11 (build {build})"
        if major == 10:
            return f"Windows 10 (build {build})"
        return f"Windows {major}.{minor} (build {build})"
    except Exception:
        return f"Windows (reported release {platform.release()})"


def main() -> int:
    print("========== OS ==========")
    print(f"System: {windows_display_name()}")
    print(f"Version: {platform.version()}")
    print(f"Architecture: {platform.machine()}")

    print("\n========== Python / Conda ==========")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Executable: {sys.executable}")
    print(f"CONDA_DEFAULT_ENV: {os.getenv('CONDA_DEFAULT_ENV', '(not set)')}")

    print("\n========== NVIDIA-SMI ==========")
    try:
        result = subprocess.run(
            ["nvidia-smi"], check=False, capture_output=True, text=True, timeout=15
        )
        print(result.stdout.strip() or result.stderr.strip() or "(no output)")
        print(f"nvidia-smi exit code: {result.returncode}")
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        print(f"nvidia-smi unavailable: {exc}")

    print("\n========== PyTorch / CUDA ==========")
    try:
        import torch
    except ImportError:
        print("PyTorch: NOT INSTALLED")
        return 0

    print(f"PyTorch: {torch.__version__}")
    print(f"PyTorch CUDA build: {torch.version.cuda}")
    available = torch.cuda.is_available()
    print(f"torch.cuda.is_available(): {available}")
    if not available:
        print("GPU test: SKIPPED (CUDA unavailable to this PyTorch build)")
        return 0

    try:
        device = torch.device("cuda:0")
        print(f"GPU: {torch.cuda.get_device_name(device)}")
        free_bytes, total_bytes = torch.cuda.mem_get_info(device)
        print(f"VRAM total: {total_bytes / (1024**3):.2f} GiB")
        print(f"VRAM free: {free_bytes / (1024**3):.2f} GiB")
        a = torch.randn((1024, 1024), device=device)
        b = torch.randn((1024, 1024), device=device)
        c = a @ b
        torch.cuda.synchronize(device)
        print(f"GPU matrix test: PASS; shape={tuple(c.shape)}")
        print(f"GPU result finite: {bool(torch.isfinite(c).all().item())}")
        del a, b, c
        torch.cuda.empty_cache()
    except Exception as exc:
        print(f"GPU matrix test: FAIL: {type(exc).__name__}: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
