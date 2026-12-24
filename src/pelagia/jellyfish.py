#!/usr/bin/env python3
"""PELAGIA // procedural ASCII life. Python standard library only."""
import argparse, bisect, colorsys, math, random, shutil, sys, time, threading
from dataclasses import dataclass
from functools import lru_cache

TAU = math.tau
LOOP = 120.0
RAMP = ".,:;il!t+*xvzcnaeo02345679%$#&8@"
PALETTES = [(.57,.79),(.49,.91),(.86,.56),(.93,.12),(.13,.47),(.67,.88)]
rng = random.Random(42)
STARS = [(rng.random(),rng.random(),rng.random(),rng.random()*TAU) for _ in range(155)]

def smooth(x):
    x=max(0,min(1,x)); return x*x*(3-2*x)

def mixh(a,b,k): return (a+((b-a+.5)%1-.5)*k)%1

def palette(t):
    p=t/LOOP*4*len(PALETTES); i=int(p)%len(PALETTES); k=smooth(p%1)
    a,b=PALETTES[i]; c,d=PALETTES[(i+1)%len(PALETTES)]
    return mixh(a,c,k),mixh(b,d,k)

def rgb(h,s,v):
    return tuple(round(255*x) for x in colorsys.hsv_to_rgb(h%1,max(0,min(1,s)),max(0,min(1,v))))

def luminous(h,s,v,white=0):
    # Colored light with locally desaturated, icy-white emissive cores.
    c=rgb(h,s,v)
    white=max(0,min(.94,white))
    return tuple(round(k+(255-k)*white) for k in c)

@dataclass
class Cell:
    char: str
    ink: tuple
    depth: float

class Grid:
    def __init__(self,w,h):
        self.w,self.h=w,h
        self.cells=[[None]*w for _ in range(h)]
    def put(self,x,y,char,ink,depth):
        ix,iy=round(x),round(y)
        if 0<=ix<self.w and 0<=iy<self.h:
            old=self.cells[iy][ix]
            if old is None or old.depth<depth:
                self.cells[iy][ix]=Cell(char,ink,depth)
    def line(self,a,b,char,ink,depth):
        dx,dy=b[0]-a[0],b[1]-a[1]
        n=max(1,math.ceil(max(abs(dx),abs(dy))*1.3))
        for j in range(n+1):
            k=j/n; self.put(a[0]+k*dx,a[1]+k*dy,char,ink,depth)
    def ansi(self):
        out=[]
        for row in self.cells:
            color=None; line=[]
            for c in row:
                if c is None: line.append(" "); continue
                if c.ink!=color:
                    color=c.ink;line.append("\x1b[38;2;%d;%d;%dm"%color)
                line.append(c.char)
            out.append("".join(line)+"\x1b[0m")
        return "\r\n".join(out)

class Foreground(Grid):
    """Sparse, unbounded z-buffer; fit the whole animal into the aquarium."""
    def __init__(self):
        self.points={}
    def put(self,x,y,char,ink,depth):
        key=round(x),round(y)
        old=self.points.get(key)
        if old is None or depth>old.depth:
            self.points[key]=Cell(char,ink,depth)
    def composite(self,target):
        if not self.points:return target
        xmin=min(x for x,y in self.points);xmax=max(x for x,y in self.points)
        ymin=min(y for x,y in self.points);ymax=max(y for x,y in self.points)
        # Reposition the uncut organism rather than chopping off tentacles.
        # On unusually small terminals shrink the body to fit, keeping the full silhouette.
        k=min(1.0,(target.w-4)/max(1,xmax-xmin),(target.h-4)/max(1,ymax-ymin))
        mx=(xmin+xmax)*.5;my=(ymin+ymax)*.5
        hw=(xmax-xmin)*k*.5;hh=(ymax-ymin)*k*.5
        cx=max(2+hw,min(target.w-2-hw,mx))
        cy=max(2+hh,min(target.h-2-hh,my))
        mapped={}
        for (x,y),c in self.points.items():
            key=round(cx+k*(x-mx)),round(cy+k*(y-my))
            old=mapped.get(key)
            if old is None or c.depth>old.depth:mapped[key]=c
        for (x,y),c in mapped.items():
            if 0<=x<target.w and 0<=y<target.h:target.cells[y][x]=c
        return target

class Drift:
    """A seeded, continuous billiard trajectory. Every collision selects a new
    inward bearing; positions never teleport and the path never loops."""
    def __init__(self,w,h,seed=1126):
        self.rng=random.Random(seed)
        self.lock=threading.RLock()
        # Safety margins in cell units account for the bell, full tentacle
        # silhouette and gentle body bank at different display aspect ratios.
        unit=min(w/80,h/54)
        self.lo=(min(w*.36,23*unit+2),min(h*.43,19.1*unit+1.5))
        self.hi=(w-self.lo[0],h-min(h*.44,22.0*unit+1.5))
        self.w,self.h=w,h
        self.speed=2.80*unit
        self.segments=[]
        self.ends=[]
        self.next=(0.,w*.32,h*.45,self.speed*.93,self.speed*.36)
    def extend(self):
        t,x,y,vx,vy=self.next
        lx,ly=self.lo; hx,hy=self.hi
        # Guarantee the initial anchor is inside the aquarium.
        x=max(lx,min(hx,x));y=max(ly,min(hy,y))
        tx=((hx-x) if vx>0 else (lx-x))/vx
        ty=((hy-y) if vy>0 else (ly-y))/vy
        dt=max(1e-6,min(tx,ty))
        self.segments.append((t,x,y,vx,vy,dt)); self.ends.append(t+dt)
        x+=vx*dt;y+=vy*dt
        # Reflect the normal component; vary the outgoing angle at every
        # bounce, with neither axis approaching zero.
        a=self.rng.uniform(.28,1.1)
        speed=self.speed*self.rng.uniform(.85,1.18)
        if tx<=ty:
            vx=-math.copysign(speed*math.cos(a),vx)
            vy=math.copysign(speed*math.sin(a),vy)
        else:
            vx=math.copysign(speed*math.cos(a),vx)
            vy=-math.copysign(speed*math.sin(a),vy)
        # Corner collisions reflect both components.
        if x<=lx+1e-5:vx=abs(vx)
        if x>=hx-1e-5:vx=-abs(vx)
        if y<=ly+1e-5:vy=abs(vy)
        if y>=hy-1e-5:vy=-abs(vy)
        self.next=(t+dt,x,y,vx,vy)
    def at(self,t):
        with self.lock:return self._at(t)
    def _at(self,t):
        t=max(0.,t)
        while not self.ends or self.ends[-1]<=t:self.extend()
        i=bisect.bisect_right(self.ends,t)
        a,x,y,vx,vy,d=self.segments[i]
        elapsed=t-a
        # Smooth the bank across the collision, keeping translation linear.
        lean=.24*vx/self.speed
        if i and elapsed<1.35:
            old=self.segments[i-1][3]
            q=smooth(elapsed/1.35)
            lean=.24*(old*(1-q)+vx*q)/self.speed
        return x+vx*elapsed,y+vy*elapsed,lean

@lru_cache(maxsize=12)
def path(w,h):
    return Drift(w,h)

def motion(t,w,h):
    return path(w,h).at(t)

def scene(t,w=150,h=82,body_only=False,background_only=False,center_body=False,theme=None):
    from .themes import get_theme
    theme=theme or get_theme("abyss")
    phase=TAU*t/LOOP
    g=Grid(w,h)
    primary,accent=palette(t)
    base=theme.jelly_base+theme.jelly_shift*math.sin(t*.17)
    if not body_only:
        # Sparse drifting plankton; every trajectory loops.
        for ux,uy,light,offset in STARS:
            x=(ux+.012*math.sin(phase+offset))*w
            y=((uy+.02*math.cos(phase+offset))%1)*h
            v=.08+.19*light*(.55+.45*math.sin(phase*13+offset))
            g.put(x,y,"+" if light>.92 else "." if light>.4 else "·",rgb(.62,.3,v),-10)
        # Ghostly distant jellyfish silhouettes.
        for i,(gx,gy,s) in enumerate([(.12,.34,1),(.87,.32,.9),(.10,.67,.8),(.88,.72,.75)]):
            x=w*gx+math.sin(phase*2+i)*1.3; y=h*gy+math.cos(phase*2+i)*1.6
            ink=rgb(primary+i*.15,.65,.26+.04*math.sin(phase+i))
            for a in range(13):
                th=math.pi*a/12
                g.put(x+4.4*s*math.cos(th),y-2.8*s*math.sin(th),".-:'"[a%4],ink,-8)
            for j in range(5):
                for k in range(6):
                    xx=x+(j-2)*1.5*s+.5*math.sin(k*.75+phase*3+i+j)
                    g.put(xx,y+k*s,"(" if (k+j)%2 else ")",ink,-8)
    if not body_only:
        from .aquarium import aquarium_scene
        g=aquarium_scene(t,w,h)
    if background_only:return g
    background=g;g=Foreground()
    # Continuous drift with independently pulsating bell and gently banking
    # head. A body-only centered scene is also the high-FPS sprite source.
    cx,cy,lean=motion(t,w,h)
    if center_body:cx,cy=w*.5,h*.5
    beat=TAU*t/2.65
    pulse=(.5+.5*math.sin(beat-.65))**2.4
    depth=.5+.5*math.sin(t*.25-.5)
    size=(.53+.035*depth)*min(w/80,h/54)
    radius=(25.3-4.0*pulse)*size
    tall=(15.2+2.6*pulse)*size
    roll=lean*.78+.065*math.sin(t*.8)
    pitch=.18*math.sin(t*.32+.8)
    yaw=.58*math.sin(t*.25)+.20*math.sin(t*.52)
    pivot=14.5*size
    cs_y, sn_y=math.cos(yaw),math.sin(yaw)
    cs_p, sn_p=math.cos(pitch),math.sin(pitch)
    cs_r, sn_r=math.cos(roll),math.sin(roll)
    inv_p=1/(145*min(w/80,h/54))
    @lru_cache(maxsize=256)
    def tail(flex):
        return size*8.0*flex*flex*(motion(max(0,t-2.4*flex),w,h)[2]-lean)+size*2.5*flex*flex*math.sin(t*.72-3*flex)
    def project(x,y,z,flex=0.0):
        # A lagging tail bends relative to the head, not just sinusoidal sway.
        x+=tail(flex)
        # Rotate in true aspect-correct 3D about the body's centre.
        # Yaw is axial twist (bell stays facing direction of travel).
        xx=x*cs_y+z*sn_y
        zz=z*cs_y-x*sn_y
        yy=(y-pivot)*1.5556
        yp=yy*cs_p-zz*sn_p
        zp=zz*cs_p+yy*sn_p
        xp=xx*cs_r-yp*sn_r
        yp2=xx*sn_r+yp*cs_r
        # Subtle perspective as the animal tilts toward or away from us.
        perspective=1/(1-zp*inv_p)
        return (cx+xp*perspective,cy+yp2*perspective/1.5556,zp)
    # Four ruffled oral arms, shaded like soft glowing ribbons.
    reach=1.0  # Fully formed from the very first frame, including loop seam.
    for i in range(6):
        a=i*TAU/6
        for j in range(int(54*reach)+1):
            u=j/54
            length=(33+4*math.sin(i*2.1))*size
            y=1.5*size+u*length
            twist=a+u*5+math.sin(beat-5*u)*.42
            spread=(4.8+4.1*math.sin(math.pi*u))*size
            xc=spread*math.cos(twist)+3.7*size*u*math.sin(beat-5*u)
            zc=spread*math.sin(twist)
            half=4.0*size*(math.sin(math.pi*(u*.91+.05))**.65)*(1-u*.50)
            for k in range(9):
                v=k/4-1
                x=xc+half*v*math.cos(twist)
                z=zc+half*v*math.sin(twist)+.8*size*math.sin(v*9+u*23+beat)
                px,py,pz=project(x,y,z,u)
                light=.48+.32*math.cos(v*9+u*33+beat)+.19*math.sin(twist)
                shimmer=(.5+.5*math.sin(u*31-beat*2+i*1.8+v*3))**5
                hue=(base+theme.jelly_span*(.08+.055*math.sin(u*4.4-t*.55+i*.7)+.018*v))%1
                ink=luminous(hue,.59,.76+.24*max(0,min(1,light)),.16+.45*shimmer)
                glyph=RAMP[min(len(RAMP)-1,max(0,int((light*.7+.28)*len(RAMP))))]
                g.put(px,py,glyph,ink,pz)
    # Thin stinging threads. Traveling waves move downward from the bell.
    for i in range(24):
        a=i*TAU/24
        length=(37+7*math.sin(i*1.83)+2.8*(i%3))*size
        last=None
        for j in range(int(62*reach)+1):
            u=j/62
            r=radius*(.88+.32*math.sin(math.pi*u)-.34*u)+size*5.0*u*math.sin(u*TAU+i)
            sway=size*u*(6.7*math.sin(beat-6*u+i*.23)+3.8*math.sin(phase*7+u*12+i))
            x=r*math.cos(a)+sway
            y=.2*size+length*u - size*1.3*math.sin(math.pi*u)*math.cos(beat-6*u+i)
            z=r*math.sin(a)*.60
            px,py,pz=project(x,y,z,u)
            if last is not None:
                dx=px-last[0]; dy=py-last[1]
                glyph="|" if abs(dx)<abs(dy)*.32 else ("-" if abs(dy)<abs(dx)*.30 else ("\\" if dx*dy>0 else "/"))
                pulse_glow=math.exp(-(min(abs(u-(beat/TAU%1)),1-abs(u-(beat/TAU%1)))/.10)**2)
                v=.64+.28*(.5+.5*math.cos(a))+.08*pulse_glow
                glint=(.5+.5*math.sin(beat*2-u*24+i*1.2))**6
                hue=(base+theme.jelly_span*(.055+.07*math.sin(u*4.8-t*.53+i*.15)+.035*math.sin(a)))%1
                ink=luminous(hue,.55,v,.18+.39*pulse_glow+.28*glint)
                if glint>.84: glyph="+" if i%3==0 else ":"
                g.line(last,(px,py),glyph,ink,pz-3.0)
            last=(px,py)
    # Dense translucent bell as projected points on a curved, fluted dome.
    for j in range(25):
        u=j/24
        for k in range(88):
            a=k*TAU/88
            flute=1+.048*math.cos(8*a+phase*2)+.025*math.cos(14*a-beat)
            r=radius*math.sin(u*math.pi/2)*flute
            x=r*math.cos(a)
            y=-tall*math.cos(u*math.pi/2)+.85*size*u**6*math.sin(8*a+beat)
            z=r*math.sin(a)*.82
            px,py,pz=project(x,y,z)
            # Illuminated meridians and a ripple that travels over the bell.
            rib=(.5+.5*math.cos(7*a+yaw+u*.48))**3
            shine=max(0,math.sin(a+.30))*math.sin(u*math.pi/2)
            wave=math.exp(-(min(abs(u-(beat/TAU%1)),1-abs(u-(beat/TAU%1)))/.19)**2)
            lum=.25+.24*shine+.27*rib+.19*wave+.07*math.cos(a*19+u*53)
            hue=(base+theme.jelly_span*(.07*math.sin(a*1.7-u*3.4+t*.49)+.04*math.sin(u*6.0-t*.61)+.04*rib))%1
            ripple=(.5+.5*math.sin(beat*1.5-u*27+a*7))**6
            ink=luminous(hue,.66-.12*rib,.72+.28*max(0,min(1,lum)),.10+.51*rib+.25*wave+.25*ripple)
            density=.15+.60*lum+.2*(.5+.5*math.cos(a*75+u*138))
            glyph=RAMP[min(len(RAMP)-1,int(density*(len(RAMP)-1)))]
            if u>.975:
                glyph="-" if abs(math.cos(a))<.8 else "|"
                ink=luminous(hue,.43,.96,.40+.40*wave)
            g.put(px,py,glyph,ink,pz+100.0)
    # Small glints released from the rim on every contraction.
    for i in range(18):
        age=(beat/TAU+i/18)%1
        a=i*2.39996
        rr=radius*(1+.75*age)
        px,py,pz=project(rr*math.cos(a),3*size*age,rr*math.sin(a)*.65)
        strength=(1-age)**2
        if strength>.15:
            g.put(px,py,"*" if strength>.65 else "+",luminous(base+.07,.40,.44+.52*strength,.35*strength),pz)
    return g.composite(background)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fps",type=float,default=12)
    p.add_argument("--width",type=int,default=180)
    p.add_argument("--height",type=int,default=100)
    p.add_argument("--seconds",type=float,default=0,help="0 loops forever")
    p.add_argument("--speed",type=float,default=1.0,help="Simulation clock multiplier")
    p.add_argument("--wallpaper",action="store_true",help="Full screen art, no overlay")
    p.add_argument("--frame",type=float,help="Print one frame and exit")
    a=p.parse_args()
    if a.frame is not None:
        print(scene(a.frame,a.width,a.height).ansi());return
    start=time.monotonic()
    sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[2J");sys.stdout.flush()
    try:
        frame=0
        while True:
            t=time.monotonic()-start
            if a.seconds and t>=a.seconds:break
            cols,rows=shutil.get_terminal_size((a.width,a.height+2))
            w=max(18,cols-1) if a.wallpaper else min(a.width,max(18,cols-1));h=max(14,rows-1) if a.wallpaper else min(a.height,max(14,rows-3))
            grid=scene(t*a.speed,w,h)
            hud="" if a.wallpaper else "\r\n\x1b[38;2;95;145;157mPELAGIA // "+f"{t%LOOP:05.2f}s   24 filaments   ctrl-c to exit"+"\x1b[0m"
            sys.stdout.write("\x1b[H"+grid.ansi()+hud+"\x1b[J");sys.stdout.flush()
            frame=max(frame+1, int((time.monotonic()-start)*max(1,a.fps))+1)
            time.sleep(max(0,start+frame/max(1,a.fps)-time.monotonic()))
    except KeyboardInterrupt: pass
    finally:sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l");sys.stdout.flush()
if __name__=="__main__":main()
