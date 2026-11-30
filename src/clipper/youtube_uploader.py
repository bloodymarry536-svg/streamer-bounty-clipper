"""Direct YouTube Data API v3 uploads for rendered campaign Shorts."""
from __future__ import annotations
import json
import mimetypes
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
CHUNK_SIZE = 8 * 1024 * 1024

class YouTubeUploadError(RuntimeError):
    """Raised when OAuth or the YouTube upload API rejects an upload."""

def _open(request, opener=None):
    return (opener or urllib.request.urlopen)(request, timeout=90)

def refresh_access_token(client_id, client_secret, refresh_token, opener=None):
    body = urllib.parse.urlencode({"client_id": client_id, "client_secret": client_secret,
        "refresh_token": refresh_token, "grant_type": "refresh_token"}).encode("utf-8")
    request = urllib.request.Request(TOKEN_URL, data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with _open(request, opener) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise YouTubeUploadError(f"OAuth token refresh failed: {exc}") from exc
    token = payload.get("access_token")
    if not token:
        raise YouTubeUploadError("OAuth token refresh response did not include access_token")
    return token

def _metadata(item, privacy_status):
    title = str(item.get("title") or "Streamer highlight").strip()
    hashtags = [str(tag).strip() for tag in (item.get("hashtags") or ["#Shorts"]) if str(tag).strip()]
    if not any(tag.lower() == "#shorts" for tag in hashtags):
        hashtags.insert(0, "#Shorts")
    if "#shorts" not in title.lower():
        title = (title[:89].rstrip() + " #Shorts")[:100]
    parts = [str(item.get("caption") or "").strip(), *hashtags]
    credit = str(item.get("credit") or "").strip()
    source = str(item.get("source_url") or "").strip()
    if credit:
        parts.append(credit)
    elif source:
        parts.append(f"Source VOD: {source}")
    return {"snippet": {"title": title[:100], "description": "\n".join(p for p in parts if p)[:5000],
        "tags": [tag.lstrip("#") for tag in hashtags], "categoryId": "20"},
        "status": {"privacyStatus": privacy_status, "selfDeclaredMadeForKids": False}}

def upload_video(video_path, item, access_token, privacy_status="public", opener=None, chunk_size=CHUNK_SIZE):
    if privacy_status not in {"public", "unlisted"}:
        raise ValueError("privacy_status must be 'public' or 'unlisted'")
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(path)
    size = path.stat().st_size
    content_type = mimetypes.guess_type(path.name)[0] or "video/mp4"
    query = urllib.parse.urlencode({"uploadType": "resumable", "part": "snippet,status"})
    init = urllib.request.Request(f"{UPLOAD_URL}?{query}",
        data=json.dumps(_metadata(item, privacy_status)).encode("utf-8"),
        headers={"Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": content_type, "X-Upload-Content-Length": str(size)}, method="POST")
    try:
        with _open(init, opener) as response:
            session_url = response.headers.get("Location")
        if not session_url:
            raise YouTubeUploadError("YouTube did not return a resumable upload URL")
        sent = 0
        with path.open("rb") as stream:
            while sent < size:
                chunk = stream.read(max(1, int(chunk_size)))
                if not chunk:
                    break
                end = sent + len(chunk) - 1
                put = urllib.request.Request(session_url, data=chunk,
                    headers={"Authorization": f"Bearer {access_token}", "Content-Type": content_type,
                        "Content-Length": str(len(chunk)), "Content-Range": f"bytes {sent}-{end}/{size}"},
                    method="PUT")
                try:
                    with _open(put, opener) as response:
                        result = json.loads(response.read().decode("utf-8"))
                        sent += len(chunk)
                        if sent < size:
                            continue
                        return result
                except urllib.error.HTTPError as exc:
                    if exc.code == 308:
                        sent += len(chunk)
                        continue
                    raise
        raise YouTubeUploadError("YouTube upload ended without a video response")
    except YouTubeUploadError:
        raise
    except Exception as exc:
        raise YouTubeUploadError(f"Video upload failed for {path.name}: {exc}") from exc

def upload_from_metadata(metadata_path, privacy_status="public", env=None, opener=None):
    """Upload each metadata entry; absent OAuth secrets are a deliberate no-op."""
    if privacy_status not in {"public", "unlisted"}:
        raise ValueError("privacy_status must be 'public' or 'unlisted'")
    values = os.environ if env is None else env
    names = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    missing = [name for name in names if not values.get(name)]
    if missing:
        return {"skipped": True, "reason": "Missing YouTube credentials: " + ", ".join(missing), "uploads": []}
    metadata_file = Path(metadata_path)
    items = json.loads(metadata_file.read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise ValueError("post_metadata.json must contain a JSON array")
    token = refresh_access_token(*(values[name] for name in names), opener=opener)
    uploaded = []
    for item in items:
        if not isinstance(item, dict) or not item.get("file"):
            raise ValueError("Each post metadata entry must contain a file")
        result = upload_video(metadata_file.parent / item["file"], item, token, privacy_status, opener=opener)
        uploaded.append({"file": item["file"], "video_id": result.get("id"), "response": result})
    return {"skipped": False, "uploads": uploaded}
