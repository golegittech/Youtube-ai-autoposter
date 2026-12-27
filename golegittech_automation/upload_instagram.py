#!/usr/bin/env python3
"""Upload a rendered .mp4 Reel to Instagram via Resumable Upload or GitHub Release video_url."""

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


def upload_via_resumable(
    graph_base: str, ig_user_id: str, ig_token: str, video_path: Path, caption: str
) -> str | None:
    """Attempt Meta resumable binary upload; return creation_id on success or None on failure."""
    video_bytes = video_path.read_bytes()
    file_size = len(video_bytes)
    auth_scheme = "Bearer" if ig_token.startswith("IG") else "OAuth"

    create_resp = requests.post(
        f"{graph_base}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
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
    print(f"Resumable upload URI: {upload_uri} (size={file_size} bytes, auth={auth_scheme})")

    up_resp = requests.post(
        upload_uri,
        headers={
            "Authorization": f"{auth_scheme} {ig_token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        },
        data=video_bytes,
        timeout=180,
    )
    if up_resp.ok:
        return creation_id

    print(f"Resumable upload returned {up_resp.status_code}: {up_resp.text}")
    return None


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
            timeout=180,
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
    gh_repo = os.environ.get("GITHUB_REPOSITORY", "")
    gh_token = os.environ.get("GITHUB_TOKEN", "")
    graph_base = (
        "https://graph.instagram.com/v21.0"
        if ig_token.startswith("IG")
        else "https://graph.facebook.com/v21.0"
    )
    caption = meta["description"][:2200]

    release_info = None
    try:
        creation_id = upload_via_resumable(graph_base, ig_user_id, ig_token, video_path, caption)

        if not creation_id:
            if not gh_repo or not gh_token:
                raise RuntimeError("Resumable upload failed and GITHUB_TOKEN/GITHUB_REPOSITORY not set for fallback.")
            print("Falling back to temporary GitHub Release video_url (requires public repo)...")
            release_id, tag, video_url = create_temp_release_asset(video_path, gh_repo, gh_token)
            release_info = (release_id, tag)
            print(f"Temporary release URL: {video_url}")
            create_resp = requests.post(
                f"{graph_base}/{ig_user_id}/media",
                data={
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": caption,
                    "share_to_feed": "true",
                    "access_token": ig_token,
                },
                timeout=30,
            )
            if not create_resp.ok:
                raise RuntimeError(f"Instagram video_url init failed ({create_resp.status_code}): {create_resp.text}")
            creation_id = create_resp.json()["id"]

        # Poll container processing status
        for _ in range(36):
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

        # Publish Reel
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
    finally:
        if release_info:
            delete_temp_release(release_info[0], release_info[1], gh_repo, gh_token)


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload episode MP4 to Instagram Reels.")
    parser.add_argument("meta_json", type=Path, help="Path to episode .meta.json")
    args = parser.parse_args()
    upload_to_instagram(args.meta_json.resolve())


if __name__ == "__main__":
    main()
