#!/usr/bin/env python3
"""Upload a rendered .mp4 Reel directly to Instagram via Resumable Upload API."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

_PYLIBS = Path(__file__).resolve().parent / ".pylibs"
if _PYLIBS.exists():
    sys.path.insert(0, str(_PYLIBS))

import requests


def upload_to_instagram(meta_path: Path) -> str:
    """Publish the episode video as an Instagram Reel using Meta's resumable upload."""
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    video_path = Path(meta["video_path"])
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    ig_user_id = os.environ["IG_USER_ID"]
    ig_token = os.environ["IG_ACCESS_TOKEN"]
    graph_base = (
        "https://graph.instagram.com/v21.0"
        if ig_token.startswith("IG")
        else "https://graph.facebook.com/v21.0"
    )

    # 1. Initialize resumable IG Reels container (works on private repos, no public URL needed)
    create_resp = requests.post(
        f"{graph_base}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": meta["description"][:2200],
            "share_to_feed": "true",
            "access_token": ig_token,
        },
        timeout=30,
    )
    if not create_resp.ok:
        raise RuntimeError(f"Instagram container init failed ({create_resp.status_code}): {create_resp.text}")

    init_data = create_resp.json()
    creation_id = init_data["id"]
    upload_uri = init_data.get("uri") or f"https://rupload.facebook.com/ig-api-upload/v21.0/{creation_id}"

    # 2. Stream raw .mp4 bytes directly to Meta's rupload endpoint
    file_size = video_path.stat().st_size
    with video_path.open("rb") as fh:
        up_resp = requests.post(
            upload_uri,
            headers={
                "Authorization": f"OAuth {ig_token}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
            },
            data=fh,
            timeout=180,
        )
    if not up_resp.ok:
        raise RuntimeError(f"Instagram binary upload failed ({up_resp.status_code}): {up_resp.text}")

    # 3. Poll container processing status
    for _ in range(30):
        st_resp = requests.get(
            f"{graph_base}/{creation_id}",
            params={"fields": "status_code,status", "access_token": ig_token},
            timeout=20,
        )
        st_resp.raise_for_status()
        st = st_resp.json()
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code == "ERROR":
            raise RuntimeError(f"Instagram container processing failed: {st_resp.text}")
        time.sleep(10)
    else:
        raise TimeoutError("Timed out waiting for Instagram container processing.")

    # 4. Publish Reel
    pub_resp = requests.post(
        f"{graph_base}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": ig_token},
        timeout=30,
    )
    if not pub_resp.ok:
        raise RuntimeError(f"Instagram publish failed ({pub_resp.status_code}): {pub_resp.text}")

    media_id = pub_resp.json()["id"]
    print(f"Published to Instagram: media_id={media_id}")
    return media_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload episode MP4 to Instagram Reels.")
    parser.add_argument("meta_json", type=Path, help="Path to episode .meta.json")
    args = parser.parse_args()
    upload_to_instagram(args.meta_json.resolve())


if __name__ == "__main__":
    main()
