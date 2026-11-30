from clipper.cli import make_title

def test_campaign_aware_hook_title_and_limit():
    title=make_title("That was an unbelievable clutch play!",{"title_prefix":"GTA BOUNTY: ","title_templates":["{hook}{moment} 😳"]})
    assert title.startswith("GTA BOUNTY:") and len(title)<=100
