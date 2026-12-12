"""Explicit saved preset, validated migration, atomic writes."""
import json, os, math
from pathlib import Path
VERSION = "6.0.3"
PRESET = f"settings_v{VERSION}.json"

DEFAULT=dict(offset_x=-.43,offset_y=.15,size=.40,opacity=.85,angle=0.,smoothing=.15,enabled=True,mirror=False,skin_blend=True,prop='art/King-Original.png',mesh=True,skin_tracking=True)
RANGES={'offset_x':(-.75,.75),'offset_y':(-.4,.4),'size':(.08,.65),'opacity':(0,1),'angle':(-45,45),'smoothing':(0,1)}
def normalize(raw):
    d=DEFAULT.copy()
    for k,(lo,hi) in RANGES.items():
        try:
            v=float(raw[k]); d[k]=min(hi,max(lo,v)) if math.isfinite(v) else d[k]
        except (KeyError,TypeError,ValueError,OverflowError):pass
    for k in ('enabled','mirror','skin_blend','mesh','skin_tracking'):
        if isinstance(raw.get(k),bool):d[k]=raw[k]
    if 'mesh' not in raw and isinstance(raw.get('perspective'),bool):d['mesh']=raw['perspective']
    if isinstance(raw.get('prop'),str) and raw['prop'].strip():d['prop']=raw['prop']
    if d['prop'] == 'Chess_Potter_Red_King_Scar.png':
        d['prop'] = DEFAULT['prop']
    return d

def load(base):
    previous = []
    for path in Path(base).glob('settings_v*.*.*.json'):
        parts = path.stem.removeprefix('settings_v').split('.')
        if len(parts) == 3 and all(part.isdecimal() for part in parts):
            previous.append((tuple(map(int, parts)), path.name))
    older = [name for _, name in sorted(previous, reverse=True) if name != PRESET]
    for name in (PRESET, *older, 'settings_v46.json','settings_v45.json','settings_v44.json','settings_v43.json','settings_v42.json','settings_v41.json','settings_v4.json','settings_v3.json','settings_v2.json','settings.json'):
        p=Path(base)/name
        if p.exists():
            try:
                raw=json.loads(p.read_text(encoding='utf-8-sig'))
                if isinstance(raw,dict):return normalize(raw),name
            except (OSError,ValueError):pass
    return DEFAULT.copy(),None

def save(base,d):
    path=Path(base)/PRESET; tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(normalize(d),f,indent=2); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)


def reset_one(raw,key):
    if key not in DEFAULT: raise KeyError(key)
    return {**raw,key:DEFAULT[key]}
