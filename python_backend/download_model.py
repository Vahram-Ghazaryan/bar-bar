#!/usr/bin/env python3
"""Interactive SeamlessM4T v2 Model Downloader with Real-time Progress Bar (%) for BarBar ASR."""

import os
import sys

DEFAULT_MODEL_ID = "facebook/seamless-m4t-v2-large"


def download(model_name: str = None):
    repo_id = (model_name or os.environ.get("ASR_MODEL") or DEFAULT_MODEL_ID).strip()

    print("\n" + "=" * 65)
    print(f"  [BarBar] 📥 Ներբեռնվում է '{repo_id}' մոդելը...")
    print(f"  Repository: https://huggingface.co/{repo_id}")
    print("=" * 65 + "\n")

    try:
        import huggingface_hub

        model_path = huggingface_hub.snapshot_download(
            repo_id=repo_id,
            ignore_patterns=[
                "*.msgpack",
                "*.h5",
                "tf_model*",
                "flax_model*",
            ],
        )

        print("\n" + "=" * 65)
        print(f"  ✓ '{repo_id}' մոդելը 100% հաջողությամբ պատրաստ է:")
        print(f"  {model_path}")
        print("=" * 65 + "\n")
        return model_path

    except Exception as e:
        print(f"\n❌ Ներբեռնման սխալ ({repo_id}): {e}")
        sys.exit(1)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ASR_MODEL", DEFAULT_MODEL_ID)
    download(target)
