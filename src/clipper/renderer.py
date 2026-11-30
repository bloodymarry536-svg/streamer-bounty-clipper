"""Facecam corner detection and vertical 4:10 + 6:10 rendering."""
import subprocess
import cv2
CORNERS=("top-left","bottom-left","top-right","bottom-right")

def detect_cam_corner(video,samples=12):
    cap=cv2.VideoCapture(video)
    if not cap.isOpened(): raise ValueError(f"cannot open video: {video}")
    total=max(1,int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
    width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cascade=cv2.CascadeClassifier(cv2.data.haarcascades+"haarcascade_frontalface_default.xml")
    scores={c:0.0 for c in CORNERS}
    for i in range(max(1,samples)):
        cap.set(cv2.CAP_PROP_POS_FRAMES,int(total*i/max(1,samples)))
        ok,frame=cap.read()
        if not ok: continue
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        for x,y,w,h in cascade.detectMultiScale(gray,1.1,5,minSize=(max(24,width//14),max(24,height//14))):
            cx=x+w/2; cy=y+h/2
            corner=("top-" if cy<height/2 else "bottom-")+("left" if cx<width/2 else "right")
            scores[corner]+=w*h
    cap.release()
    return max(scores,key=scores.get)

def build_filtergraph(corner="top-right",handle=""):
    if corner not in CORNERS: raise ValueError(f"unsupported camera corner: {corner}")
    x="0" if corner.endswith("left") else "iw*0.65"
    y="0" if corner.startswith("top") else "ih*0.65"
    watermark=""
    if handle:
        safe=handle.replace("\\","\\\\").replace(":","\\:").replace("'","\\'")
        watermark=f",drawtext=text='{safe}':x=w-tw-40:y=40:fontsize=34:fontcolor=white:borderw=2"
    return (f"[0:v]split=2[cam][game];"
      f"[cam]crop=iw*0.35:ih*0.35:{x}:{y},scale=1080:768:force_original_aspect_ratio=increase,crop=1080:768[face];"
      f"[game]scale=1080:1152:force_original_aspect_ratio=increase,crop=1080:1152:(iw-1080)/2:(ih-1152)/2[play];"
      f"[face][play]vstack=inputs=2,fps=60,format=yuv420p{watermark}[v]")

def render_clip(source,target,corner="auto",handle=""):
    selected=detect_cam_corner(source) if corner=="auto" else corner
    graph=build_filtergraph(selected,handle)
    subprocess.run(["ffmpeg","-y","-i",source,"-filter_complex",graph,"-map","[v]","-map","0:a?",
      "-af","loudnorm=I=-14.0:TP=-1.0:LRA=11","-r","60","-c:v","libx264","-preset","veryfast",
      "-crf","21","-c:a","aac","-b:a","192k",target],check=True)
    return target
