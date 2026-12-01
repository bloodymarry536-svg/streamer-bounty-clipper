import pytest
import cv2
from clipper.renderer import build_filtergraph,write_ass_captions

def test_opencv4_face_detection_api_available():
    # The renderer's automatic facecam and scene detection depend on these APIs.
    assert hasattr(cv2, "CascadeClassifier")
    assert hasattr(cv2, "data")
    assert hasattr(cv2.data, "haarcascades")
    classifier = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    assert not classifier.empty()

def test_410_610_graph_and_fps():
    g=build_filtergraph("top-right")
    assert "scale=1080:768" in g and "scale=1080:1152" in g and "vstack=inputs=2" in g and "fps=60" in g
@pytest.mark.parametrize("corner",["top-left","bottom-left","top-right","bottom-right"])
def test_corner_options(corner): assert "[cam]" in build_filtergraph(corner)
def test_invalid_corner():
    with pytest.raises(ValueError): build_filtergraph("center")
def test_just_chatting_blurred_background():
    g=build_filtergraph(scene_mode="just-chatting")
    assert "boxblur" in g and "scale=1080:1920" in g and "vstack" not in g
def test_png_and_text_watermarks():
    g=build_filtergraph(watermark_text="@creator",watermark_png="logo.png")
    assert "colorchannelmixer=aa=0.820" in g and "drawtext" in g and "overlay=" in g
def test_two_word_ass_captions(tmp_path):
    p=tmp_path/"cap.ass"
    write_ass_captions([{"word":"Hello","start":.1,"end":.4},{"word":"world!","start":.4,"end":.8},{"word":"Again","start":1,"end":1.3}],p)
    s=p.read_text()
    assert s.count("Dialogue:")==2 and r"\pos(540,768)" in s and "Hello" in s
def test_detection_functions_exist():
    from clipper.renderer import detect_cam_corner,detect_scene_mode
    assert callable(detect_cam_corner) and callable(detect_scene_mode)
