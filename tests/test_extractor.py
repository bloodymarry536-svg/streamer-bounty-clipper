from types import SimpleNamespace
import numpy as np
from clipper.extractor import audio_energy_spikes,make_windows,score_window
from clipper.rules import filter_candidates

def test_audio_spike_scoring():
    audio=np.zeros(16000,dtype=np.float32); audio[8000:9600]=0.8
    spikes=audio_energy_spikes(audio,16000)
    assert spikes and max(x["strength"] for x in spikes)>2

def test_campaign_filtering():
    rows=[{"text":"insane clutch","score":5},{"text":"spoiler ending","score":9}]
    assert filter_candidates(rows,{"required_keywords":["clutch"],"blocked_keywords":["spoiler"]})==rows[:1]

def test_sentence_window_duration():
    tokens=["That","was","absolutely","insane","right","there."]
    words=[SimpleNamespace(word=t,start=i*5.0,end=i*5.0+4.8) for i,t in enumerate(tokens)]
    found=make_windows([SimpleNamespace(words=words)],[])
    assert found and 20<=found[0]["duration"]<=55

def test_laughter_and_exclamation_boost():
    plain=score_window("That was a play.",[])
    hype=score_window("HAHA no way!!! that was insane!",[])
    assert hype>plain
