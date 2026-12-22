#!/usr/bin/env python3
from pathlib import Path
import math,json,random
import make_ayo_mode
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]; PKG=ROOT/'deploy'/'OMEPRASOUL - VST - GUNNSHOT'; SKIN=PKG/'Plugin Skins'; SKIN.mkdir(parents=True,exist_ok=True)
W,H=1280,620
BG='#faf6f2'; INK='#191919'; CREAM='#faf6f2'; GOLD='#f6cc00'; MUTE='#706b66'; RED='#d82b39'; PAL=['#00b9d3','#e6008a','#141414','#00b9d3','#e8b900']
SERIF='/usr/share/fonts/opentype/inter/InterDisplay-Black.otf'; SANS='/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'; MONO='/usr/share/fonts/opentype/inter/Inter-Regular.otf'
def font(n,style=SANS):return ImageFont.truetype(style,n)
def label(d,xy,s,n,col=CREAM,style=SANS,anchor='lt'):d.text(xy,s,font=font(n,style),fill=col,anchor=anchor)
def png(name,img):img.save(SKIN/name,optimize=True)
def image(name,w,h,drawfunc):
 im=Image.new('RGBA',(w,h),(0,0,0,0));drawfunc(ImageDraw.Draw(im));png(name,im);return im
def film(name,w,h,n,fn):
 strip=Image.new('RGBA',(w,h*n));frames=[]
 for i in range(n):
  im=Image.new('RGBA',(164,151) if name.startswith('knob') else (w,h));fn(ImageDraw.Draw(im),i);
  if im.size!=(w,h):im=im.resize((w,h),Image.Resampling.LANCZOS)
  strip.paste(im,(0,h*i));frames.append(im)
 png(name,strip);return frames
components=[];preview=[]
def entry(name,kind,data,b,focus=False):
 components.append(dict(version=2,componentData=dict(version=1,name=name,type=kind,data=data),**{'handle remapping':dict(version=1,map=[])},bounds=dict(version=1,acceptsHWFocus='Yes' if focus else 'No',showWhenDataModelInvalid='Show',whenVisible='Always',boundsType='Absolute',bounds=' '.join(map(str,b)))))
def regular(name,asset,b):entry(name,'Image',dict(version=2,imageType='Regular',colour='0',image=asset),b)
def dynamic(name,b,param,frames,fn,default):
 asset=name+'.png'; fs=film(asset,b[2],b[3],frames,fn);entry(name,'Image',dict(version=2,imageType='FilmStrip',colour='0',image=asset,numFrames=frames,handleName=f'Parameter {param}'),b);preview.append((fs[default],b[:2]));return fs
def target(name,b,p):entry(name,'Button',dict(version=2,onImage='transparent.png',offImage='transparent.png',buttonId=1,numButtonsInGroup=1,handleName=f'Parameter {p}',gestureBehaviour='Instant'),b,True)
# Editorial layout. The approved artwork is read only; compositing does not alter its source.
from make_comic import build as build_comic, MAP as COMIC_MAP
art_layer=Image.open(ROOT/'reference/art/approved_background.png').convert('RGBA')
assert art_layer.size==(W,H)
static=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(static)
# Short rule avoids bisecting the illustration.
d.line((35,121,450,121),fill=INK,width=2)
for j,name in enumerate(['DENSITY','LENGTH','CHAOS','DRIP','VOLUME']):
 x=35+j*146
 # Flat compact backing only for control labels that overlap artwork.
 if j>=2:
  tw=d.textlength(name,font=font(19)); d.rectangle((x+66-tw/2-5,195,x+66+tw/2+5,219),fill=BG)
  d.rectangle((x+48,367,x+84,388),fill=BG)
 label(d,(x+66,199),name,19,INK,SANS,'mt')
 label(d,(x+66,371),f'Q{j+1}',13,MUTE,MONO,'mt')
counts=[0]*5
for r in json.loads((ROOT/'bank'/'index.json').read_text()): counts[r['group']]+=1
# The manual bank is a single consistent row of touch targets.
d.line((35,393,1245,393),fill=INK,width=2)
label(d,(35,403),'MANUAL',14,MUTE,SANS)
label(d,(1244,403),f'{sum(counts)} SAMPLES',14,MUTE,MONO,'rt')
for j,(title,count,rnglabel) in enumerate(zip(['XS','S','M','L','XL'],counts,['< .75s','.75–1.25s','1.25–1.75s','1.75–2.50s','≥ 2.50s'])):
 x=35+j*184;w=169;y=429;h=111
 d.rectangle((x,y,x+w,y+h),outline=INK,width=2)
 d.rectangle((x+1,y+1,x+w-1,y+5),fill=PAL[j])
 label(d,(x+12,y+15),title,39,INK,SERIF)
 label(d,(x+w-12,y+20),str(count),22,INK,MONO,'rt')
 label(d,(x+12,y+80),rnglabel,13,MUTE,MONO)
for x,y,w,h,txt,col in [(970,429,273,48,'RANDOM FIRE',INK),(970,489,273,51,'PANIC / STOP',RED)]:
 d.rectangle((x,y,x+w,y+h),fill=col)
 label(d,(x+w/2,y+h/2),txt,19,CREAM,SANS,'mm')
label(d,(36,562),'SYNC',14,MUTE,SANS);label(d,(327,562),'BAR PHASE',14,MUTE,SANS);label(d,(790,562),'LAST LENGTH',14,MUTE,SANS)
im=Image.alpha_composite(art_layer,static);png('background.png',im);regular('ARTWORK','background.png',[0,0,W,H]);png('transparent.png',Image.new('RGBA',(2,2)))
comic_frames=build_comic(SKIN)
entry('comic','Image',dict(version=2,imageType='FilmStrip',colour='0',image='comic.png',numFrames=37,handleName='Parameter 18'),COMIC_MAP['bounds'])
# graphical controls, not stock sliders. 21 steps; physical Q-links maintain continuous values.
for j in range(5):
 def knob(d,i,j=j):
  cx,cy=82,76;v=i/20;col=['#00b9d3','#e6008a','#171717','#00b9d3','#e8b900'][j]
  d.arc((cx-67,cy-67,cx+67,cy+67),135,405,fill='#d8d2cd',width=5)
  if i: d.arc((cx-67,cy-67,cx+67,cy+67),135,135+270*v,fill=col,width=5)
  d.ellipse((cx-52,cy-52,cx+52,cy+52),fill=INK)
  a=math.radians(135+270*v)
  d.line((cx+37*math.cos(a),cy+37*math.sin(a),cx+46*math.cos(a),cy+46*math.sin(a)),fill=CREAM,width=4)
  label(d,(cx,cy),f'{round(v*(400 if j==4 else 100)):02d}',26,CREAM,MONO,'mm')
 dynamic('knob'+str(j),[35+j*146,231,132,122], [0,1,2,3,17][j],21,knob,[10,10,4,3,5][j])
# click targets and toggles. Filmstrip UI validated in RE:CUE code; visual not native boxes.
def toggle(d,i,title,on,off):
 w,h=190,42;col=INK if i else '#b6b0a9'
 d.rectangle((1,1,w-2,h-2),fill=INK if i else BG,outline=col,width=2)
 d.ellipse((12,14,26,28),fill=GOLD if i else '#a9a39d')
 label(d,(38,21),on if i else off,15,CREAM if i else INK,SANS,'lm')
dynamic('auto',[794,334,190,42],4,2,lambda d,i:toggle(d,i,'AUTO','AUTO ON','AUTO OFF'),0);target('auto_touch',[794,334,190,42],4)
dynamic('bar',[1033,334,190,42],5,2,lambda d,i:toggle(d,i,'SYNC','BAR SYNC','BEAT SYNC'),1);target('bar_touch',[1033,334,190,42],5)
# animated status halo (transparent), separate from artwork and controls
def flash(d,i):
 d.ellipse((10,10,30,30),fill='#e6008a' if i else '#d8d2cd')
dynamic('active',[988,334,40,40],14,2,flash,0)
for j in range(5):target('manual'+str(j),[35+j*184,429,170,112],6+j)
target('random_touch',[970,429,274,49],11);target('panic_touch',[970,489,274,52],12)
def clock(d,i):
 col=[RED,'#956f00','#007e82'][i];d.ellipse((0,5,16,21),fill=col);label(d,(26,13),['NO CLOCK','EST. BAR LOCK','HOST BAR LOCK'][i],14,col,MONO,'lm')
dynamic('clock',[108,555,206,27],13,3,clock,0)
def phase(d,i):
 for j in range(16):
  col=INK if j==i else '#a49d95' if j<i else '#ddd7d1';d.rounded_rectangle((j*18,3,j*18+14,22),radius=2,fill=col)
dynamic('phase',[448,555,288,26],15,16,phase,0)
def last(d,i):label(d,(1,13),['—','XS','S','M','L','XL'][i],19,([MUTE]+[INK]*5)[i],MONO,'lm')
dynamic('last',[931,555,70,26],16,6,last,0)
# Build using known JSON structure
ref=ROOT/'reference'/'templates'
tui=json.loads((ref/'TUI.json').read_text());tab=tui['pageData']['tabs'][0];tab['tabName']='GUNNSHOT';tab['componentDefinition']['ignoreMousePresses']=False;tab['componentDefinition']['componentsData']=components
(SKIN/'TUI.json').write_text(json.dumps(tui,indent=2)+'\n')
q=json.loads((ref/'Q-Links.json').read_text());mapping={f'Q-Link {i}':-1 for i in range(1,17)};mapping.update({'Q-Link 13':0,'Q-Link 9':1,'Q-Link 5':2,'Q-Link 1':3,'Q-Link 14':17});q['Screen Mode Q-Links']['map'][0]['Q-Links']=mapping;q['Program Mode Q-Links']=mapping;(SKIN/'Q-Links.json').write_text(json.dumps(q,indent=2)+'\n')
meta=dict(name='GUNNSHOT',manufacturer='OMEPRASOUL',version='0.6.0',format='vst2',kind='effect',uid='GUN1',numInputs=2,numOutputs=2,category='Effect',file32='VST/gunnshot-arm32.so',file64='VST/gunnshot-arm64.so',description='Private probabilistic adlib sampler, tempo-aware stereo effect',license='Private experiment; user-provided audio, not for redistribution');(PKG/'plugin.json').write_text(json.dumps(meta,indent=2)+'\n');(PKG/'version.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n<plugincontent version="1.0">\n <version>0.6.0.0</version>\n <uiversion>0.1.0.0</uiversion>\n</plugincontent>\n')
# Composite actual assets at defaults, for visual acceptance.
controls=static.copy()
for layer,pos in preview:controls.alpha_composite(layer,pos)
assert controls.tobytes()==Image.open(ROOT/'reference/art/approved_controls.png').convert('RGBA').tobytes(), 'Control layer drift'
# AYO MODE uses the existing 2-frame toggle mechanism, in the unused bottom-right region.
def ayo_toggle(d,i):
 toggle(d,i,'AYO MODE','AYO MODE ON','AYO MODE OFF')
ayo_bounds=[1033,550,190,42]
ayo_frames=dynamic('ayo_mode',ayo_bounds,19,2,ayo_toggle,0)
target('ayo_mode_touch',ayo_bounds,19)
controls.alpha_composite(ayo_frames[0],tuple(ayo_bounds[:2]))
# TUI serialization above predates the new independent components: rewrite it with both.
(SKIN/'TUI.json').write_text(json.dumps(tui,indent=2)+'\n')
controls.save(ROOT/'controls_review.png')
pre=Image.alpha_composite(art_layer,controls)
pre.save(ROOT/'merge_review.png')
pre.convert('RGB').save(ROOT/'reference'/'skin_preview.png')
active_preview=pre.copy();active_preview.alpha_composite(ayo_frames[1],tuple(ayo_bounds[:2]));active_preview.save(ROOT/'reference'/'ayo_mode_on.png')
for word,color in [('AYO','MAGENTA'),('BOOM','CYAN'),('BRRRR','YELLOW')]:
 idx=next(i for i,n in enumerate(COMIC_MAP['frame_names']) if n.endswith('_'+word+'_'+color)); out=art_layer.copy();out.alpha_composite(comic_frames[idx],tuple(COMIC_MAP['bounds'][:2]));out.alpha_composite(controls);out.save(ROOT/'reference'/('comic_'+word+'.png'))
for f in comic_frames:
 layer=Image.new('RGBA',(W,H));layer.alpha_composite(f,tuple(COMIC_MAP['bounds'][:2]));assert not __import__('PIL.ImageChops',fromlist=['multiply']).multiply(layer.getchannel('A'),controls.getchannel('A')).getbbox()
print('SKIN',len(components),'components',len(list(SKIN.glob('*.png'))),'assets')
