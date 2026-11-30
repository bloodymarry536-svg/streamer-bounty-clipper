import json
from pathlib import Path
import pytest
from clipper.youtube_uploader import _metadata, refresh_access_token, upload_from_metadata, upload_video

class FakeResponse:
    def __init__(self, payload=b"{}", headers=None):
        self.payload, self.headers = payload, headers or {}
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return self.payload

def test_missing_credentials_skip(tmp_path):
    metadata = tmp_path / "post_metadata.json"
    metadata.write_text("[]")
    result = upload_from_metadata(metadata, env={})
    assert result["skipped"] is True
    assert "YOUTUBE_CLIENT_ID" in result["reason"]

def test_metadata_includes_shorts_hashtags_and_vod_credit():
    payload = _metadata({"title": "Huge clutch", "hashtags": ["#streamer", "#bounty"],
        "source_url": "https://youtube.com/watch?v=abc",
        "credit": "Source VOD: https://youtube.com/watch?v=abc"}, "unlisted")
    assert "#Shorts" in payload["snippet"]["title"]
    assert "#Shorts" in payload["snippet"]["description"]
    assert "Source VOD:" in payload["snippet"]["description"]
    assert payload["status"]["privacyStatus"] == "unlisted"

def test_reject_invalid_privacy(tmp_path):
    with pytest.raises(ValueError):
        upload_from_metadata(tmp_path / "none.json", "private", env={})

def test_refresh_access_token_uses_refresh_grant():
    seen = {}
    def opener(request, timeout):
        seen["body"] = request.data.decode()
        return FakeResponse(b'{"access_token":"fresh-token"}')
    assert refresh_access_token("id", "secret", "refresh", opener) == "fresh-token"
    assert "grant_type=refresh_token" in seen["body"]

def test_resumable_upload_sends_video_and_returns_id(tmp_path):
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"fake-video-bytes")
    calls = []
    def opener(request, timeout):
        calls.append(request)
        if request.full_url.startswith("https://www.googleapis.com/upload/"):
            return FakeResponse(b"", {"Location": "https://upload.example/session"})
        return FakeResponse(b'{"id":"video123"}')
    result = upload_video(video, {"title": "Clip", "hashtags": ["#Shorts"]},
        "token", opener=opener, chunk_size=5)
    assert result["id"] == "video123"
    assert len(calls) == 5
    assert calls[1].get_header("Content-range") == "bytes 0-4/16"

def test_workflow_dispatch_yaml_is_valid():
    import yaml
    workflow = Path(".github/workflows/clip-and-upload.yml")
    data = yaml.safe_load(workflow.read_text())
    trigger = data.get("on", data.get(True))
    assert "workflow_dispatch" in trigger
    inputs = trigger["workflow_dispatch"]["inputs"]
    assert {"vod_url", "cam_corner", "watermark_text", "max_clips", "privacy_status"} <= set(inputs)
    assert inputs["vod_url"]["required"] is True
    assert inputs["privacy_status"]["default"] == "public"
