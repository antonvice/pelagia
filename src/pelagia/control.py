"""Manage only our own wallpaper subprocess; never use broad process matching."""
from pathlib import Path
import json,os,secrets,signal,subprocess,sys,time
from contextlib import contextmanager
from .themes import THEMES
from .engine import list_scenes

def settings_path():
    return Path(os.environ.get("XDG_CONFIG_HOME",Path.home()/".config"))/"pelagia/settings.json"
def runtime():
    p=Path(os.environ.get("XDG_RUNTIME_DIR",settings_path().parent))/"pelagia"
    p.mkdir(mode=0o700,parents=True,exist_ok=True)
    return p
def read(p):
    try:return json.loads(p.read_text())
    except (OSError,ValueError):return {}
def write(p,v):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=p.with_name(p.name+".tmp")
    tmp.write_text(json.dumps(v));tmp.chmod(0o600);tmp.replace(p)
def settings():
    return {"scene":"aquarium","theme":"cyberpunk",**read(settings_path())}
def running():
    state=read(runtime()/"process.json")
    try:
        args=(Path("/proc")/str(int(state["pid"]))/"cmdline").read_bytes().split(b"\0")
        if b"pelagia" in args and b"run" in args and b"--managed-token" in args and state["token"].encode() in args:return state
    except (OSError,KeyError,TypeError,ValueError):pass
    return None
@contextmanager
def lock():
    import fcntl
    with (runtime()/"lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        yield
def start():
    if running():return
    conf=settings();token=secrets.token_hex(16)
    with (runtime()/"live.log").open("w") as log:
        p=subprocess.Popen([sys.executable,"-m","pelagia","run","--scene",conf["scene"],"--theme",conf["theme"],"--managed-token",token],stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
    write(runtime()/"process.json",{"pid":p.pid,"token":token})
    time.sleep(.5)
    if p.poll() is not None:raise RuntimeError(f"Wallpaper failed: {runtime()/'live.log'}")
def stop():
    state=running()
    if not state:return
    os.kill(state["pid"],signal.SIGTERM)
    for _ in range(50):
        if not running():return
        time.sleep(.05)
    raise RuntimeError("Wallpaper did not exit; check its log")
def control(action,scene=None,theme=None):
    if not sys.platform.startswith("linux"):raise RuntimeError("Live wallpaper control requires Linux/Wayland; render works on macOS.")
    with lock():
        if action=="start":start()
        elif action=="stop":stop()
        elif action=="toggle":stop() if running() else start()
        elif action in ("select","cycle"):
            conf=settings()
            if action=="cycle":
                names=list(THEMES);theme=names[(names.index(conf["theme"])+1)%len(names)]
            if scene:
                if scene not in list_scenes():raise ValueError("Unknown scene")
                conf["scene"]=scene
            if theme:
                if theme not in THEMES:raise ValueError("Unknown theme")
                conf["theme"]=theme
            active=bool(running())
            if active:stop()
            write(settings_path(),conf)
            if active:start()
        print(("running" if running() else "stopped")+" | "+settings()["scene"]+" / "+settings()["theme"])
