#!/usr/bin/env python3
"""Interactive SeamlessM4T v2 Model Downloader with Byte-Level Progress & Resume for BarBar ASR."""

import os
import sys
import fnmatch
from pathlib import Path

try:
    from dotenv import load_dotenv

    root_env = Path(__file__).resolve().parent.parent / ".env"
    if root_env.exists():
        load_dotenv(dotenv_path=root_env, override=False)
except ImportError:
    pass

if os.environ.get("HF_TOKEN") is not None and not os.environ["HF_TOKEN"].strip():
    os.environ.pop("HF_TOKEN", None)

DEFAULT_MODEL_ID = "facebook/seamless-m4t-v2-large"


def _should_skip(filename: str, ignore_patterns: list[str]) -> bool:
    for pat in ignore_patterns:
        if fnmatch.fnmatch(filename, pat):
            return True
    return False


def download(model_name: str = None):
    repo_id = (model_name or os.environ.get("ASR_MODEL") or DEFAULT_MODEL_ID).strip()
    has_token = bool(os.environ.get("HF_TOKEN"))

    print("\n" + "=" * 65)
    print(f"  [BarBar] 📥 Downloading '{repo_id}' model...")
    print(f"  Repository: https://huggingface.co/{repo_id}")
    print(f"  HF_TOKEN: {'✓ Enabled (faster download)' if has_token else '✗ Not set (.env)'}")
    print("=" * 65 + "\n")

    try:
        import huggingface_hub

        all_files = huggingface_hub.list_repo_files(repo_id=repo_id)
        has_safetensors = any(f.endswith(".safetensors") for f in all_files)

        ignore_patterns = [
            "*.msgpack",
            "*.h5",
            "tf_model*",
            "flax_model*",
            "*.md",
            ".gitattributes",
        ]
        if has_safetensors:
            ignore_patterns.extend(["*.bin", "*.bin.index.json", "*.pt", "*.pth"])

        target_files = [f for f in all_files if not _should_skip(f, ignore_patterns)]

        local_dir = None
        for idx, filename in enumerate(target_files, start=1):
            cached = huggingface_hub.try_to_load_from_cache(repo_id=repo_id, filename=filename)
            if isinstance(cached, str) and os.path.exists(cached):
                print(f"  [{idx}/{len(target_files)}] ✓ Already cached: {filename}")
                local_dir = str(Path(cached).parent)
                continue

            print(f"  [{idx}/{len(target_files)}] ⬇ Downloading: {filename} ...")
            downloaded_path = huggingface_hub.hf_hub_download(
                repo_id=repo_id,
                filename=filename,
            )
            local_dir = str(Path(downloaded_path).parent)

        print("\n" + "=" * 65)
        print(f"  ✓ '{repo_id}' model is 100% ready:")
        if local_dir:
            print(f"  {local_dir}")
        print("=" * 65 + "\n")
        return local_dir

    except Exception as e:
        print(f"\n❌ Download error ({repo_id}): {e}")
        sys.exit(1)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ASR_MODEL", DEFAULT_MODEL_ID)
    download(target)
