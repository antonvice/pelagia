"""The V1 built-in wallpaper: a living bioluminescent tank."""
from pathlib import Path
from PIL import Image,ImageDraw
from .. import aquarium,jellyfish
from ..engine import SceneConfig,Frame,Layer,raster,bloom,occlusion,get_font

class AquariumScene:
    name="aquarium"
    def __init__(self,config:SceneConfig):
        self.config=config
        self.world=aquarium.Scene(config.seed,config.fish_count,config.feed_interval,config.theme)
    def sources(self):
        pkg=Path(__file__).resolve().parent.parent
        return (pkg/"aquarium.py",pkg/"jellyfish.py",Path(__file__))
    def offset(self,key,t,w,h):
        if key!="drift":return (0,0)
        gw,gh=w//8,h//13
        x,y,_=jellyfish.motion(t,gw,gh)
        return (x-gw*.5)*8,(y-gh*.5)*13
    def _hud(self,im,t):
        # Sparse sci-fi chassis; no dense dashboard or fixed bright text.
        # Telemetry fades and wanders a few pixels to reduce static retention.
        th=self.config.theme;w,h=im.size;d=ImageDraw.Draw(im);pad=max(12,int(w*.022));r=max(12,int(w*.013))
        c=th.muted; a=tuple(int(x*.60) for x in th.accent)
        for x,y,sx,sy in ((pad,pad,1,1),(w-pad,pad,-1,1),(pad,h-pad,1,-1),(w-pad,h-pad,-1,-1)):
            d.line((x,y+r*sy,x,y,x+r*sx,y),fill=c,width=1)
        # A small status beacon, not an intrusive permanent overlay.
        alpha=.25+.20*(1+__import__('math').sin(t*.22))/2
        stat=self.world.world.stats()
        f=get_font(max(10,int(w*.0105)))
        col=tuple(int(v*alpha) for v in th.accent)
        label=f"PELAGIA  //  HABITAT 01   ·   {stat['fish'].__len__():02} organisms"
        d.text((pad+r+5,pad-5),label,font=f,fill=col)
        d.line((w-pad-r*5,pad,w-pad-r,pad),fill=a,width=1)
        status=f"FEED {stat['spawned']:03}  /  CONSUMED {stat['eaten']:03}"
        d.text((pad+r+5,h-pad-12),status,font=f,fill=col)
    def prepare(self,t,w,h):
        gw,gh=w//8,h//13
        # Dark water and background life; independently computed at body rate.
        bg=raster(self.world.at(t,gw,gh),w,h)
        if self.config.hud if self.config.hud is not None else self.config.theme.hud:self._hud(bg,t)
        art=raster(jellyfish.scene(t,gw,gh,body_only=True,center_body=True,theme=self.config.theme),w,h)
        box=(max(0,w//2-int(h*.44)),max(0,h//2-int(h*.45)),min(w,w//2+int(h*.44)),min(h,h//2+int(h*.45)))
        art=bloom(art.crop(box))
        return Frame(bg,[Layer(art,box[0],box[1],"drift",occlusion(art))])
