import json
from pathlib import Path
from pelagia.engine import SceneConfig,make_scene,render_frame,list_scenes
from pelagia.themes import THEMES
from pelagia.cli import main

def test_themes_and_sizes():
    assert "aquarium" in list_scenes()
    for theme in THEMES.values():
        scene=make_scene("aquarium",SceneConfig(theme))
        for w,h in [(640,360),(360,640)]:
            im=render_frame(scene,1.2,w,h)
            assert im.size==(w,h) and im.getbbox()
def test_cli_still(tmp_path):
    assert main(["list"])==0
    output=tmp_path/"sample.png"
    assert main(["still","--width","640","--height","360","-o",str(output)])==0
    assert output.stat().st_size>1000
def test_plugin_manifest():
    root=Path(__file__).resolve().parents[1]
    manifest=json.loads((root/"manifest.json").read_text())
    assert manifest["schemaVersion"]==1
    assert (root/manifest["entryPoints"]["barWidget"]).is_file()
