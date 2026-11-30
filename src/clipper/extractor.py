"""Audio-first discovery and selective winning-section downloads."""
import json, math, os, re, subprocess
from pathlib import Path
import numpy as np
from .rules import filter_candidates, load_rules

def run(cmd):
    return subprocess.run(cmd,check=True,capture_output=True,text=True).stdout

def cookie_args(cookies=None):
    path=cookies or os.getenv("YOUTUBE_COOKIES")
    return ["--cookies",path] if path and Path(path).is_file() else []

def download_audio(url,workdir,cookies=None):
    workdir=Path(workdir); workdir.mkdir(parents=True,exist_ok=True)
    template=str(workdir/"audio.%(ext)s")
    run(["yt-dlp",*cookie_args(cookies),"-f","bestaudio","-x","--audio-format","wav","-o",template,url])
    found=list(workdir.glob("audio.*"))
    if not found: raise RuntimeError("audio download produced no file")
    return found[0]

def audio_energy_spikes(audio,sample_rate,frame_ms=100):
    samples=np.asarray(audio,dtype=np.float32)
    if samples.ndim>1: samples=samples.mean(axis=1)
    width=max(1,int(sample_rate*frame_ms/1000))
    rms=np.array([math.sqrt(float(np.mean(samples[i:i+width]**2))) for i in range(0,len(samples),width) if len(samples[i:i+width])])
    if not len(rms): return []
    baseline=float(np.median(rms)); threshold=max(0.035,baseline*2.2)
    return [{"time":i*frame_ms/1000,"rms":float(v),"strength":float(v/max(baseline,1e-5))}
            for i,v in enumerate(rms) if v>=threshold]

def _word_rows(segments):
    rows=[]
    for seg in segments:
        for w in (getattr(seg,"words",None) or []):
            if getattr(w,"start",None) is not None and getattr(w,"end",None) is not None:
                token=getattr(w,"word","").strip()
                if token: rows.append({"word":token,"start":float(w.start),"end":float(w.end)})
    return rows

def score_window(text,spikes):
    lower=text.lower()
    peak=sum(float(s.get("strength",0)) for s in spikes)
    laugh=len(re.findall(r"\\b(?:haha+|hehe+|lmao|lol|laugh(?:ing|ed)?|scream(?:ing)?|rofl)\\b",lower))
    hype=len(re.findall(r"\\b(?:insane|no way|crazy|lets go|let's go|bro|what|unbelievable|clutch|wow)\\b",lower))
    return peak*1.25+ laugh*3.0 + hype*1.8 + min(text.count("!"),5)*1.2

def make_windows(segments,spikes,duration_min=20,duration_max=55):
    words=_word_rows(segments); result=[]
    for i,first in enumerate(words):
        parts=[]
        for last in words[i:]:
            duration=last["end"]-first["start"]
            if duration>duration_max: break
            parts.append(last["word"])
            if duration<duration_min or not re.search(r"[.!?][\\"']?$",last["word"]): continue
            text=" ".join(parts)
            nearby=[s for s in spikes if first["start"]<=s["time"]<=last["end"]]
            result.append({"start":first["start"],"end":last["end"],"duration":duration,"text":text,
                "score":score_window(text,nearby)})
    return result

def rank_candidates(candidates):
    key=os.getenv("GEMINI_API_KEY") or os.getenv("OPENROUTER_API_KEY")
    fallback=sorted(candidates,key=lambda c:c["score"],reverse=True)
    if not key or not candidates: return fallback
    try:
        import urllib.request
        prompt="Rank these candidate indices best-first for entertaining, self-contained streamer Shorts. Return only a JSON integer array.\\n"+json.dumps([c["text"] for c in candidates[:80]])
        if os.getenv("GEMINI_API_KEY"):
            url="https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key="+key
            payload={"contents":[{"parts":[{"text":prompt}]}]}
            req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
            body=json.loads(urllib.request.urlopen(req,timeout=20).read())["candidates"][0]["content"]["parts"][0]["text"]
        else:
            url="https://openrouter.ai/api/v1/chat/completions"
            payload={"model":"openai/gpt-4o-mini","messages":[{"role":"user","content":prompt}]}
            req=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
            body=json.loads(urllib.request.urlopen(req,timeout=20).read())["choices"][0]["message"]["content"]
        match=re.search(r"\\[[\\d,\\s]+\\]",body)
        if not match: return fallback
        indices=json.loads(match.group()); ordered=[]
        for idx in indices:
            if isinstance(idx,int) and 0<=idx<min(80,len(candidates)) and candidates[idx] not in ordered: ordered.append(candidates[idx])
        return ordered+[c for c in fallback if c not in ordered]
    except Exception: return fallback

def extract(url,output="exports",rules_path="campaign_rules.json",cam_corner="auto",cookies=None,max_clips=6):
    if not 1 <= int(max_clips) <= 6: raise ValueError("max_clips must be between 1 and 6")
    if not 1 <= int(max_clips) <= 6: raise ValueError("max_clips must be between 1 and 6")
    out=Path(output); work=out/".work"; out.mkdir(parents=True,exist_ok=True)
    audio_path=download_audio(url,work,cookies)
    import soundfile as sf
    audio,sr=sf.read(str(audio_path),dtype="float32")
    spikes=audio_energy_spikes(audio,sr)
    from faster_whisper import WhisperModel
    model=WhisperModel(os.getenv("WHISPER_MODEL","base"),device="auto",compute_type="int8")
    segments,_=model.transcribe(str(audio_path),word_timestamps=True,vad_filter=True)
    candidates=filter_candidates(make_windows(list(segments),spikes),load_rules(rules_path))
    winners=rank_candidates(candidates)[:int(max_clips)]
    for n,item in enumerate(winners,1):
        target=out/f"clip_{n:02d}.mp4"
        cmd=["yt-dlp",*cookie_args(cookies),"--download-sections",f"*{item['start']:.3f}-{item['end']:.3f}",
             "--force-keyframes-at-cuts","-f","bv*[height<=1080]+ba/b[height<=1080]",
             "--merge-output-format","mp4","-o",str(target),url]
        run(cmd); item["file"]=str(target)
    return winners
