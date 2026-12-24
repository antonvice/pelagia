"""Scene plug-in protocol and common, independent layer compositor."""
from __future__ import annotations
from dataclasses import dataclass,field
from importlib.metadata import entry_points
from pathlib import Path
from typing import Protocol
from functools import lru_cache
import os
from PIL import Image,ImageChops,ImageDraw,ImageFilter,ImageFont
from .themes import Theme

@dataclass(frozen=True)
class SceneConfig:
    theme:Theme
    seed:int=2718
    fish_count:int=8
    feed_interval:float=10.5
    hud:bool|None=None

@dataclass
class Layer:
    image:Image.Image
    x:float=0
    y:float=0
    key:str=""
    shadow:Image.Image|None=None
    blend:str="add"

@dataclass
class Frame:
    background:Image.Image
    layers:list[Layer]=field(default_factory=list)

class Scene(Protocol):
    name:str
    def prepare(self,t:float,width:int,height:int)->Frame: ...
    def offset(self,key:str,t:float,width:int,height:int)->tuple[float,float]: ...
    def sources(self)->tuple[Path,...]: ...

def scene_factories():
    from .scenes.aquarium import AquariumScene
    out={"aquarium":AquariumScene}
    # Installed trusted packages can register a new factory. No arbitrary
    # path loading or downloading on start.
    for ep in entry_points(group="pelagia.scenes"):
        if ep.name not in out:out[ep.name]=ep
    return out

def make_scene(name:str,config:SceneConfig)->Scene:
    fs=scene_factories()
    if name not in fs:raise ValueError(f"Unknown scene {name!r}; available: {', '.join(fs)}")
    f=fs[name];f=f.load() if hasattr(f,"load") else f
    return f(config)

def list_scenes():return tuple(scene_factories())

@lru_cache(maxsize=32)
def get_font(size:int,mono:bool=True):
    package=Path(__file__).parent
    for f in [os.environ.get("PELAGIA_FONT",""),str(package/"assets"/"DejaVuSansMono.ttf"),
              "/usr/share/fonts/TTF/DejaVuSansMono.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
              "/System/Library/Fonts/Menlo.ttc"]:
        if f and Path(f).is_file():return ImageFont.truetype(f,size)
    return ImageFont.load_default(size=size)

@lru_cache(maxsize=256)
def glyph_mask(ch,cw,chh):
    m=Image.new("L",(cw,chh))
    ImageDraw.Draw(m).text((0,-1),ch,font=get_font(chh-1),fill=255)
    return m

def raster(grid,width,height,cw=8,ch=13):
    art=Image.new("RGB",(width,height))
    for y,row in enumerate(grid.cells):
        for x,c in enumerate(row):
            if c:art.paste(c.ink,(x*cw,y*ch,x*cw+cw,y*ch+ch),glyph_mask(c.char,cw,ch))
    return art

def bloom(art):
    w,h=art.size
    low=art.resize((max(1,w//2),max(1,h//2)),Image.Resampling.BILINEAR)
    glow=low.filter(ImageFilter.GaussianBlur(1.05)).point(lambda x:min(255,int(x*1.25))).resize((w,h),Image.Resampling.BILINEAR)
    fog=low.filter(ImageFilter.GaussianBlur(3.1)).point(lambda x:int(x*.69)).resize((w,h),Image.Resampling.BILINEAR)
    return ImageChops.add(ImageChops.add(art,glow),fog)

def occlusion(art):
    w,h=art.size
    low=art.convert("L").resize((max(1,w//8),max(1,h//8)),Image.Resampling.BILINEAR)
    low=low.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.85))
    a=low.point(lambda x:min(210,int(x*5.3))).resize((w,h),Image.Resampling.BILINEAR)
    mask=Image.new("RGBA",(w,h),(0,0,0,0));mask.putalpha(a);return mask

def compose(scene:Scene,frame:Frame,t:float,width:int,height:int)->Image.Image:
    bg=frame.background.copy().convert("RGB")
    for layer in frame.layers:
        dx,dy=scene.offset(layer.key,t,width,height)
        x,y=layer.x+dx,layer.y+dy;ix,iy=int(x//1),int(y//1)
        transform=(1,0,-(x-ix),0,1,-(y-iy))
        if layer.shadow:
            sh=layer.shadow.transform(layer.shadow.size,Image.Transform.AFFINE,transform,resample=Image.Resampling.BILINEAR)
            bg.paste(sh,(ix,iy),sh)
        art=layer.image.transform(layer.image.size,Image.Transform.AFFINE,transform,resample=Image.Resampling.BILINEAR)
        if layer.blend=="over":
            bg.paste(art,(ix,iy),art if art.mode=="RGBA" else None)
        else:
            canvas=Image.new("RGB",bg.size);canvas.paste(art.convert("RGB"),(ix,iy))
            bg=ImageChops.add(bg,canvas)
    return bg

def render_frame(scene:Scene,t:float,width:int,height:int)->Image.Image:
    if width<160 or height<120:raise ValueError("Canvas must be at least 160x120")
    return compose(scene,scene.prepare(t,width,height),t,width,height)
