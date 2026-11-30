"""CLI orchestration and campaign-aware post metadata export."""
import argparse,json,re
from pathlib import Path
from .extractor import extract
from .renderer import render_clip,generate_ass_captions
from .rules import load_rules

def make_title(text,rules,index=1):
    clean=re.sub(r"\s+"," ",text).strip().rstrip(".!?")
    templates=rules.get("title_templates",["{hook}{moment} 😳","You WON'T Believe This: {moment} 🔥","The Craziest Stream Moment: {moment}"])
    return templates[(index-1)%len(templates)].format(hook=rules.get("title_prefix",""),moment=clean[:72] or "Streamer Moment")[:100]

def main():
    p=argparse.ArgumentParser(); p.add_argument("--url",required=True); p.add_argument("--output",default="exports")
    p.add_argument("--rules",default="campaign_rules.json"); p.add_argument("--cam-corner",default="auto"); p.add_argument("--cookies")
    a=p.parse_args(); rules=load_rules(a.rules); out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    clips=extract(a.url,a.output,a.rules,a.cam_corner,a.cookies); metadata=[]
    for i,c in enumerate(clips,1):
        source=Path(c["file"]); ass=out/f"clip_{i:02d}.ass"; generate_ass_captions(source,ass)
        # Never ask FFmpeg to read and overwrite the same MP4 path.
        target=out/f"clip_{i:02d}_rendered.mp4"
        png=rules.get("watermark_png") or None
        render_clip(source,target,a.cam_corner,watermark_text=rules.get("watermark_text",rules.get("creator_handle","")),
          watermark_png=png,watermark_opacity=rules.get("watermark_opacity",.82),watermark_position=rules.get("watermark_position","bottom-right"),ass_path=ass)
        tags=rules.get("required_hashtags",["#shorts"])
        metadata.append({"file":target.name,"title":make_title(c["text"],rules,i),"hashtags":tags,"caption":" ".join(tags),
          "source_url":a.url,"credit":f"Source VOD: {a.url}","clip_text":c["text"],"start":c["start"],"end":c["end"]})
    (out/"post_metadata.json").write_text(json.dumps(metadata,indent=2,ensure_ascii=False),encoding="utf-8")
if __name__=="__main__": main()
