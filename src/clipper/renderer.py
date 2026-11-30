"""Adaptive vertical rendering, facecam tracking, and seam captions."""
from __future__ import annotations
import os, re, subprocess
from pathlib import Path
import cv2

CORNERS=("top-left","bottom-left","top-right","bottom-right")

def _sample_frames(video,samples=12):
    cap=cv2.VideoCapture(str(video))
    if not cap.isOpened(): raise ValueError(f"cannot open video: {video}")
    total=max(1,int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    frames=[]
    for i in range(max(1,samples)):
        cap.set(cv2.CAP_PROP_POS_FRAMES,int(total*i/max(1,samples)))
        ok,frame=cap.read()
        if ok: frames.append(frame)
    cap.release()
    if not frames: raise ValueError(f"no readable frames: {video}")
    return frames

def detect_cam_corner(video,samples=12):
    """Score corner PIP regions by persistent edge structure, then verify faces."""
    frames=_sample_frames(video,samples)
    h,w=frames[0].shape[:2]; face=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    scores={c:0.0 for c in CORNERS}
    for frame in frames:
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        edges=cv2.Canny(gray,55,140)
        for corner in CORNERS:
            x0=0 if corner.endswith("left") else int(w*.68)
            y0=0 if corner.startswith("top") else int(h*.68)
            x1=int(w*.32) if corner.endswith("left") else w
            y1=int(h*.32) if corner.startswith("top") else h
            roi=gray[y0:y1,x0:x1]; er=edges[y0:y1,x0:x1]
            if roi.size==0: continue
            edge_density=float((er>0).mean())
            variance=float(roi.std())
            boxes=face.detectMultiScale(roi,1.1,4,minSize=(max(20,w//24),max(20,h//24)))
            face_area=max((bw*bh for _,_,bw,bh in boxes),default=0)/(roi.shape[0]*roi.shape[1])
            # Stable camera borders/edges plus a face are stronger than transient game HUD.
            scores[corner]+=edge_density*.45+min(variance/80,1)*.15+min(face_area*8,1)*.40
    return max(scores,key=scores.get)

def detect_scene_mode(video,samples=8):
    """Recognize a full-screen talking-head scene from a large central face."""
    frames=_sample_frames(video,samples)
    h,w=frames[0].shape[:2]
    face=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    talking=0
    for frame in frames:
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        boxes=face.detectMultiScale(gray,1.1,5,minSize=(max(40,w//8),max(40,h//8)))
        for x,y,bw,bh in boxes:
            area=(bw*bh)/(w*h); cx=(x+bw/2)/w; cy=(y+bh/2)/h
            if area>=.055 and .25<=cx<=.75 and .18<=cy<=.82:
                talking+=1; break
    return "just-chatting" if talking>=max(2,int(len(frames)*.5)) else "gameplay"

def _ass_time(seconds):
    total=max(0,int(round(seconds*100)))
    h,rem=divmod(total,360000); m,rem=divmod(rem,6000); s,cs=divmod(rem,100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def _ass_escape(word):
    return str(word).replace("{",r"\{").replace("}",r"\}").replace("\n"," ")

def write_ass_captions(words,path):
    """Write two-word karaoke-style cues at the 4:10/6:10 seam."""
    header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Seam,Arial,76,&H0000D7FF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,6,2,5,30,30,0,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    lines=[header]
    for i in range(0,len(words),2):
        pair=words[i:i+2]
        if not pair: continue
        start=float(pair[0]["start"]); end=max(float(x["end"]) for x in pair)
        text=" ".join((r"{\c&H0000D7FF&}" if j%2==0 else r"{\c&H00FFFFFF&}")+_ass_escape(x["word"]) for j,x in enumerate(pair))
        text=r"{\an5\pos(540,768)}"+text
        lines.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(max(end,start+.12))},Seam,,0,0,0,,{text}\n")
    Path(path).write_text("".join(lines),encoding="utf-8")
    return str(path)

def generate_ass_captions(video,ass_path):
    from faster_whisper import WhisperModel
    model=WhisperModel(os.getenv("WHISPER_MODEL","base"),device="auto",compute_type="int8")
    segments,_=model.transcribe(str(video),word_timestamps=True,vad_filter=True)
    words=[]
    for seg in segments:
        for word in (getattr(seg,"words",None) or []):
            if word.start is not None and word.end is not None and word.word.strip():
                words.append({"word":word.word.strip(),"start":float(word.start),"end":float(word.end)})
    return write_ass_captions(words,ass_path)

def _escape_filter_path(path):
    return str(Path(path).resolve()).replace("\\","/").replace(":","\\:").replace("'","\\'")

def build_filtergraph(corner="top-right",handle="",scene_mode="gameplay",watermark_text=None,watermark_png=None,opacity=.82,watermark_position="bottom-right",ass_path=None):
    if corner not in CORNERS: raise ValueError(f"unsupported camera corner: {corner}")
    text=watermark_text if watermark_text is not None else handle
    if scene_mode=="just-chatting":
        graph=("[0:v]split=2[bg0][fg0];"
          "[bg0]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=32:12[bg];"
          "[fg0]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[fg];"
          "[bg][fg]overlay=0:0,fps=60,format=yuv420p[v]")
    else:
        x="0" if corner.endswith("left") else "iw*0.68"
        y="0" if corner.startswith("top") else "ih*0.68"
        graph=("[0:v]split=2[cam][game];"
          f"[cam]crop=iw*0.32:ih*0.32:{x}:{y},scale=1080:768:force_original_aspect_ratio=increase,crop=1080:768[face];"
          "[game]scale=1080:1152:force_original_aspect_ratio=increase,crop=1080:1152:(iw-1080)/2:(ih-1152)/2[play];"
          "[face][play]vstack=inputs=2,fps=60,format=yuv420p[v]")
    if watermark_png:
        pos={"top-left":"40:40","top-right":"W-w-40:40","bottom-left":"40:H-h-40","bottom-right":"W-w-40:H-h-40"}.get(watermark_position)
        if not pos: raise ValueError("invalid watermark_position")
        graph=graph.replace("[v]",f";[1:v]format=rgba,colorchannelmixer=aa={max(0,min(1,float(opacity))):.3f}[logo];[v][logo]overlay={pos}[wm]")
        graph=graph.replace("[wm]","[vout]")
    else:
        graph=graph.replace("[v]", "[vout]")
    if text:
        safe=str(text).replace("\\","\\\\").replace(":","\\:").replace("'","\\'")
        graph=graph.replace("[vout]",f"[vout0];[vout0]drawtext=text='{safe}':x=w-tw-40:y=h-th-55:fontsize=34:fontcolor=white:borderw=3[vout]")
    if ass_path:
        graph=graph.replace("[vout]",f"[vout0];[vout0]subtitles='{_escape_filter_path(ass_path)}'[vout]")
    return graph

def render_clip(source,target,corner="auto",handle="",watermark_text=None,watermark_png=None,watermark_opacity=.82,watermark_position="bottom-right",ass_path=None,scene_mode="auto"):
    selected=detect_cam_corner(source) if corner=="auto" else corner
    mode=detect_scene_mode(source) if scene_mode=="auto" else scene_mode
    graph=build_filtergraph(selected,handle,mode,watermark_text,watermark_png,watermark_opacity,watermark_position,ass_path)
    cmd=["ffmpeg","-y","-i",source]
    if watermark_png: cmd += ["-i",watermark_png]
    cmd += ["-filter_complex",graph,"-map","[vout]","-map","0:a?","-af","loudnorm=I=-14.0:TP=-1.0:LRA=11",
      "-r","60","-c:v","libx264","-preset","veryfast","-crf","21","-c:a","aac","-b:a","192k",str(target)]
    subprocess.run(cmd,check=True)
    return str(target),mode,selected
