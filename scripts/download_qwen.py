"""Download Qwen weights into HuggingFace cache (explicit step, no silent skip)."""

from __future__ import annotations

import argparse

from huggingface_hub import snapshot_download


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    args = p.parse_args()
    print(f"Downloading {args.model} ...")
    path = snapshot_download(repo_id=args.model, resume_download=True)
    print(f"Ready at: {path}")


if __name__ == "__main__":
    main()
