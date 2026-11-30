import pytest
from clipper.renderer import build_filtergraph

def test_410_610_graph_and_fps():
    graph=build_filtergraph("top-right")
    assert "scale=1080:768" in graph and "scale=1080:1152" in graph
    assert "vstack=inputs=2" in graph and "fps=60" in graph

@pytest.mark.parametrize("corner",["top-left","bottom-left","top-right","bottom-right"])
def test_corner_options(corner):
    assert "[cam]" in build_filtergraph(corner)

def test_invalid_corner():
    with pytest.raises(ValueError): build_filtergraph("center")
