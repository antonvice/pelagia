"""Immutable material palettes, shared across live and video renderers."""
from dataclasses import dataclass
@dataclass(frozen=True)
class Theme:
    name: str
    description: str
    jelly_base: float
    jelly_shift: float
    jelly_span: float
    water: float
    rock: float
    plant: float
    fish_hues: tuple[float,...]
    accent: tuple[int,int,int]
    secondary: tuple[int,int,int]
    muted: tuple[int,int,int]
    hud: bool = True

THEMES={
 "cyberpunk":Theme("cyberpunk","Understory: emerald apparatus, ice-white life, amber telemetry",.475,.027,.68,.48,.46,.405,(.44,.12,.48,.09,.43,.50,.12,.52,.46,.40),(26,194,130),(228,169,78),(39,83,66)),
 "abyss":Theme("abyss","Midnight blue, icy cyan and violet bioluminescence",.55,.035,1.,.53,.60,.405,(.49,.10,.74,.47,.06,.56,.14,.78,.50,.60),(94,190,222),(168,149,228),(46,66,91),False),
 "amber":Theme("amber","Warm phosphor terminal, muted brass and pale fire",.115,.015,.18,.12,.11,.13,(.10,.13,.09,.14,.115,.085,.12,.10,.13,.14),(234,182,91),(246,224,179),(89,65,35)),
}
def get_theme(name: str) -> Theme:
    try:return THEMES[name]
    except KeyError:raise ValueError(f"Unknown theme {name!r}; choose {', '.join(THEMES)}") from None
