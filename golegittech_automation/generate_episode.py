#!/usr/bin/env python3
"""Generate the next daily episode config + caption for one of the 3 GolegitTech shows."""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "shows_config.json"
STATE_PATH = BASE_DIR / "state.json"

ASSET_POOLS = {
    "opportunities": [
        "assets/reel_01/scene_01.jpg",
        "assets/reel_02/scene_01.jpg",
        "assets/reel_02/scene_02.jpg",
        "assets/reel_02/scene_06.jpg",
        "assets/reel_03/scene_01.jpg",
        "assets/reel_03/scene_05.jpg",
        "assets/reel_03/scene_08.jpg",
        "assets/reel_03/scene_09.jpg",
        "assets/reel_03/scene_11.jpg",
        "assets/reel_03/scene_12.jpg",
    ],
    "academy": [
        "assets/reel_01/scene_02.jpg",
        "assets/reel_01/scene_03.jpg",
        "assets/reel_02/scene_03.jpg",
        "assets/reel_02/scene_04.jpg",
        "assets/reel_02/scene_05.jpg",
        "assets/reel_03/scene_03.jpg",
        "assets/reel_03/scene_04.jpg",
        "assets/reel_03/scene_06.jpg",
        "assets/reel_03/scene_07.jpg",
        "assets/reel_03/scene_11.jpg",
    ],
    "trendy_ai": [
        "assets/reel_03/scene_01.jpg",
        "assets/reel_03/scene_02.jpg",
        "assets/reel_03/scene_04.jpg",
        "assets/reel_03/scene_05.jpg",
        "assets/reel_03/scene_08.jpg",
        "assets/reel_03/scene_09.jpg",
        "assets/reel_03/scene_10.jpg",
        "assets/reel_03/scene_12.jpg",
        "assets/reel_01/scene_01.jpg",
        "assets/reel_02/scene_01.jpg",
    ],
}


def fetch_rss_items(url: str, limit: int = 5) -> list[dict]:
    """Fetch recent title + link pairs from an RSS/Atom feed (best-effort)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "GolegitTechBot/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall(".//item")[:limit]:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            if title:
                items.append({"title": title, "link": link})
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall(".//atom:entry", ns)[:limit]:
                title = (entry.findtext("atom:title", namespaces=ns) or "").strip()
                link_el = entry.find("atom:link", ns)
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                if title:
                    items.append({"title": title, "link": link})
        return items
    except Exception:
        return []


def call_gemini_script(prompt: str) -> dict | None:
    """Optionally generate a structured episode script via Gemini API if GEMINI_API_KEY is set."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
    except Exception:
        return None


def pick_images(show_key: str, count: int, ep_num: int) -> list[str]:
    """Pick a rotating sequence of themed 9:16 images for the episode."""
    pool = ASSET_POOLS[show_key]
    return [pool[(ep_num + i) % len(pool)] for i in range(count)]


def fallback_opportunities(ep_num: int, items: list[dict]) -> dict:
    """Build an Opportunities episode script using live feed items or curated tracks."""
    top = items[0]["title"] if items else "Google AI Pro & Cloud Student Credits, Remote Data Fellowships, and Open AI Engineering Roles"
    src = items[0]["link"] if items and items[0].get("link") else "grow.google / careers.google.com / huggingface.co/jobs"
    return {
        "title": f"AI & Data Radar Ep. {ep_num}: Top Open Opportunities Right Now #Shorts",
        "description": (
            f"AI & Data Radar — Episode {ep_num}\n"
            f"Featured topic: {top}\n"
            f"Where to check full details: {src}\n\n"
            "Follow GolegitTech for daily Data & AI jobs, fellowships, gigs, and student perks!"
        ),
        "scenes": [
            {
                "narration": f"Welcome to AI and Data Radar, episode {ep_num}. If you are looking for real opportunities in data and AI, here is what you should be checking right now.",
                "caption": f"AI & Data Radar Ep. {ep_num}: New Opportunities"
            },
            {
                "narration": f"First on our radar today: {top}. Whether it is a student perk, a remote fellowship, or an entry-level data role, timing matters.",
                "caption": "On the Radar: Active AI & Data Opportunities"
            },
            {
                "narration": "Opportunity category one: Student and developer AI programs. Tech companies regularly release free pro tiers, cloud credits, and certifications—just like Google AI Pro for students.",
                "caption": "1. Student Perks & Free AI Pro / Cloud Credits"
            },
            {
                "narration": "Opportunity category two: Research fellowships and internships. Look for open cohorts at AI labs, university partnerships, and open-source foundations that pay stipends while you learn.",
                "caption": "2. Paid Research Fellowships & AI Cohorts"
            },
            {
                "narration": "Opportunity category three: Remote data gigs and junior AI engineering roles. Companies need people who can clean data, build RAG pipelines, and automate workflows.",
                "caption": "3. Remote Data Gigs & Junior AI Builder Roles"
            },
            {
                "narration": "How do you stand out when you apply? Don't just send a blank resume. Attach one clean GitHub project or a short two-minute demo showing you solved a real problem.",
                "caption": "Stand Out: Attach 1 real GitHub project or demo."
            },
            {
                "narration": "Check the video description for the exact places to verify today's listings, save this episode, and follow Go Legit Tech so you never miss the next opportunity drop.",
                "caption": "Full links in description! Follow GolegitTech."
            }
        ],
    }


def fallback_academy(ep_num: int, roadmap: list[str]) -> dict:
    """Build a structured 2-Year Data Science & AI Teaching Plan episode."""
    day_num = ((ep_num - 1) % 730) + 1
    month_idx = min(23, (day_num - 1) // 30)
    month_topic = roadmap[month_idx]
    return {
        "title": f"2-Year AI & Data Academy | Day {day_num}/730: {month_topic.split(':')[1].strip()[:48]} #Shorts",
        "description": (
            f"2-Year AI & Data Academy — Day {day_num} of 730\n"
            f"Current Module: {month_topic}\n\n"
            "Follow GolegitTech daily to complete the full 2-year Data Science & AI roadmap step by step!"
        ),
        "scenes": [
            {
                "narration": f"Welcome to the Two-Year AI and Data Academy, day {day_num} of seven hundred and thirty. Every afternoon, we break down one focused step on your path to mastering data science and AI.",
                "caption": f"Day {day_num}/730: 2-Year AI & Data Academy"
            },
            {
                "narration": f"Right now, we are in {month_topic}. Most beginners quit because they try to learn everything at once. Instead, we build one solid brick per day.",
                "caption": f"Current Focus: {month_topic[:55]}"
            },
            {
                "narration": "Core concept for today's lesson: understand why the data shape and inputs matter before you touch any model. Clean, structured thinking beats memorizing syntax every time.",
                "caption": "Lesson Core: Master data structure before complex models."
            },
            {
                "narration": "Here is your practical twenty-minute drill for today. Open a blank notebook or terminal, write a small working example by hand without copy-pasting, and break it on purpose to see the error.",
                "caption": "Today's 20-Min Drill: Build by hand & test edge cases."
            },
            {
                "narration": "Then write three sentences in your own notes explaining what you learned as if you were teaching a friend. If you can explain it simply, you actually own the skill.",
                "caption": "Retention Rule: Explain the concept in 3 simple lines."
            },
            {
                "narration": "Consistency over two years compounds faster than any weekend bootcamp. Comment 'Day done' once you finish today's practice, and follow Go Legit Tech for tomorrow's lesson.",
                "caption": "Comment 'Day done' & follow GolegitTech for Day " + str(day_num + 1)
            }
        ],
    }


def fallback_trendy_ai(ep_num: int, items: list[dict]) -> dict:
    """Build a Trendy AI episode using live AI news feeds."""
    top = items[0]["title"] if items else "Open-Source AI Agents & Local Reasoning Models"
    src = items[0]["link"] if items and items[0].get("link") else "huggingface.co/blog • arxiv.org/list/cs.AI/recent"
    return {
        "title": f"Trendy AI Ep. {ep_num}: {top[:55]} #Shorts",
        "description": (
            f"Trendy AI — Episode {ep_num}\n"
            f"Today's Trending Topic: {top}\n"
            f"Full details & source: {src}\n\n"
            "Follow GolegitTech for a new Trendy AI episode every night!"
        ),
        "scenes": [
            {
                "narration": f"Welcome to Trendy AI, episode {ep_num}. Every night we break down what is actually trending in AI, how you can benefit from it, and where to read the full details.",
                "caption": f"Trendy AI • Episode {ep_num}"
            },
            {
                "narration": f"Tonight's spotlight: {top}. This is getting huge attention across the AI community right now, and for good reason.",
                "caption": f"Trending Now: {top[:58]}"
            },
            {
                "narration": "Why does this matter to you? Every major shift in AI lowers the barrier to building faster, automating repetitive work, or launching smarter side projects.",
                "caption": "Why It Matters: Faster workflows & lower barrier to build."
            },
            {
                "narration": "Here is how you can benefit starting tomorrow. First, test the core workflow on one real task in your study or work routine instead of just watching demos.",
                "caption": "How to Benefit #1: Test it on 1 real daily task."
            },
            {
                "narration": "Second, document what works and share your results. Early adopters who turn new AI tools into clear tutorials and solutions grow the fastest.",
                "caption": "How to Benefit #2: Document & share what you build."
            },
            {
                "narration": f"Want the full technical details and official release notes? Check the source link in the description, and follow Go Legit Tech for tomorrow night's Trendy AI episode.",
                "caption": "Full source link in description! Follow GolegitTech."
            }
        ],
    }


def generate_episode(show_key: str) -> tuple[Path, dict]:
    """Generate episode JSON + metadata for build_reel.py and uploaders."""
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if show_key not in cfg["shows"]:
        raise ValueError(f"Unknown show '{show_key}'. Choose from: {list(cfg['shows'])}")

    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    ep_num = int(state["episodes"].get(show_key, 0)) + 1
    state["episodes"][show_key] = ep_num
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

    show = cfg["shows"][show_key]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    items = []
    if show_key == "opportunities":
        items = fetch_rss_items("https://huggingface.co/blog/feed.xml", 5) or fetch_rss_items("https://hnrss.org/newest?q=AI+fellowship+OR+scholarship+OR+jobs", 5)
    elif show_key == "trendy_ai":
        items = fetch_rss_items("https://huggingface.co/blog/feed.xml", 5) or fetch_rss_items("https://export.arxiv.org/rss/cs.AI", 5)

    gemini_prompt = (
        f"Write a 6-to-8 scene vertical educational video script (~150-180 words total, ~60-90 seconds) "
        f"for show '{show['name']}' (Episode {ep_num}, date {today}). "
        f"Context/news items: {json.dumps(items[:3])}. "
        f"Return JSON with keys: title (max 85 chars, include #Shorts), description (include full source/where to find details and hashtags {show['hashtags']}), "
        f"and scenes (array of objects with narration and caption under 65 chars)."
    )
    script = call_gemini_script(gemini_prompt)

    if not script or "scenes" not in script:
        if show_key == "opportunities":
            script = fallback_opportunities(ep_num, items)
        elif show_key == "academy":
            script = fallback_academy(ep_num, show["roadmap_months"])
        else:
            script = fallback_trendy_ai(ep_num, items)

    images = pick_images(show_key, len(script["scenes"]), ep_num)
    for scene, img in zip(script["scenes"], images):
        scene["image"] = img

    out_name = f"{show_key}_ep_{ep_num:03d}_{today}"
    brand_pill = show["brand_pill"]
    if show_key == "trendy_ai":
        brand_pill = f"Trendy AI  •  Ep. {ep_num}"
    elif show_key == "academy":
        day_num = ((ep_num - 1) % 730) + 1
        brand_pill = f"2-Year AI Academy  •  Day {day_num}/730"
    elif show_key == "opportunities":
        brand_pill = f"AI & Data Radar  •  Ep. {ep_num}"

    reel_cfg = {
        "output_name": out_name,
        "brand": brand_pill,
        "tts_engine": "edge",
        "voice": "en-US-BrianNeural",
        "edge_rate": "+4%",
        "ambient_bed": True,
        "scenes": script["scenes"],
    }

    ep_dir = BASE_DIR / "generated_episodes"
    ep_dir.mkdir(parents=True, exist_ok=True)
    reel_json_path = ep_dir / f"{out_name}.json"
    reel_json_path.write_text(json.dumps(reel_cfg, indent=2) + "\n", encoding="utf-8")

    meta = {
        "show": show_key,
        "show_name": show["name"],
        "episode": ep_num,
        "title": script["title"],
        "description": script["description"] + f"\n\n{show['hashtags']}",
        "reel_config": str(reel_json_path),
        "video_path": str(BASE_DIR / "reels_queue" / f"{out_name}.mp4"),
    }
    meta_path = ep_dir / f"{out_name}.meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return reel_json_path, meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate next daily episode for a GolegitTech show.")
    parser.add_argument("--show", required=True, choices=["opportunities", "academy", "trendy_ai"])
    args = parser.parse_args()
    reel_json, meta = generate_episode(args.show)
    print(json.dumps({"reel_config": str(reel_json), **meta}, indent=2))


if __name__ == "__main__":
    main()
