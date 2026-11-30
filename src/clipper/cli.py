"""CLI orchestration, rendering, metadata export, and optional YouTube publishing."""
import argparse
import json
import re
from pathlib import Path
from .extractor import extract
from .renderer import render_clip, generate_ass_captions
from .rules import load_rules
from .youtube_uploader import upload_from_metadata

def make_title(text, rules, index=1):
    clean = re.sub(r"\\s+", " ", text).strip().rstrip(".!?")
    templates = rules.get("title_templates", ["{hook}{moment} 😳", "You WON'T Believe This: {moment} 🔥",
        "The Craziest Stream Moment: {moment}"])
    return templates[(index - 1) % len(templates)].format(
        hook=rules.get("title_prefix", ""), moment=clean[:72] or "Streamer Moment")[:100]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", default="exports")
    parser.add_argument("--rules", default="campaign_rules.json")
    parser.add_argument("--cam-corner", default="auto")
    parser.add_argument("--cookies")
    parser.add_argument("--max-clips", type=int, default=2)
    parser.add_argument("--watermark-text")
    parser.add_argument("--privacy-status", choices=("public", "unlisted"), default="public")
    args = parser.parse_args()
    if not 1 <= args.max_clips <= 6:
        parser.error("--max-clips must be between 1 and 6")
    rules = load_rules(args.rules)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    clips = extract(args.url, args.output, args.rules, args.cam_corner, args.cookies, args.max_clips)
    metadata = []
    for index, clip in enumerate(clips, 1):
        source = Path(clip["file"])
        ass_path = output / f"clip_{index:02d}.ass"
        generate_ass_captions(source, ass_path)
        target = output / f"clip_{index:02d}_rendered.mp4"
        watermark = args.watermark_text if args.watermark_text is not None else rules.get(
            "watermark_text", rules.get("creator_handle", ""))
        render_clip(source, target, args.cam_corner, watermark_text=watermark,
            watermark_png=rules.get("watermark_png") or None,
            watermark_opacity=rules.get("watermark_opacity", 0.82),
            watermark_position=rules.get("watermark_position", "bottom-right"), ass_path=ass_path)
        hashtags = rules.get("required_hashtags", ["#Shorts", "#streamer"])
        if not any(str(tag).lower() == "#shorts" for tag in hashtags):
            hashtags = ["#Shorts", *hashtags]
        metadata.append({"file": target.name, "title": make_title(clip["text"], rules, index),
            "hashtags": hashtags, "caption": " ".join(hashtags), "source_url": args.url,
            "credit": f"Source VOD: {args.url}", "clip_text": clip["text"],
            "start": clip["start"], "end": clip["end"]})
    metadata_path = output / "post_metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    result = upload_from_metadata(metadata_path, args.privacy_status)
    if result["skipped"]:
        print("YouTube upload skipped: " + result["reason"])
    else:
        for item in result["uploads"]:
            print(f"Uploaded {item['file']} to YouTube: {item.get('video_id') or 'processing'}")

if __name__ == "__main__":
    main()
