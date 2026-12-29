#!/usr/bin/env python3
"""Generate novice-friendly ~2-minute daily episode configs for the 3 GolegitTech shows."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import urllib.parse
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

ACADEMY_LESSONS = [
    {
        "topic": "What Coding Really Is (Think of a Kitchen Recipe)",
        "analogy": "Imagine teaching a friend how to make jollof rice, except your friend has zero common sense and only follows exact instructions. That's literally all computer programming is.",
        "concept": "When you write Python code, you're just writing a step-by-step recipe. The computer reads line one, does it, then moves to line two—fast, and without getting tired.",
        "example": "For example, if you write: print('Hello'), you're simply telling the computer: show the word Hello on the screen. Nothing mysterious, no advanced math needed yet.",
        "practice": "Open Google Colab in your browser for free—no installation needed. Type print('My AI journey starts today') and press the play button.",
    },
    {
        "topic": "Variables — Storing Data Like Labeled Boxes",
        "analogy": "Think about moving into a new apartment. You don't throw your shoes, books, and chargers in one pile—you put them in boxes and write a label on each box.",
        "concept": "In Python, a variable is just a labeled box in the computer's memory. You pick a clear name, put an equals sign, and store a number, a word, or a whole list inside.",
        "example": "If you write age = 22, or goal = 'Data Analyst', the computer remembers those labels. Later, whenever you ask for goal, it hands you back 'Data Analyst'.",
        "practice": "Open a blank notebook and create three variables: your name, your dream tech role, and your weekly study hours. Then print a sentence using all three.",
    },
    {
        "topic": "If and Else — How Apps Make Decisions",
        "analogy": "Every day, your brain runs simple rules: if it's raining, grab an umbrella; otherwise, leave it at home. Apps and AI tools make decisions the exact same way.",
        "concept": "In coding, an if-else statement checks whether something is true or false. Depending on the answer, the program takes path A or path B.",
        "example": "Think about your phone lock screen. If the PIN matches, unlock the phone. Else, show 'Wrong PIN, try again.' That single rule powers millions of apps.",
        "practice": "Write a tiny 4-line script that checks a test score: if score is 50 or higher, print 'Passed', else print 'Keep practicing'.",
    },
    {
        "topic": "Loops — Making Computers Do Boring Repetitive Work",
        "analogy": "Imagine you have 500 customer emails to send. Doing them one by one takes all afternoon. A loop tells the computer: do this exact action 500 times while I grab coffee.",
        "concept": "A 'for loop' goes through a list item by item and repeats the same clean step on each one, with zero typos and zero boredom.",
        "example": "In data science, loops let you clean 10,000 messy rows of sales data, rename files, or check prices across websites in just two seconds.",
        "practice": "Create a list of 5 AI topics you want to learn, and write a 2-line for-loop that prints 'Today I am learning:' before each topic.",
    },
    {
        "topic": "Functions — Reusable Mini-Machines in Code",
        "analogy": "Think of a blender. You don't rebuild the motor every morning—you just drop in fruit, press one button, and get a smoothie. A function is that button.",
        "concept": "In Python, a function bundles a useful set of steps under one name. You write it once, and then reuse it anywhere with different inputs.",
        "example": "For instance, you can build a function called calculate_discount(price) that takes any product price and returns the final price after 20 percent off.",
        "practice": "Write one small function that takes a person's name and prints a friendly welcome message, then call it three times with different names.",
    },
    {
        "topic": "What Data Science Actually Is (No Jargon)",
        "analogy": "Suppose you run a small online shop and notice sales jump every Friday evening, while red hoodies always get returned. Noticing that pattern and acting on it is data science.",
        "concept": "Data science simply means collecting messy real-world records, cleaning out mistakes, and spotting patterns that help people make smarter decisions.",
        "example": "Before any fancy AI model is built, 80 percent of the real job is asking good questions and organizing tables of numbers cleanly.",
        "practice": "Look at a simple spreadsheet of your own monthly expenses—list your top 3 categories and write one pattern you didn't notice before.",
    },
]

OPPORTUNITY_SPOTLIGHTS = [
    {
        "headline": "Free Student AI & Cloud Perks (Like Google AI Pro & GitHub Student Pack)",
        "details": "Major tech companies give students and beginners thousands of dollars in free AI tools, cloud credits, and pro coding assistants just for verifying a school email or student ID.",
        "where": "Search 'Google AI Pro for Students', 'GitHub Student Developer Pack', and 'Microsoft Azure for Students'.",
        "tip": "Even if you're not in a computer science degree, most accredited university or college emails qualify.",
    },
    {
        "headline": "Paid Remote Data & AI Training Gigs for Beginners",
        "details": "AI labs constantly hire people around the world to rate AI answers, fact-check responses, and clean small datasets from home—no 5-year degree required.",
        "where": "Check Outlier.ai, DataAnnotation.tech, Scale AI (Remotasks), and Hugging Face Jobs.",
        "tip": "Take your time on the free entrance assessment—careful, accurate writing is what gets you accepted.",
    },
    {
        "headline": "Beginner-Friendly AI Fellowships & Funded Research Programs",
        "details": "Several global programs pay stipends or cover travel so learners from underrepresented regions can build real machine learning projects with mentors.",
        "where": "Look up DeepLearning.AI scholarships, AI4All, Zindi Africa competitions, and Kaggle Community Grants.",
        "tip": "Keep one public GitHub link with 2 small, well-explained projects—mentors care far more about curiosity than fancy titles.",
    },
]


def clean_html(raw: str) -> str:
    """Strip HTML tags and collapse whitespace."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(raw or ""))
    return re.sub(r"\s+", " ", text).strip()


def fetch_rss_items(url: str, limit: int = 8) -> list[dict]:
    """Fetch recent title, link, and short summary from an RSS/Atom feed (best-effort)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "GolegitTechBot/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = []
        for item in root.findall(".//item")[:limit]:
            title = clean_html(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = clean_html(item.findtext("description") or "")[:240]
            if title:
                items.append({"title": title, "link": link, "summary": desc})
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall(".//atom:entry", ns)[:limit]:
                title = clean_html(entry.findtext("atom:title", namespaces=ns) or "")
                link_el = entry.find("atom:link", ns)
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                desc = clean_html(entry.findtext("atom:summary", namespaces=ns) or "")[:240]
                if title:
                    items.append({"title": title, "link": link, "summary": desc})
        return items
    except Exception:
        return []


def gather_fresh_items(urls: list[str], used_links: list[str]) -> list[dict]:
    """Collect items across multiple feeds and prioritize ones not yet covered."""
    all_items: list[dict] = []
    seen: set[str] = set()
    used_set = set(used_links)
    for url in urls:
        for item in fetch_rss_items(url, limit=8):
            key = item.get("link") or item.get("title")
            if key and key not in seen:
                seen.add(key)
                all_items.append(item)
    fresh = [it for it in all_items if (it.get("link") or it.get("title")) not in used_set]
    return fresh if fresh else all_items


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


def fetch_doodle_sketch(visual_prompt: str, out_path: Path) -> Path | None:
    """Download a free illustration for the exact spoken subject (best-effort, $0/month)."""
    clean_q = re.sub(r"[^a-zA-Z0-9 ,'-]+", " ", visual_prompt).strip()[:120]
    if not clean_q:
        return None
    full_prompt = f"simple minimalist illustration of {clean_q} isolated on pure white background, no text"
    url = (
        "https://image.pollinations.ai/prompt/"
        + urllib.parse.quote(full_prompt)
        + "?width=768&height=768&nologo=true"
    )
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "GolegitTechBot/1.0"})
        with urllib.request.urlopen(req, timeout=22) as resp:
            data = resp.read()
        if len(data) > 5000:
            out_path.write_bytes(data)
            return out_path
    except Exception:
        return None
    return None


def derive_visual_prompt(scene: dict) -> str:
    """Return an explicit visual_prompt or extract a concrete visual subject from narration."""
    if scene.get("visual_prompt"):
        return str(scene["visual_prompt"])
    text = scene.get("narration", "")
    # Pull concrete noun phrases / first clause as visual subject
    words = [w.strip(".,!?;:'\"()") for w in text.split()]
    stop = {"hey", "welcome", "back", "today", "every", "night", "morning", "let's", "about", "there", "their", "these", "those", "which", "where", "would", "could", "should", "actually", "really", "imagine", "think", "here", "what", "that", "this", "with", "from", "your", "into", "just"}
    kept = [w for w in words if len(w) > 3 and w.lower() not in stop]
    return " ".join(kept[:6]) or "artificial intelligence concept"


def pick_images(show_key: str, count: int, ep_num: int) -> list[str]:
    """Pick a rotating sequence of themed 9:16 images for the episode."""
    pool = ASSET_POOLS[show_key]
    return [pool[(ep_num + i) % len(pool)] for i in range(count)]


def fallback_opportunities(ep_num: int, items: list[dict]) -> dict:
    """Build a novice-friendly ~2-minute Opportunities episode."""
    spot = OPPORTUNITY_SPOTLIGHTS[(ep_num - 1) % len(OPPORTUNITY_SPOTLIGHTS)]
    live_title = items[0]["title"] if items else "New open-source AI tools & community roles"
    live_link = items[0]["link"] if items and items[0].get("link") else "huggingface.co/jobs"

    return {
        "title": f"AI & Data Radar Ep. {ep_num}: {spot['headline'][:52]} #Shorts",
        "description": (
            f"AI & Data Radar — Episode {ep_num}\n"
            f"Spotlight: {spot['headline']}\n"
            f"Where to check & apply: {spot['where']}\n"
            f"Latest AI community update: {live_title} ({live_link})\n\n"
            "Follow GolegitTech for daily Data & AI jobs, fellowships, gigs, and student perks!"
        ),
        "scenes": [
            {
                "narration": f"Hey, welcome back to AI and Data Radar, episode {ep_num}. If you're trying to break into tech or data, you don't always need years of experience—you just need to know where the doors are open.",
                "caption": f"AI & Data Radar Ep. {ep_num}: Open Doors in Data & AI"
            },
            {
                "narration": f"Today's spotlight is {spot['headline']}. Let's break down what this actually is, who it's for, and how you can take advantage of it in plain English.",
                "caption": f"Today's Spotlight: {spot['headline'][:52]}"
            },
            {
                "narration": spot["details"],
                "caption": "What It Is: Real access without years of experience."
            },
            {
                "narration": "A lot of beginners miss opportunities like this because they assume it's only for senior engineers. In reality, companies want people who are reliable, curious, and willing to learn.",
                "caption": "Myth: 'It's only for experts.' Truth: Curiosity wins."
            },
            {
                "narration": f"So, where do you actually find these? {spot['where']} I've put the exact names right in the video description so you can look them up after watching.",
                "caption": "Where to Look: Exact names & links in description."
            },
            {
                "narration": f"Also on our radar from the AI community today: {live_title}. Keeping an eye on new releases helps you spot which skills companies are hiring for next.",
                "caption": "Community Update: Watch what skills are growing next."
            },
            {
                "narration": f"Here's one quick tip to stand out when you apply: {spot['tip']}",
                "caption": "Pro Tip: Stand out with 1 clean example or careful work."
            },
            {
                "narration": "Even if you start with just one small project on GitHub or one completed online challenge, that already puts you ahead of ninety percent of applicants who only send a resume.",
                "caption": "1 small public project beats 100 plain resumes."
            },
            {
                "narration": "Save this video so you don't forget where to apply, share it with a friend looking for tech opportunities, and follow Go Legit Tech for tomorrow's drop.",
                "caption": "Save & share with a friend! Follow GolegitTech."
            }
        ],
    }


def fallback_academy(ep_num: int, roadmap: list[str]) -> dict:
    """Build a novice-friendly ~2-minute Day-by-Day Data Science & AI lesson."""
    day_num = ((ep_num - 1) % 730) + 1
    month_idx = min(23, (day_num - 1) // 30)
    month_topic = roadmap[month_idx]
    lesson = ACADEMY_LESSONS[(ep_num - 1) % len(ACADEMY_LESSONS)]

    return {
        "title": f"2-Year AI Academy | Day {day_num}/730: {lesson['topic'][:46]} #Shorts",
        "description": (
            f"2-Year AI & Data Academy — Day {day_num} of 730\n"
            f"Today's Lesson: {lesson['topic']}\n"
            f"Roadmap Phase: {month_topic}\n\n"
            "Zero jargon. Just 2 minutes a day to master Data Science & AI!"
        ),
        "scenes": [
            {
                "narration": f"Welcome to day {day_num} of our Two-Year AI and Data Academy. If you're a complete beginner and tech words usually sound confusing, you are in the exact right place.",
                "caption": f"Day {day_num}/730: 2-Year AI & Data Academy (Zero Jargon)"
            },
            {
                "narration": f"Today's topic is: {lesson['topic']}. We're currently in {month_topic}, and we're taking it one calm, simple step at a time.",
                "caption": f"Today: {lesson['topic'][:54]}"
            },
            {
                "narration": lesson["analogy"],
                "caption": "Think of It Like Real Life (Simple Analogy)"
            },
            {
                "narration": lesson["concept"],
                "caption": "How It Works in Plain English"
            },
            {
                "narration": lesson["example"],
                "caption": "A Simple Real-World Example"
            },
            {
                "narration": "Notice how you didn't need any heavy math or scary terminology to understand that? Every big AI system you see today—even ChatGPT or Gemini—is built out of simple building blocks just like this.",
                "caption": "Big AI systems are built from simple blocks like this."
            },
            {
                "narration": f"Now, don't just watch—let's make it stick with a quick fifteen-minute practice. {lesson['practice']}",
                "caption": "15-Min Practice: Try it yourself today!"
            },
            {
                "narration": "And here's a simple rule: after you try it, write down in two sentences what happened, as if you were explaining it to a younger sibling. That locks it into your memory.",
                "caption": "Memory Trick: Explain it in 2 simple sentences."
            },
            {
                "narration": f"Once you finish today's practice, drop 'Day {day_num} done' in the comments so we can track your streak together, and follow Go Legit Tech for tomorrow's lesson.",
                "caption": f"Comment 'Day {day_num} done' & follow GolegitTech!"
            }
        ],
    }


def fallback_trendy_ai(ep_num: int, items: list[dict]) -> dict:
    """Build a varied, novice-friendly ~2-minute Trendy AI episode from a fresh topic."""
    pick = items[0] if items else {}
    top = pick.get("title") or "Open-Source AI Assistants Running Locally on Everyday Laptops"
    src = pick.get("link") or "huggingface.co/blog • techcrunch.com/category/artificial-intelligence"
    summary = pick.get("summary") or "This release makes modern AI faster, cheaper, and easier for everyday builders and learners."

    angles = [
        (
            "Think of it like moving from expensive studio gear to a phone camera—suddenly anyone can create and experiment without needing a huge budget.",
            "Test one simple use case this week, like summarizing long PDFs, drafting study notes, or organizing messy spreadsheets.",
        ),
        (
            "Imagine having a patient study partner or junior assistant available 24/7 that never gets tired of answering basic questions.",
            "Use this to learn faster: paste a confusing paragraph or error message and ask it to explain it like you're ten years old.",
        ),
        (
            "Just like spreadsheets changed office work decades ago, tools like this quietly remove hours of repetitive typing and searching.",
            "Look around your daily routine or local businesses—offering to set up one simple time-saving AI workflow is a real, paid skill.",
        ),
    ]
    analogy, benefit = angles[(ep_num - 1) % len(angles)]

    return {
        "title": f"Trendy AI Ep. {ep_num}: {top[:55]} #Shorts",
        "description": (
            f"Trendy AI — Episode {ep_num}\n"
            f"What's Trending: {top}\n"
            f"Full details & official source: {src}\n\n"
            "Follow GolegitTech every night for plain-English Trendy AI episodes!"
        ),
        "scenes": [
            {
                "narration": f"Hey, welcome to Trendy AI, episode {ep_num}. Every night, we pick a fresh AI story people are talking about, translate it into plain English, and show you how to benefit.",
                "caption": f"Trendy AI • Episode {ep_num}"
            },
            {
                "narration": f"Tonight's trending topic is: {top}. Let's break down what actually happened without any confusing tech jargon.",
                "caption": f"Trending Now: {top[:54]}"
            },
            {
                "narration": f"In simple terms: {summary}",
                "caption": "What Happened (Plain English)"
            },
            {
                "narration": analogy,
                "caption": "Why It Matters to Everyday People"
            },
            {
                "narration": f"Here is how you can benefit starting tomorrow. {benefit}",
                "caption": "How You Can Benefit Today"
            },
            {
                "narration": "Second, don't try to master twenty new AI tools at once. Pick one real problem in your study, job, or side hustle and practice solving it cleanly.",
                "caption": "Tip: Solve 1 real problem instead of chasing hype."
            },
            {
                "narration": "Want to read the full announcement and explore all the details yourself? I put the exact source link right in the video description below.",
                "caption": "Full source link in the description!"
            },
            {
                "narration": "Save this episode, drop a comment with what you want us to break down next, and follow Go Legit Tech for tomorrow night's Trendy AI episode.",
                "caption": "Comment what to cover next & follow GolegitTech!"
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
    used_links: list[str] = state.setdefault("used_links", [])

    show = cfg["shows"][show_key]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    items = []
    if show_key == "opportunities":
        items = gather_fresh_items([
            "https://hnrss.org/newest?q=AI+fellowship+OR+scholarship+OR+grant+OR+internship",
            "https://remoteok.com/remote-ai-jobs.rss",
            "https://huggingface.co/blog/feed.xml",
        ], used_links)
    elif show_key == "trendy_ai":
        items = gather_fresh_items([
            "https://techcrunch.com/category/artificial-intelligence/feed/",
            "https://hnrss.org/frontpage?q=AI+OR+LLM+OR+OpenAI+OR+Gemini+OR+Claude",
            "https://huggingface.co/blog/feed.xml",
            "https://www.technologyreview.com/topic/artificial-intelligence/feed",
        ], used_links)

    if items:
        chosen_key = items[0].get("link") or items[0].get("title")
        if chosen_key and chosen_key not in used_links:
            used_links.append(chosen_key)
            state["used_links"] = used_links[-100:]

    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

    gemini_prompt = (
        f"You are a warm, friendly tech educator speaking to a complete beginner in AI and data. "
        f"Write a 9-to-11 scene vertical educational video script (~260-300 words total, ~1 minute 45 seconds to 2 minutes when spoken calmly) "
        f"for the show '{show['name']}' (Episode {ep_num}, date {today}). "
        f"Context/news items: {json.dumps(items[:3])}. "
        f"STRICT RULES:\n"
        f"- Zero unexplained jargon! If you mention any tech term, immediately explain it with a simple everyday analogy.\n"
        f"- Use natural, conversational spoken English (contractions like you're, don't, it's; warm transitions like 'Think about it like this...').\n"
        f"- Structure: Relatable hook -> Plain-English explanation + analogy -> Concrete example -> Practical takeaway/action for today -> Friendly CTA.\n"
        f"- Include exact places/links in the description where viewers can find full details or apply.\n"
        f"Return JSON with keys: title (max 85 chars, include #Shorts), description (include full details/sources and hashtags {show['hashtags']}), "
        f"and scenes (array of 9-11 objects, each with 'narration', short 'caption' under 60 chars, and 'visual_prompt' describing the exact concrete object/scene to doodle, e.g. 'a plate of jollof rice' or 'a student opening a laptop')."
    )
    script = call_gemini_script(gemini_prompt)

    if not script or "scenes" not in script:
        if show_key == "opportunities":
            script = fallback_opportunities(ep_num, items)
        elif show_key == "academy":
            script = fallback_academy(ep_num, show["roadmap_months"])
        else:
            script = fallback_trendy_ai(ep_num, items)

    out_name = f"{show_key}_ep_{ep_num:03d}_{today}"
    sketch_dir = BASE_DIR / "generated_episodes" / "sketches"
    images = pick_images(show_key, len(script["scenes"]), ep_num)
    clip_dir = BASE_DIR / "clips_library"
    clips = sorted(clip_dir.glob("*.mp4")) if clip_dir.exists() else []
    for idx, (scene, img) in enumerate(zip(script["scenes"], images), start=1):
        vprompt = derive_visual_prompt(scene)
        sketch_file = fetch_doodle_sketch(vprompt, sketch_dir / f"{out_name}_s{idx:02d}.jpg")
        if sketch_file:
            scene["sketch_image"] = str(sketch_file.relative_to(BASE_DIR))
        if clips:
            scene["video"] = str(clips[(ep_num + idx) % len(clips)].relative_to(BASE_DIR))
        else:
            scene["image"] = img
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
        "style": "whiteboard",
        "tts_engine": "edge",
        "voice": "en-US-AndrewMultilingualNeural",
        "edge_rate": "+0%",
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
