"""Draws the bunny animation strips.

    python3 -m pip install pillow numpy
    python3 art/build.py [output folder]     # default: ui/bunny
"""
import sys
from pathlib import Path

sys.dont_write_bytecode=True
from rig import H,W,Image,np,source  # noqa: E402
import loops  # noqa: E402

LOOPS=dict(chill=loops.chill,groove=loops.groove,bouncy=loops.bouncy,headbang=loops.headbang)

def main():
    out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent.parent/'ui'/'bunny'
    out.mkdir(parents=True,exist_ok=True)
    idle=source('idle.png'); idle.save(out/'idle.png',optimize=True)      # idle is a finished drawing
    meta={'idle':(idle.width//W,4,4)}
    for name,loop in LOOPS.items():
        frames,beats,beat_frame=loop(); meta[name]=(len(frames),beats,beat_frame)
        Image.fromarray(np.concatenate(frames,1)).save(out/f'{name}.png',optimize=True)
    lines=''.join(f"    {n}: {{ file: 'bunny/{n}.png', frames: {a}, beats: {b}, beatFrame: {c} }},\n" for n,(a,b,c) in meta.items())
    (out/'sprites.js').write_text(f'const SPRITES = {{\n  frameWidth: {W},\n  frameHeight: {H},\n  seatY: 117,\n  loops: {{\n{lines}  }},\n}};\n')

if __name__=='__main__': main()
