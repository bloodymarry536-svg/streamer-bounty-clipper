"""CLI orchestration and post metadata export."""
import argparse,json
from pathlib import Path
from .extractor import extract
from .renderer import render_clip
from .rules import load_rules

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--url",required=True); p.add_argument("--output",default="exports")
    p.add_argument("--rules",default="campaign_rules.json"); p.add_argument("--cam-corner",default="auto")
    p.add_argument("--cookies")
    a=p.parse_args(); rules=load_rules(a.rules)
    clips=extract(a.url,a.output,a.rules,a.cam_corner,a.cookies)
    metadata=[]
    for c in clips:
        render_clip(c["file"],c["file"],a.cam_corner,rules.get("creator_handle",""))
        metadata.append({"file":Path(c["file"]).name,"title":c["text"][:90],
          "hashtags":rules.get("required_hashtags",["#shorts"]),"source_url":a.url,"credit":f"Source VOD: {a.url}"})
    Path(a.output,"post_metadata.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
if __name__=="__main__": main()
