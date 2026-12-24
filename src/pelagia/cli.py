"""Pelagia CLI: run live, inspect, render, and select scenes."""
import argparse,sys
from pathlib import Path
from .themes import THEMES,get_theme
from .engine import SceneConfig,make_scene,list_scenes,render_frame
from .video import render_video,CODE_THEMES

def common(p):
    p.add_argument("--scene",default="aquarium")
    p.add_argument("--theme",choices=THEMES,default="cyberpunk")
    p.add_argument("--seed",type=int,default=2718)
    p.add_argument("--fish-count",type=int,default=8)
    p.add_argument("--feed-interval",type=float,default=10.5)
    p.add_argument("--speed",type=float,default=1)
    p.add_argument("--no-hud",action="store_true")
def parser():
    p=argparse.ArgumentParser(prog="pelagia",description=__doc__)
    p.add_argument("--version",action="version",version="Pelagia 0.1.0")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("list",help="List installed scenes and themes")
    for name in ("render","still","run"):
        a=sub.add_parser(name);common(a)
        if name=="run":
            a.add_argument("--fps",type=int,default=60);a.add_argument("--body-fps",type=int,default=30)
            a.add_argument("--render-width",type=int,default=1280);a.add_argument("--monitor",type=int)
            a.add_argument("--managed-token",help=argparse.SUPPRESS)
        else:
            a.add_argument("-o","--output",type=Path,required=True)
            a.add_argument("--width",type=int,default=1280);a.add_argument("--height",type=int,default=720)
            a.add_argument("--start",type=float,default=0)
            if name=="render":
                a.add_argument("--fps",type=int,default=30);a.add_argument("--seconds",type=float,default=20)
                a.add_argument("--code-panel",action="store_true")
                a.add_argument("--code-theme",choices=CODE_THEMES,default="emerald")
    c=sub.add_parser("control");c.add_argument("action",choices=("start","stop","toggle","status","select","cycle"))
    c.add_argument("--scene");c.add_argument("--theme",choices=THEMES)
    return p

def main(argv=None):
    p=parser();a=p.parse_args(argv)
    try:
        if a.command=="list":
            print("Scenes: "+", ".join(list_scenes()))
            for n,t in THEMES.items():print(f"  {n}: {t.description}")
            print("Code themes: "+", ".join(CODE_THEMES));return 0
        if a.command=="control":
            from .control import control
            control(a.action,a.scene,a.theme);return 0
        if not (1<=a.fish_count<=32 and 1<=a.feed_interval<=120 and 0<a.speed<=10):raise ValueError("Invalid scene parameters")
        scene=make_scene(a.scene,SceneConfig(get_theme(a.theme),a.seed,a.fish_count,a.feed_interval,False if a.no_hud else None))
        if a.command=="run":
            if not (1<=a.fps<=144 and 1<=a.body_fps<=60 and 480<=a.render_width<=3840):raise ValueError("Invalid live renderer dimensions or refresh")
            try:from .live import run_live
            except ImportError as e:raise RuntimeError("Live display requires GTK3, PyGObject, pycairo and gtk-layer-shell on Linux/Wayland.") from e
            run_live(scene,a)
        elif a.command=="still":
            a.output.parent.mkdir(parents=True,exist_ok=True)
            render_frame(scene,a.start*a.speed,a.width,a.height).save(a.output)
        else:
            render_video(lambda t,w,h:render_frame(scene,t*a.speed,w,h),a.output,width=a.width,height=a.height,fps=a.fps,seconds=a.seconds,start=a.start,code_panel=a.code_panel,code_theme=a.code_theme,source_paths=scene.sources(),scene_name=scene.name)
        return 0
    except (ValueError,RuntimeError,OSError) as e:p.exit(1,f"pelagia: {e}\n")
