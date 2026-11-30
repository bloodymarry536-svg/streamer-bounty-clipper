import pytest
from clipper.renderer import build_filtergraph,write_ass_captions

def test_410_610_graph_and_fps():
    graph=build_filtergraph("top-right")
    assert "scale=1080:768" in graph and "scale=1080:1152" in graph
    assert "vstack=inputs=2" in graph and "fps=60" in graph

@pytest.mark.parametrize("corner",["top-left","bottom-left","top-right","bottom-right"])
def test_corner_options(corner):
    assert "[cam]" in build_filtergraph(corner)

def test_invalid_corner():
    with pytest.raises(ValueError): build_filtergraph("center")

def test_just_chatting_blurred_background():
    graph=build_filtergraph("top-right",scene_mode="just-chatting")
    assert "boxblur" in graph and "scale=1080:1920" in graph and "vstack" not in graph

def test_png_and_text_watermarks():
    graph=build_filtergraph("top-right",watermark_text="@creator",watermark_png="logo.png")
    assert "colorchannelmixer=aa=0.820" in graph and "drawtext" in graph and "overlay=" in graph

def test_two_word_ass_captions_at_seam(tmp_path):
    path=tmp_path/"cap.ass"
    write_ass_captions([{"word":"Hello","start":0.1,"end":0.4},{"word":"world!","start":0.4,"end":0.8},{"word":"Again","start":1,"end":1.3}],path)
    data=path.read_text()
    assert data.count("Dialogue:")==2 and r"\pos(540,768)" in data and "Hello" in data

def test_static_facecam_detector_is_exposed():
    from clipper.renderer import detect_cam_corner,detect_scene_mode
    assert callable(detect_cam_corner) and callable(detect_scene_mode)
