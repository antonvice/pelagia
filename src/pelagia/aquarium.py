#!/usr/bin/env python3
"""PELAGIA // a tiny agent-based aquarium. Fixed-step world, independent ASCII renderer.
Positions are normalized; physics is independent of screen size and frame rate."""
from dataclasses import dataclass,field
import random,math,threading
from functools import lru_cache
from collections import deque
from .jellyfish import Grid,rgb,luminous,smooth,motion
from .themes import Theme,get_theme

TAU=math.tau
DT=1/60
def clamp(x,a,b):return max(a,min(b,x))
def norm(x,y):return math.hypot(x,y)
def unit(x,y):
    d=norm(x,y)
    return (x/d,y/d) if d>1e-8 else (0.,0.)
def limit(x,y,m):
    d=norm(x,y)
    return (x*m/d,y*m/d) if d>m else (x,y)
@dataclass
class Fish:
    name:str
    x:float;y:float;vx:float;vy:float
    hue:float;size:float;cruise:float;hunger:float
    phase:float;depth:float
    heading:float=0
    goal:int|None=None
    eaten:int=0
    targets:int=0
    turn:float=0
    target_x:float=.5
    target_y:float=.4
    next_wander:float=0
    sight:float=.40
    home_y:float=.42
@dataclass
class Food:
    id:int;x:float;y:float;vx:float;sink:float
    born:float
@dataclass
class Spark:
    x:float;y:float;t:float;hue:float

class Aquarium:
    def __init__(self,seed=2718,fish_count=8,feed_interval=10.5):
        if not 1<=fish_count<=32 or not 1<=feed_interval<=120:raise ValueError("fish count 1–32, feed interval 1–120s")
        self.seed=seed;self.rng=random.Random(seed);self.feed_interval=feed_interval
        self.fish=[];self.food=[];self.sparks=[];self.eaten_ids=set()
        self.events=deque(maxlen=160);self.num_eaten=0;self.num_spawned=0;self.missed=0
        self.tick=0;self.next_feed=1.6;self._lock=threading.RLock()
        hues=[.49,.10,.74,.47,.06,.56,.14,.78,.50,.60]
        for i in range(fish_count):
            x=self.rng.uniform(.12,.88);y=self.rng.uniform(.21,.68);a=self.rng.uniform(-math.pi,math.pi)
            s=self.rng.uniform(.037,.052)
            self.fish.append(Fish(f"fish-{i+1}",x,y,s*math.cos(a),s*math.sin(a),hues[i%len(hues)],self.rng.uniform(.78,1.35),s,self.rng.uniform(.42,.9),self.rng.uniform(0,TAU),self.rng.uniform(.4,1),heading=a,sight=self.rng.uniform(.24,.47),home_y=self.rng.uniform(.27,.68)))
    @property
    def time(self):return self.tick*DT
    def feed(self,x=None,n=3):
        x=self.rng.uniform(.17,.83) if x is None else clamp(x,.10,.90)
        for i in range(n):
            self.num_spawned+=1
            self.food.append(Food(self.num_spawned,clamp(x+self.rng.uniform(-.035,.035),.05,.95),.045-self.rng.uniform(0,.025),self.rng.uniform(-.004,.004),self.rng.uniform(.016,.026),self.time))
        self.events.append((round(self.time,2),"feed",n,round(x,3)))
    def step(self):
        with self._lock:self._step()
    def _step(self):
        t=self.time
        if t>=self.next_feed:
            self.feed(n=self.rng.randint(2,4))
            self.next_feed=t+self.rng.uniform(self.feed_interval*(8/10.5),self.feed_interval*(13/10.5))
        for p in self.food:
            p.x=clamp(p.x+(p.vx+.002*math.sin(p.id+t*.8))*DT,.035,.965)
            p.y+=p.sink*DT
        expired={p.id for p in self.food if p.y>.865}
        self.missed+=len(expired);self.food=[p for p in self.food if p.id not in expired]
        # Per-agent steering: hunger, distance, mild persistence, peer separation.
        before=[(f.x,f.y,f.vx,f.vy) for f in self.fish]
        for i,f in enumerate(self.fish):
            f.hunger=clamp(f.hunger+DT*.027,0.,1.)
            target=None
            perceived=[p for p in self.food if norm((p.x-f.x)*1.45,p.y-f.y)<f.sight+.12*f.hunger]
            if perceived and f.hunger>.16:
                def cost(p):
                    d=norm((p.x-f.x)*1.6,p.y-f.y)
                    return d-(.045 if p.id==f.goal else 0)
                target=min(perceived,key=cost)
            if target is not None:
                if target.id!=f.goal:f.targets+=1
                f.goal=target.id
                # Intercept moving food, not its historic position.
                dx=(target.x+target.vx*.45)-f.x;dy=(target.y+target.sink*.45)-f.y
                desired= f.cruise*(1.72+.44*f.hunger)
            else:
                f.goal=None
                if t>=f.next_wander or norm(f.target_x-f.x,f.target_y-f.y)<.045:
                    f.target_x=self.rng.uniform(.07,.93);f.target_y=clamp(f.home_y+self.rng.uniform(-.19,.19),.15,.77)
                    f.next_wander=t+self.rng.uniform(4.,9.)
                dx=f.target_x-f.x;dy=f.target_y-f.y
                desired=f.cruise
            ux,uy=unit(dx,dy);dvx,dvy=ux*desired,uy*desired
            ax=(dvx-f.vx)*3.2;ay=(dvy-f.vy)*3.2
            # Soft walls, bottom clearance; stronger steering near the edges.
            for coord,lo,hi,axis in [(f.x,.055,.945,0),(f.y,.105,.795,1)]:
                q=max(0,lo+.07-coord)/.07-max(0,coord-hi+.07)/.07
                if axis==0:ax+=q*.32
                else:ay+=q*.28
            for j,(ox,oy,ovx,ovy) in enumerate(before):
                if i==j:continue
                rx=f.x-ox;ry=f.y-oy;d=norm(rx*1.5,ry)
                if .0001<d<.048:
                    ax+=rx/d*(.048-d)*6;ay+=ry/d*(.048-d)*6
            ax,ay=limit(ax,ay,.38)
            f.vx,f.vy=limit(f.vx+ax*DT,f.vy+ay*DT,desired*1.22)
            f.x+=f.vx*DT;f.y+=f.vy*DT
            # Reflect rather than teleport across a boundary.
            if f.x<.045 or f.x>.955:f.vx*=-.85;f.x=clamp(f.x,.045,.955)
            if f.y<.085 or f.y>.82:f.vy*=-.75;f.y=clamp(f.y,.085,.82)
            if norm(f.vx,f.vy)>.004:
                goal=math.atan2(f.vy,f.vx);delta=(goal-f.heading+math.pi)%TAU-math.pi
                f.heading+=clamp(delta,-3.6*DT,3.6*DT)
        # Atomic food arbitration: only one fish can win a pellet.
        survivors=[]
        for p in self.food:
            contenders=[]
            for i,f in enumerate(self.fish):
                # Location of the mouth rather than arbitrary center.
                mx=f.x+.012*f.size*math.cos(f.heading);my=f.y+.012*f.size*math.sin(f.heading)
                d=norm((mx-p.x)*1.45,my-p.y)
                if d<.025*f.size and f.hunger>.16:contenders.append((d,i))
            if contenders:
                _,i=min(contenders);f=self.fish[i]
                assert p.id not in self.eaten_ids
                self.eaten_ids.add(p.id);
                if len(self.eaten_ids)>4096:self.eaten_ids.difference_update(x for x in sorted(self.eaten_ids)[:1024])
                self.num_eaten+=1;f.eaten+=1
                f.hunger=max(.02,f.hunger-.55);self.sparks.append(Spark(p.x,p.y,t,f.hue))
                self.events.append((round(t,2),"eat",p.id,f.name,len(contenders)))
            else:survivors.append(p)
        self.food=survivors
        self.sparks=[s for s in self.sparks if t-s.t<.85]
        self.tick+=1
    def advance_to(self,t):
        with self._lock:
            goal=max(0,int(t/DT))
            while self.tick<goal:self._step()
    def stats(self):
        return {"time":round(self.time,2),"spawned":self.num_spawned,"eaten":self.num_eaten,"missed":self.missed,"remaining":len(self.food),"fish":[{"name":f.name,"eaten":f.eaten,"targets":f.targets,"hunger":round(f.hunger,2)} for f in self.fish]}

# --- Original ASCII environment renderer. Simulation never depends on pixels. ---
rr=random.Random(2189)
PLANKTON=[(rr.random(),rr.random(),rr.random(),rr.random()*TAU) for _ in range(130)]
ROCKS=[(.055,.98,.073,.19),(.15,.985,.078,.126),(.25,1.026,.10,.105),(.60,1.012,.067,.085),(.75,.98,.10,.145),(.88,.98,.075,.20),(.96,1.01,.075,.14)]
PLANTS=[(.035,.96,.29),(.095,.947,.18),(.205,.98,.17),(.35,.99,.13),(.68,.97,.17),(.83,.95,.29),(.96,.99,.22)]
BUBBLES=[(rr.choice([.08,.21,.76,.91])+rr.uniform(-.035,.035),rr.random(),rr.uniform(.024,.042),rr.random(),rr.random()*TAU) for _ in range(39)]
BED=[(rr.random(),rr.uniform(.905,.999),rr.random()) for _ in range(400)]
def backdrop(t,w,h,theme=None):
    theme=theme or get_theme("abyss");g=Grid(w,h)
    # Surface shimmer, plankton in deep blue water.
    for i in range(w):
        y=(.052+.006*math.sin(i*.12+t*.40)+.004*math.sin(i*.049-t*.27))*h
        light=.07+.08*(.5+.5*math.sin(i*.15+t*.45))
        if math.sin(i*.28+t*.34)>.02:g.put(i,y,'~',rgb(theme.water,.52,light),-20)
    for x,y,l,p in PLANKTON:
        x=(x+.006*math.sin(t*.16+p))%1
        y=(y+.008*math.cos(t*.20+p))%1
        if y<.91:g.put(x*w,y*h,'·' if l<.7 else '+',rgb(theme.water,.43,.10+.13*l*(.6+.4*math.sin(t*.45+p))),-20)
    # Light shafts dissolve into fine ASCII particles rather than flat fills.
    for i in range(4):
        for k in range(30):
            u=k/30; y=.075+u*.43
            x=.06+i*.25+.075*u+.018*math.sin(u*7+t*.22+i)
            for z in range(3):
                off=(z-1)*(.006+.008*u)
                if (k+z+i)%3==0:g.put((x+off)*w,y*h,'·',rgb(theme.water,.45,.055+.039*(1-u)),-19)
    # Gravel substrate with layered slate and pebbles.
    for x,y,l in BED:
        if y>=.935+.008*math.sin(15*x):g.put(x*w,y*h,'.:oO'[min(3,int(l*4))],rgb(theme.rock if l<.65 else theme.plant,.30,.14+.16*l),-16)
    for n,(cx,cy,rx,ry) in enumerate(ROCKS):
        for yy in range(max(0,int((cy-ry)*h)),h):
            for xx in range(max(0,int((cx-rx)*w)),min(w,int((cx+rx)*w)+1)):
                X=(xx/w-cx)/rx;Y=(yy/h-cy)/ry
                q=X*X+Y*Y+.14*math.sin(X*10+n)*math.cos(Y*8+n)
                if q>1:continue
                light=.23+.12*max(0,-Y)+.065*math.sin(X*14+Y*19+n)
                glyph='.,:;=+#%'[min(7,max(0,int((1-q)*5+light*3)))]
                if q>.82 and Y<-.2:glyph='_' if abs(X)<.55 else '/' if X<0 else '\\';light+=.09
                g.put(xx,yy,glyph,rgb(theme.rock+.035*math.sin(n),.29,light),-12+(-q))
    # Swaying plants and fronds, silhouettes behind fish.
    for i,(x,base,length) in enumerate(PLANTS):
        for n in range(5):
            a=(n-2)*.010
            l=length*(.57+.43*math.sin((n+1)*.94)**2)
            last=(x*w,base*h)
            for j in range(1,25):
                u=j/24;xx=(x+a*u+.019*u*u*math.sin(t*.71-u*2+i+n*.5))*w
                yy=(base-l*u)*h
                col=rgb(theme.plant+.035*math.sin(i+n*.6),.72,.22+.16*u)
                g.line(last,(xx,yy),'|' if abs(xx-last[0])<.7 else '/' if xx<last[0] else '\\',col,-10)
                if j%5==0 and j<22:
                    side=(-1 if (j//5+n)%2 else 1)
                    ex=xx+side*(.012+.012*(1-u))*w;ey=yy-.034*h
                    g.line((xx,yy),(ex,ey),'\x2f' if side>0 else '\\',rgb(theme.plant+.015,.67,.22+.11*u),-10)
                last=(xx,yy)
    # Bubble streams emerge from substrate and drift toward the water surface.
    for x,ph,sp,l,p in BUBBLES:
        age=(t*sp+ph)%1;y=.95-.91*age;xx=x+.009*math.sin(t*.55+age*6+p)
        val=(.18+.30*l)*min(1,(1-age)*7)
        g.put(xx*w,y*h,'O' if l>.77 and age>.3 else 'o' if l>.40 else '°',rgb(theme.water,.35,val),-5)
    return g

def paint_fish(g,f,t,w,h,hue=None):
    # Aspect-correct local coordinates: compact oval body, fan tail, dorsal
    # fin and single bright eye. Tail undulates with actual swim speed.
    scale=min(w/160,h/55)*f.size*(.65+.35*f.depth)
    sx=f.x*w;sy=f.y*h
    # Mostly horizontal orientation, banking subtly on ascent/descent.
    # Never snap on direction change: simulation heading is continuous.
    face=1 if math.cos(f.heading)>=0 else -1
    horizontal=max(.22,abs(math.cos(f.heading)))
    heading=clamp(math.atan2(math.sin(f.heading)*h*1.60,max(1,abs(math.cos(f.heading))*w)),-.42,.42)*face
    c,s=math.cos(heading),math.sin(heading)
    phase=t*(5+norm(f.vx,f.vy)*28)+f.phase
    def proj(x,y):
        x*=scale*face*(.35+.65*horizontal);y*=scale*1.47
        return sx+c*x-s*y,sy+(s*x+c*y)/1.60
    color=f.hue if hue is None else hue;intensity=.56+.32*f.depth
    depth=2+f.depth
    for j in range(-3,4):
        for i in range(-8,9):
            u=i/8;v=j/3
            if u*u+(v/(.78+.16*u))**2>1:continue
            px,py=proj(i*.70,j*.78);light=.55+.24*(1-v)*.5+.12*math.cos(i*.75-j)
            glyph='.:;+=x#'[min(6,max(0,int(light*7)))]
            if abs(j)<1:glyph='=' if i%3 else ':'
            ink=luminous(color+.025*math.sin(i*.7),.79,light*intensity,.025+.10*max(0,-v))
            g.put(px,py,glyph,ink,depth)
    # Dorsal and forked tail; separate fin strokes.
    for side in [-1,1]:
        last=proj(-4.8,0)
        for i in range(1,7):
            u=i/6;x=-4.8-u*4.7;y=side*u*2.65+math.sin(phase-u*3.5)*u*1.65
            p=proj(x,y)
            g.line(last,p,'/' if side>0 else '\\',rgb(color,.70,intensity*.70),depth-.05);last=p
    g.line(proj(-1,-2),proj(.7,-3.3),'^',rgb(color,.65,intensity*.74),depth)
    px,py=proj(3.4,-.8);g.put(px,py,'o',luminous(color,.36,.87,.45),depth+.1)
    px,py=proj(5.1,.25);g.put(px,py,'>' if face>0 else '<',rgb(color,.52,.65),depth+.1)
    # Small distinctive stripes.
    for x in [-2.7,-.5]:
        px,py=proj(x,0);g.put(px,py,'|',rgb((color+.04)%1,.72,.40+.22*f.depth),depth+.1)

def paint_entities(g,world,t,w,h,theme=None):
    theme=theme or get_theme("abyss")
    for p in world.food:
        xx=p.x*w;yy=p.y*h
        g.put(xx,yy,'*' if math.sin(t*4+p.id)>.6 else '·',luminous(.11,.76,.97,.32),4.0)
    for f in sorted(world.fish,key=lambda z:z.depth):
        i=int(f.name.split("-")[-1])-1
        paint_fish(g,f,t,w,h,theme.fish_hues[i%len(theme.fish_hues)])
    for spark in world.sparks:
        age=t-spark.t
        if age<0 or age>.85:continue
        for i in range(5):
            a=i*TAU/5;d=age*3
            g.put(spark.x*w+d*math.cos(a),spark.y*h+d*math.sin(a),'+' if i%2 else '*',luminous(.13,.4,(1-age/.85)*.9,.10*(1-age/.85)),5.0)
    return g

class Scene:
    def __init__(self,seed=2718,fish_count=8,feed_interval=10.5,theme=None):
        self.theme=theme or get_theme("abyss");self.args=(seed,fish_count,feed_interval);self.world=Aquarium(*self.args);self.seed=seed;self.lock=threading.RLock()
    def at(self,t,w,h):
        with self.lock:
            if t+DT<self.world.time:self.world=Aquarium(*self.args)
            self.world.advance_to(t)
            return paint_entities(backdrop(t,w,h,self.theme),self.world,t,w,h,self.theme)
@lru_cache(maxsize=3)
def scene_instance(seed=2718,fish_count=8,feed_interval=10.5):return Scene(seed,fish_count,feed_interval)
_config=(2718,8,10.5)
def configure(seed=2718,fish_count=8,feed_interval=10.5):
    global _config
    _config=(seed,fish_count,feed_interval)
def aquarium_scene(t,w,h):
    return scene_instance(*_config).at(t,w,h)

if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser();p.add_argument('--seconds',type=float,default=120);p.add_argument('--seed',type=int,default=2718);p.add_argument('--events',action='store_true');p.add_argument('--fish-count',type=int,default=8);p.add_argument('--feed-interval',type=float,default=10.5);a=p.parse_args()
    sim=Aquarium(a.seed,a.fish_count,a.feed_interval);sim.advance_to(a.seconds);print(json.dumps(sim.stats(),indent=2))
    if a.events:
        for event in sim.events:print(event)
