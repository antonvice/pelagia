from pelagia.aquarium import Aquarium,Fish,Food,Scene,DT
from pelagia.jellyfish import path
import math
# A controlled contest. Both fish can reach a pellet this step; only one wins.
sim=Aquarium(fish_count=2);sim.next_feed=100
for f in sim.fish:
    f.x=.50;f.y=.4;f.vx=f.vy=0;f.heading=0;f.hunger=1.
sim.food=[Food(1,.512,.40,0,0,0)]
sim.num_spawned=1
sim.step()
assert sim.num_eaten==1 and len(sim.food)==0 and sum(x.eaten for x in sim.fish)==1
assert sim.events[-1][-1]==2
# Fixed steps produce the same outcome independently of frame sampling.
a=Aquarium();b=Aquarium()
a.advance_to(300)
for i in range(1,3601):b.advance_to(i/12)
assert a.stats()==b.stats(),(a.stats(),b.stats())
assert a.num_spawned==a.num_eaten+a.missed+len(a.food)
assert sum(f.eaten for f in a.fish)==a.num_eaten
assert all(0<=f.hunger<=1 and .045<=f.x<=.955 and .085<=f.y<=.82 for f in a.fish)
assert len({f.name for f in a.fish if f.eaten})>3
assert all(f.targets>0 for f in a.fish)
# Bounce positions are continuous.
p=path(160,55);p.at(300)
for t in p.ends[:40]:assert math.dist(p.at(t-1e-5)[:2],p.at(t+1e-5)[:2])<.001
# Backward seek reconstructs deterministic simulation, not a stale frame.
s=Scene();s.at(18,160,55);s.at(3,160,55);c=Scene();c.at(3,160,55);assert s.world.stats()==c.world.stats()
print("PASS: contested food claimed once, deterministic fixed steps, accounting, hunger, bounds, seek and bounce.")
print(a.stats())
