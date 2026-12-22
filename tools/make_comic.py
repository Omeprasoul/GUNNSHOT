from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np,json
ROOT=Path(__file__).resolve().parents[1]
ART=ROOT/'reference/art'; MAP=json.loads((ART/'comic_mapping.json').read_text())
W,H=500,70; S=4; FONT='/usr/share/fonts/truetype/noto/NotoSansDisplay-CondensedBlackItalic.ttf'
# The typography itself is warped into a trapezoid, not individually resized glyphs.
# Same fixed geometry and solid CMY palette for every frame; no generative re-render.
def warp(im,quad):
 src=[(0,0),(im.width,0),(im.width,im.height),(0,im.height)]
 mat=[]; val=[]
 for (x,y),(u,v) in zip(quad,src):
  mat.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]]);val.extend([u,v])
 a=np.linalg.solve(mat,val)
 return im.transform((W*S,H*S),Image.Transform.PERSPECTIVE,a,Image.Resampling.BICUBIC)
def sprite(word,color):
 im=Image.new('RGBA',(W*S,H*S));d=ImageDraw.Draw(im)
 def poly(points):d.polygon([(round(x*S),round(y*S)) for x,y in points],fill=color)
 # Two tapered lines, opening left and converging immediately before muzzle.
 poly([(75,1),(500,15),(75,5)])
 poly([(75,65),(500,19),(75,69)])
 # Strong left-to-right compression; leave clear space around text and muzzle.
 f=ImageFont.truetype(FONT,100*S);tmp=Image.new('RGBA',(1,1));dd=ImageDraw.Draw(tmp)
 txt=word+'!'; b=dd.textbbox((0,0),txt,font=f,stroke_width=5*S)
 mask=Image.new('RGBA',(b[2]-b[0]+8*S,b[3]-b[1]+8*S));md=ImageDraw.Draw(mask)
 # Solid ink edge and a restrained contrasting offset, as in approved comic refs.
 accent='#00B9D3' if color!='#00B9D3' else '#F6CC00'
 md.text((5*S-b[0],6*S-b[1]),txt,font=f,fill=accent,stroke_width=5*S,stroke_fill=accent)
 md.text((2*S-b[0],2*S-b[1]),txt,font=f,fill=color,stroke_width=4*S,stroke_fill='#191919')
 # Short words occupy a smaller width; longer ones fit without squeezing the height.
 width=min(270,max(125,len(txt)*40)); left=98; right=left+width
 top=lambda x: 7+14*(x-75)/425
 bottom=lambda x: 62-43*(x-75)/425
 q=[(left,top(left)),(right,top(right)),(right,bottom(right)),(left,bottom(left))]
 im.alpha_composite(warp(mask,[(x*S,y*S) for x,y in q]));return im.resize((W,H),Image.Resampling.LANCZOS)
def build(skin):
 index=json.loads((ROOT/'bank/index.json').read_text()); byid={r['id']:r for r in MAP['samples']}
 assert len(index)==len(byid)==79 and all(byid[r['id']]['label']==r['label'] for r in index)
 (ROOT/'src/comic_index.h').write_text('/* Generated from reference/art/comic_mapping.json; bank order. */\n#define COMIC_FRAMES 37\nstatic const uint8_t comic_base[BANK_COUNT]={'+','.join(str(byid[r['id']]['frames']['CYAN']) for r in index)+'};\n')
 frames=[Image.new('RGBA',(W,H))]
 for name in MAP['frame_names'][1:]:
  _,word,c=name.split('_');frames.append(sprite(word,MAP['colors'][c]))
 strip=Image.new('RGBA',(W,H*len(frames)))
 for i,f in enumerate(frames):strip.paste(f,(0,i*H))
 strip.save(skin/'comic.png',optimize=True)
 assert len(frames)==37
 return frames
if __name__=='__main__':
 skin=ROOT/'deploy'/'OMEPRASOUL - VST - GUNNSHOT'/'Plugin Skins';skin.mkdir(parents=True,exist_ok=True);build(skin)
