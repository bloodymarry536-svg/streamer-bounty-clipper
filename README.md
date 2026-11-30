# Streamer Bounty Clipper

Audio-first streamer highlight extraction and vertical Shorts rendering.

## Run
```bash
python -m pip install -e '.[dev]'
clipper --url "https://www.youtube.com/watch?v=VIDEO_ID" --output exports
```
Requires FFmpeg/ffprobe. Optional `YOUTUBE_COOKIES`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`. Copy `campaign_rules.example.json` to `campaign_rules.json`. Use only VODs you are authorized to process.

The pipeline downloads audio first, transcribes with faster-whisper word timestamps, scores complete-sentence 20–55s windows, then downloads at most six video sections. The 1080×1920 renderer outputs 60fps and -14 LUFS audio. Kaggle GPU runner is a single executable notebook cell.

Two-minute / 300 MB performance is a hardware/network-dependent target, not a guarantee. GPU use is automatic when supported; CPU is a fallback.
