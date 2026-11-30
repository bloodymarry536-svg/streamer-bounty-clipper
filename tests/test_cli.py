from clipper.cli import make_title
def test_campaign_hook_title():
    t=make_title("Unbelievable clutch play!",{"title_prefix":"BOUNTY: ","title_templates":["{hook}{moment} 😳"]})
    assert t.startswith("BOUNTY:") and len(t)<=100
