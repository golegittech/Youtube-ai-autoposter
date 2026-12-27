#!/usr/bin/env python3
"""Upload a rendered .mp4 Reel to Instagram via Graph API + temporary GitHub Release hosting."""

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


GRAPH_BASE = "https://graph.facebook.com/v21.0"


def create_temp_release_asset(video_path: Path, repo: str, token: str) -> tuple[int, str, str]:
    """Create a temporary GitHub Release and upload video_path; return (release_id, tag, download_url)."""
    tag = f"temp-reel-{int(time.time())}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    rel_resp = requests.post(
        f"https://api.github.com/repos/{repo}/releases",
        headers=headers,
        json={"tag_name": tag, "name": tag, "draft": False, "prerelease": True},
        timeout=30,
    )
    rel_resp.raise_for_status()
    rel = rel_resp.json()
    release_id = rel["id"]
    upload_url = rel["upload_url"].split("{")[0]

    with video_path.open("rb") as fh:
        up_resp = requests.post(
            f"{upload_url}?name={video_path.name}",
            headers={**headers, "Content-Type": "video/mp4"},
            data=fh,
            timeout=120,
        )
    up_resp.raise_for_status()
    download_url = up_resp.json()["browser_download_url"]
    return release_id, tag, download_url


def delete_temp_release(release_id: int, tag: str, repo: str, token: str) -> None:
    """Clean up temporary GitHub Release and tag after Instagram ingests the video."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }
    requests.delete(f"https://api.github.com/repos/{repo}/releases/{release_id}", headers=headers, timeout=20)
    requests.delete(f"https://api.github.com/repos/{repo}/git/refs/tags/{tag}", headers=headers, timeout=20)


def upload_to_instagram(meta_path: Path) -> str:
    """Publish the episode video as an Instagram Reel and return the published media ID."""
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    video_path = Path(meta["video_path"])
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    ig_user_id = os.environ["IG_USER_ID"]
    ig_token = os.environ["IG_ACCESS_TOKEN"]
    gh_repo = os.environ["GITHUB_REPOSITORY"]
    gh_token = os.environ["GITHUB_TOKEN"]

    graph_base = "https://graph.instagram.com/v21.0" if ig_token.startswith("IG") else GRAPH_BASE

    release_id, tag, video_url = create_temp_release_asset(video_path, gh_repo, gh_token)
    try:
        # 1. Create IG Reels container
        create_resp = requests.post(
            f"{graph_base}/{ig_user_id}/media",
            data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": meta["description"][:2200],
                "share_to_feed": "true",
                "access_token": ig_token,
            },
            timeout=30,
        )
        create_resp.raise_for_status()
        creation_id = create_resp.json()["id"]

        # 2. Poll container processing status
        for _ in range(30):
            st_resp = requests.get(
                f"{graph_base}/{creation_id}",
                params={"fields": "status_code", "access_token": ig_token},
                timeout=20,
            )
            st_resp.raise_for_status()
            code = st_resp.json().get("status_code")
            if code == "FINISHED":
                break
            if code == "ERROR":
                raise RuntimeError(f"Instagram container processing failed: {st_resp.text}")
            time.sleep(10)
        else:
            raise TimeoutError("Timed out waiting for Instagram container processing.")

        # 3. Publish Reel
        pub_resp = requests.post(
            f"{graph_base}/{ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": ig_token},
            timeout=30,
        )
        pub_resp.raise_for_status()
        media_id = pub_resp.json()["id"]
        print(f"Published to Instagram: media_id={media_id}")
        return media_id
    finally:
        delete_temp_release(release_id, tag, gh_repo, gh_token)


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload episode MP4 to Instagram Reels.")
    parser.add_argument("meta_json", type=Path, help="Path to episode .meta.json")
    args = parser.parse_args()
    upload_to_instagram(args.meta_json.resolve())


if __name__ == "__main__":
    main()
