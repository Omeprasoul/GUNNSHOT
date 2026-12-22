import ctypes as ct
import math, json
from pathlib import Path
libpath=Path(__file__).resolve().parents[1]/'build/gunnshot-native.so'
lib=ct.CDLL(str(libpath))
class AEffect(ct.Structure):pass
HOST=ct.CFUNCTYPE(ct.c_int64,ct.POINTER(AEffect),ct.c_int32,ct.c_int32,ct.c_int64,ct.c_void_p,ct.c_float)
DISPATCH=ct.CFUNCTYPE(ct.c_int64,ct.POINTER(AEffect),ct.c_int32,ct.c_int32,ct.c_int64,ct.c_void_p,ct.c_float)
SET=ct.CFUNCTYPE(None,ct.POINTER(AEffect),ct.c_int32,ct.c_float)
GET=ct.CFUNCTYPE(ct.c_float,ct.POINTER(AEffect),ct.c_int32)
CHANNELS=ct.POINTER(ct.POINTER(ct.c_float))
PROCESS=ct.CFUNCTYPE(None,ct.POINTER(AEffect),CHANNELS,CHANNELS,ct.c_int32)
AEffect._fields_=[('magic',ct.c_int32),('dispatcher',DISPATCH),('process',PROCESS),('setParameter',SET),('getParameter',GET),('numPrograms',ct.c_int32),('numParams',ct.c_int32),('numInputs',ct.c_int32),('numOutputs',ct.c_int32),('flags',ct.c_int32),('resvd1',ct.c_int64),('resvd2',ct.c_int64),('initialDelay',ct.c_int32),('realQualities',ct.c_int32),('offQualities',ct.c_int32),('ioRatio',ct.c_float),('object',ct.c_void_p),('user',ct.c_void_p),('uniqueID',ct.c_int32),('version',ct.c_int32),('processReplacing',PROCESS),('processDoubleReplacing',ct.c_void_p),('future',ct.c_char*56)]
import numpy as np, hashlib
class Time(ct.Structure):
 _fields_=[(n,ct.c_double) for n in ('sample_position','sample_rate','nanoseconds','ppq_position','tempo','bar_start','cycle_start','cycle_end')]+[(n,ct.c_int32) for n in ('numerator','denominator','smpte_offset','smpte_rate','next_clock','flags')]
assert Time.flags.offset==84
clock=Time();clock.tempo=120;clock.sample_rate=44100;clock.numerator=4;clock.denominator=4
updates=[];request=[];useclock=True
@HOST
def host(e,op,index,value,ptr,opt):
 if op==7:
  request.append(value);return ct.addressof(clock) if useclock else 0
 if op==42:updates.append(1)
 return 0
lib.VSTPluginMain.argtypes=[HOST];lib.VSTPluginMain.restype=ct.POINTER(AEffect)
def fresh():
 e=lib.VSTPluginMain(host);assert e;assert e.contents.magic==0x56737450 and e.contents.uniqueID==0x47554e31;assert (e.contents.numInputs,e.contents.numOutputs,e.contents.numParams)==(2,2,20);return e

def get_program_name(e):
 buf=(ct.c_char*32)();assert e.contents.dispatcher(e,5,0,0,ct.addressof(buf),0)==1;return bytes(buf).split(b'\0',1)[0].decode()
def setp(e,i,v):e.contents.setParameter(e,i,v)
def getp(e,i):return e.contents.getParameter(e,i)
def close(e):assert e.contents.dispatcher(e,1,0,0,None,0)==1

def run(e,a,b=None):
 a=np.ascontiguousarray(a,dtype=np.float32);b=np.ascontiguousarray(a if b is None else b,dtype=np.float32);l=np.zeros_like(a);r=np.zeros_like(b)
 ptr=lambda x:x.ctypes.data_as(ct.POINTER(ct.c_float));ins=(ct.POINTER(ct.c_float)*2)(ptr(a),ptr(b));outs=(ct.POINTER(ct.c_float)*2)(ptr(l),ptr(r));e.contents.processReplacing(e,ins,outs,len(a));return l,r

def time_at(pos,bpm=120,flags=2|512|1024|2048|8192,numerator=4,denominator=4,sr=44100):
 clock.sample_position=pos;clock.sample_rate=sr;clock.tempo=bpm;clock.ppq_position=pos*bpm/(60*sr);clock.numerator=numerator;clock.denominator=denominator;barlen=numerator*4/denominator;clock.bar_start=math.floor(clock.ppq_position/barlen)*barlen;clock.flags=flags

# Bypass, NaN control safety, no clock safety, manual while stopped.
e=fresh();assert get_program_name(e)=='<none>'; assert e.contents.dispatcher(e,2,0,999,None,0)==1 and e.contents.dispatcher(e,3,0,0,None,0)==0; rng=np.random.default_rng(42);a=rng.uniform(-1,1,4096).astype('float32');b=-a;time_at(0,flags=0);l,r=run(e,a,b);assert np.array_equal(a,l) and np.array_equal(b,r)
setp(e,0,float('nan'));assert getp(e,0)==0;setp(e,0,2);assert getp(e,0)==1;setp(e,13,1);assert getp(e,13)==0
setp(e,4,1);l,_=run(e,np.zeros(4096));assert not np.any(l);setp(e,4,0);setp(e,3,0)
# each length trigger, full sample, no clipping, last class correct; repeat without rearming is supported.
for group in range(5):
 for repeat in range(2):
  setp(e,6+group,1);out,_=run(e,np.zeros(160000));assert np.max(np.abs(out))>.001,(group,repeat);assert np.all(np.isfinite(out));assert abs(getp(e,16)-(group+1)*.2)<1e-6;assert not np.any(out[-2000:]);assert getp(e,6+group)==0
# panic disables auto and stops wet voices immediately.
setp(e,11,1);out,_=run(e,np.zeros(1000));setp(e,12,1);out,_=run(e,np.zeros(2000));assert not np.any(out) and getp(e,4)==0
close(e);print('PASS: bit-exact stereo dry, clamp/readonly, no-clock safety, 5 manual banks x2, panic')

# Block-size invariant output under same host clock and random seed.
def render_auto(block,bpm=120,seconds=18,mode=1,num=4,den=4):
 e=fresh();setp(e,0,1);setp(e,1,.65);setp(e,2,1);setp(e,3,0);setp(e,4,1);setp(e,5,mode);parts=[];n=int(seconds*44100)
 for i in range(0,n,block):
  time_at(i,bpm,numerator=num,denominator=den);l,_=run(e,np.zeros(min(block,n-i)));parts.append(l)
 assert getp(e,13)==1;close(e);return np.concatenate(parts)
a=render_auto(256);b=render_auto(1024);assert np.any(a);delta=np.max(np.abs(a-b));assert np.array_equal(a,b),('block-size dependence',delta,np.flatnonzero(a!=b)[:10]);print('PASS: sample-exact AUTO output across 256/1024 sample blocks, 18s; peak',float(np.max(np.abs(a))))
# Full sample never crosses 4/4 bar boundary (tempo 120, 2 s bars); last frame near each boundary quiet.
# ALPHA04 intentionally permits structural AYO across bar boundaries; tested below.
for bpm,num,den in [(75,3,4),(160,7,8),(100,4,4)]:
 a=render_auto(511,bpm,12,1,num,den);assert np.any(a);assert np.max(np.abs(a))<=1
print('PASS: BAR mode, 3/4 and 7/8 signatures, 75/100/120/160 BPM')
# Clock stop, loop, partial metadata, stale PPQ, reinit. MIDI offset.
e=fresh();setp(e,0,1);setp(e,2,1);setp(e,3,0);setp(e,4,1);time_at(0);run(e,np.zeros(512));time_at(512,flags=512|1024|2048|8192);l,_=run(e,np.zeros(512));assert not np.any(l)
time_at(0,flags=2|512|1024);run(e,np.zeros(512));assert getp(e,13)==.5
run(e,np.zeros(512));assert getp(e,13)==0
# Resume moving; fallback must not claim host bar lock.
time_at(512,flags=2|512|1024);run(e,np.zeros(512));assert getp(e,13)==.5
useclock=False;l,_=run(e,np.zeros(512));assert not np.any(l) and getp(e,13)==0;useclock=True
setp(e,4,0);setp(e,12,1);run(e,np.zeros(16))
class Midi(ct.Structure):_fields_=[(n,ct.c_int32) for n in ('type','byteSize','deltaFrames','flags','noteLength','noteOffset')]+[('midiData',ct.c_ubyte*4),('detune',ct.c_byte),('noteOffVelocity',ct.c_byte),('reserved1',ct.c_byte),('reserved2',ct.c_byte)]
class Events(ct.Structure):_fields_=[('count',ct.c_int32),('reserved',ct.c_int64),('events',ct.c_void_p*2)]
m=Midi();m.type=1;m.byteSize=32;m.deltaFrames=1000;m.midiData[:]=[0x90,36,127,0];ev=Events();ev.count=1;ev.events[0]=ct.addressof(m);assert e.contents.dispatcher(e,25,0,0,ct.addressof(ev),0)==1;l,_=run(e,np.zeros(44100));assert not np.any(l[:1000]) and np.any(l[1000:]);assert abs(getp(e,16)-.2)<1e-6
close(e);print('PASS: stop/lost/stale/partial clock, MIDI note 36 at offset 1000')
# Tempo-only host with advancing sample counter: estimated bar; stalled counter: fail closed.
e=fresh();setp(e,4,1);setp(e,0,1);setp(e,3,0);time_at(0,flags=2|1024);run(e,np.zeros(512));assert getp(e,13)==0
time_at(512,flags=2|1024);run(e,np.zeros(512));assert getp(e,13)==.5
run(e,np.zeros(512));assert getp(e,13)==0
close(e);print('PASS: tempo + advancing sample counter fallback; stalled counter disables clock')
# Instance capacity and reuse.
es=[fresh() for _ in range(4)];assert not lib.VSTPluginMain(host);setp(es[0],0,0);assert getp(es[1],0)==.5
for e in es:close(e)
e=fresh();assert getp(e,0)==.5 and getp(e,4)==0;close(e)
assert updates and all(v==512|1024|2048|8192 for v in request);print('PASS: four isolated instances, release/reopen, host request flags, display refresh')
# Bank integrity and TUI schema, filmstrip dimensions, handle bounds.
from PIL import Image
root=Path(__file__).resolve().parents[1];index=json.loads((root/'bank/index.json').read_text());data=(root/'bank/pcm.bin').read_bytes();assert len(index)==79;assert len(data)==sum(r['frames']*4 for r in index);group_counts=[sum(1 for r in index if r['group']==g) for g in range(5)];assert group_counts==[26,30,13,5,5]
for r in index:assert hashlib.sha256(data[4*r['offset']:4*(r['offset']+r['frames'])]).hexdigest()==r['sha256']
skin=root/'deploy'/'OMEPRASOUL - VST - GUNNSHOT'/'Plugin Skins';ui=json.loads((skin/'TUI.json').read_text());cs=ui['pageData']['tabs'][0]['componentDefinition']['componentsData'];assert len(cs)==24
for c in cs:
 d=c['componentData']['data'];x,y,w,h=map(int,c['bounds']['bounds'].split());assert 0<=x<x+w<=1280 and 0<=y<y+h<=620
 if 'handleName' in d:assert 0<=int(d['handleName'].split()[-1])<20
 if 'image' in d:
  with Image.open(skin/d['image']) as im:assert im.size==(w,h*d.get('numFrames',1))
 if 'onImage' in d:assert (skin/d['onImage']).is_file() and (skin/d['offImage']).is_file()
q=json.loads((skin/'Q-Links.json').read_text());assert {k:v for k,v in q['Program Mode Q-Links'].items() if v!=-1}=={'Q-Link 13':0,'Q-Link 9':1,'Q-Link 5':2,'Q-Link 1':3,'Q-Link 14':17}
print('PASS: 79 bank SHA256, 24 skin components, filmstrip dimensions, five Q-Link bindings')
# Additional edge conditions: arbitrary BPM, non-power-of-two block and BEAT mode.
a=render_auto(511,93,12,0);b=render_auto(1024,93,12,0);assert np.any(a) and np.array_equal(a,b);print('PASS: BEAT mode 93 BPM, identical 511/1024-frame rendering')
# Sample rate changes affect sample duration, not pitch (linear interpolator).
e=fresh();setp(e,3,0);time_at(0,flags=0);assert e.contents.dispatcher(e,10,0,0,None,48000)==1;setp(e,6,1);out,_=run(e,np.zeros(48000));assert np.any(out[:36000]) and not np.any(out[36000:]);close(e)
# Feedforward echo, no dry modification in absence of wet.
e=fresh();setp(e,3,0);setp(e,6,1);dry,_=run(e,np.zeros(48000));close(e);e=fresh();setp(e,3,1);setp(e,6,1);wet,_=run(e,np.zeros(48000));close(e);delay=int(44100*7.5/120+.5);expected=dry.copy();expected[delay:]+=dry[:-delay]*np.float32(.55);expected[2*delay:]+=dry[:-2*delay]*np.float32(.0825);assert np.allclose(wet,expected,atol=2e-7);print('PASS: 48 kHz resampling, DRIP 1/32 two taps at fallback 120 BPM')
# Seeking/looping cuts automatic voices and permits new scheduling at new PPQ.
e=fresh();setp(e,4,1);setp(e,0,1);setp(e,2,1);setp(e,3,0)
for i in range(0,88200,512):time_at(i);run(e,np.zeros(min(512,88200-i)))
time_at(0);run(e,np.zeros(512));assert getp(e,13)==1 and getp(e,15)==0;close(e);print('PASS: 2-second transport loop / phase reset')
# ALPHA03: wet-only master level, including already-buffered DRIP tails.
def manual_render(bpm,sr,drip,volume,n=None,with_tempo=True):
 e=fresh();assert getp(e,17)==.25;assert e.contents.dispatcher(e,26,17,0,None,0)==1
 e.contents.dispatcher(e,10,0,0,None,sr);setp(e,3,drip);setp(e,17,volume*.25);time_at(0,bpm,flags=1024 if with_tempo else 0,sr=sr);setp(e,6,1)
 out,_=run(e,np.zeros(n or int(sr*2)));close(e);return out
for bpm,sr in [(90,44100),(120,44100),(93,48000),(20,192000),(400,8000)]:
 dry=manual_render(bpm,sr,0,1);wet=manual_render(bpm,sr,1,1);d=int(sr*7.5/bpm+.5);exp=dry.copy();exp[d:]+=dry[:-d]*np.float32(.55);exp[2*d:]+=dry[:-2*d]*np.float32(.0825)
 assert np.allclose(wet,exp,atol=2e-7),(bpm,sr,np.max(np.abs(wet-exp)))
 assert np.allclose(manual_render(bpm,sr,1,.5),wet*.5,atol=2e-7)
 assert not np.any(manual_render(bpm,sr,1,0))
 print('PASS: two 1/32 taps, 15% relative repeat, wet volume 0/50/100:',bpm,'BPM',sr,'Hz',d,'frames')
# While samples and echo are already playing, zero volume preserves stereo dry exactly.
e=fresh();time_at(0,90,flags=1024);setp(e,3,1);setp(e,6,1);wet,_=run(e,np.zeros(5000));assert np.any(wet);setp(e,17,0);a=rng.uniform(-1,1,4000).astype('float32');b=-a;l,r=run(e,a,b);assert np.array_equal(a,l) and np.array_equal(b,r)
setp(e,17,float('nan'));assert getp(e,17)==0;setp(e,17,2);assert getp(e,17)==1;setp(e,12,1);l,r=run(e,a,b);assert np.array_equal(a,l) and np.array_equal(b,r);close(e)
print('PASS: live wet mute, bit-exact stereo dry, clamp and PANIC clears both taps')
# Delay retains most recent valid tempo if the host stops reporting tempo.
e=fresh();setp(e,3,1);time_at(0,90,flags=1024);run(e,np.zeros(32));time_at(0,120,flags=0);setp(e,6,1);actual,_=run(e,np.zeros(88200));close(e);assert np.array_equal(actual,manual_render(90,44100,1,1));print('PASS: last valid delay tempo retained with missing host clock')
# ALPHA04: identify the actual PCM around each predicted YO boundary.
# Alignment precision here measures the generated marker, not linguistic truth.
assert sum(bool(r['yo_offset_frames']) for r in index)==25
assert sum('ayo' in r['label'].lower() for r in index)==36
pcm=np.frombuffer(data,dtype='<i4')
def matched_ayo(audio,target):
 matches=[]
 for r in index:
  yo=r['yo_offset_frames']
  if not yo:continue
  # compare several hundred ms of real PCM starting 20 ms before estimated YO
  lo=max(44,yo-882);hi=min(r['frames']-88,yo+4410)
  start=target-yo+lo;end=target-yo+hi
  if start<0 or end>len(audio) or hi<=lo:continue
  expected=pcm[r['offset']+lo:r['offset']+hi].astype(np.float32)*np.float32(1/8388608)*np.float32(.58)
  if np.max(np.abs(expected))>.001 and np.allclose(audio[start:end],expected,atol=2e-7,rtol=0):matches.append(r['id'])
 return matches

def structural(chaos,loop=False,cycle=False,block=511,bpm=120):
 e=fresh();setp(e,0,1);setp(e,1,.5);setp(e,2,chaos);setp(e,3,0);setp(e,4,1)
 bar=round(44100*240/bpm);loopframes=4*bar;total=9*bar;out=[];i=0
 while i<total:
  pos=i%loopframes if loop else i;n=min(block,total-i,loopframes-pos if loop else total-i)
  flags=2|512|1024|2048|8192
  if cycle:flags|=4|4096
  time_at(pos,bpm,flags=flags);clock.cycle_start=0;clock.cycle_end=16
  a,_=run(e,np.zeros(n));out.append(a);i+=n
 close(e);return np.concatenate(out),bar
for chaos,expected in [(0,[4,8]),(1,list(range(1,9)))]:
 a,bar=structural(chaos);found={k:matched_ayo(a,k*bar) for k in range(1,9)}
 print('STRUCTURAL',chaos,found);assert [k for k,v in found.items() if v]==expected,(chaos,found)
 b,_=structural(chaos,block=1024);assert np.array_equal(a,b)
 print('PASS: structural AYO, CHAOS',chaos,'phrase/downbeat marker, block invariance')
for cycle in (False,True):
 a,bar=structural(0,loop=True,cycle=cycle);assert matched_ayo(a,4*bar) and matched_ayo(a,8*bar)
 print('PASS: AYO tail crosses 4-bar loop, cycle metadata',cycle)
# Gain: compare without clipping at low wet level; at full output bounded, no dry-only amplification.
a=manual_render(90,44100,0,1);b=manual_render(90,44100,0,4);assert np.allclose(b,np.clip(a*4,-1,1),atol=3e-7);assert np.max(np.abs(b))>np.max(np.abs(a))*1.5
assert not np.any(manual_render(90,44100,1,0));print('PASS: 400% gain, exact 4x before clipping, wet-only mute')
import xml.etree.ElementTree as ET
version=ET.parse(skin.parent/'version.xml').getroot();assert version.findtext('version')=='0.6.0.0' and version.findtext('uiversion')=='0.1.0.0'
print('PASS: version.xml compatibility preserved')
# Noninteger bar duration: compare actual waveform around the scheduled sample.
a,_=structural(1,bpm=93,block=511); b,_=structural(1,bpm=93,block=1024)
# structural() uses rounded total length only; the host clock is continuous.
assert np.array_equal(a,b)
for k in range(1,9):
 target=math.ceil(k*44100*240/93-1e-6)
 assert matched_ayo(a,target),(k,target)
print('PASS: noninteger 93 BPM, estimated YO marker on exact quantized downbeat')
# ALPHA06: compare OFF to original ALPHA05 native build, using exact same host clock.
# Build baseline native with: (cd ../gs05_baseline && clang -std=c11 -O2 -fPIC -shared -fvisibility=hidden -ffreestanding -fno-stack-protector -fno-math-errno -fno-builtin -Wl,-z,defs -o /tmp/gunnshot-alpha04.so src/gunnshot.c src/bank.S)
import os
baseline_path=os.environ.get('GUNNSHOT_BASELINE_NATIVE')
if baseline_path:
 new_lib=lib; old_lib=ct.CDLL(baseline_path);old_lib.VSTPluginMain.argtypes=[HOST];old_lib.VSTPluginMain.restype=ct.POINTER(AEffect)
 def audio_compare(L,bpm,chaos,mode):
  e=L.VSTPluginMain(host);assert e
  for k,v in [(0,1),(1,.65),(2,chaos),(3,.15),(4,1),(5,mode)]:setp(e,k,v)
  parts=[]; total=44100*20
  for i in range(0,total,511):
   time_at(i,bpm);x=np.full(min(511,total-i),.03,dtype=np.float32);a,b=run(e,x,-x);parts.append(np.stack([a,b]))
  close(e);return np.concatenate(parts,axis=1)
 for bpm,c,mode in [(93,0,1),(120,1,1),(79,.5,0)]:
  assert np.array_equal(audio_compare(new_lib,bpm,c,mode),audio_compare(old_lib,bpm,c,mode)),(bpm,c,mode)
 print('PASS: ALPHA05 vs ALPHA06 OFF bit-identical stereo PCM, 60s total (93/120/79 BPM; BAR/BEAT; varying CHAOS)')
else:print('SKIP: baseline native not supplied')
# Validate all mapping entries, frame zero transparency and three colors per actual sample.
mp=json.loads((root/'reference/art/comic_mapping.json').read_text()); byid={r['id']:r for r in mp['samples']}; assert len(byid)==79 and all(byid[r['id']]['label']==r['label'] for r in index)
strip=Image.open(skin/'comic.png').convert('RGBA');assert strip.size==(500,70*37) and not strip.crop((0,0,500,70)).getbbox()
assert all(strip.crop((0,j*70,500,(j+1)*70)).getbbox() for j in range(1,37))
assert {v for r in byid.values() for v in r['frames'].values()}==set(range(1,37))
# Identify selected samples by actual PCM, not visual frame or guessed labels.
# The first 512 samples (after attack) suffice to distinguish this corpus.
prefixes={r['id']:pcm[r['offset']+88:r['offset']+512].astype(np.float32)*np.float32(1/8388608)*np.float32(.62) for r in index}
e=fresh();time_at(0,flags=0);setp(e,3,0);setp(e,17,.25);assert getp(e,18)==0
setp(e,18,1);assert getp(e,18)==0 and not e.contents.dispatcher(e,26,18,0,None,0)
seen_ids=set();seen_colors=set();seen_words=set();prev_frames=[]
for j in range(1000):
 setp(e,6+j%5,1);a,_=run(e,np.zeros(512));matches=[k for k,p in prefixes.items() if np.allclose(a[88:512],p,atol=2e-7,rtol=0)];assert len(matches)==1,matches
 ident=matches[0];frame=round(getp(e,18)*36); assert frame in byid[ident]['frames'].values(),(ident,frame)
 seen_ids.add(ident);seen_words.add(byid[ident]['sprite']);seen_colors.add(next(k for k,v in byid[ident]['frames'].items() if v==frame));prev_frames.append(frame)
 run(e,np.zeros(1024));assert round(getp(e,18)*36)==frame
 setp(e,12,1);run(e,np.zeros(16));assert getp(e,18)==0
assert len(seen_colors)==3 and len(seen_words)==12 and len(seen_ids)==79,(len(seen_ids),seen_words,seen_colors)
setp(e,11,1);run(e,np.zeros(512));assert getp(e,18)>0;run(e,np.zeros(10000));assert getp(e,18)==0
close(e);e=fresh();assert getp(e,18)==0;close(e)
print('PASS: 1000 manual events matched against actual PCM; %d/79 distinct samples, all 12 words and 3 colors; read-only, 220ms expiry, PANIC and reopen' %len(seen_ids))
# Automatic and MIDI paths share fire_index. Test actual auto onset frame and MIDI offset.
e=fresh();setp(e,0,1);setp(e,2,1);setp(e,4,1);frames_seen=set()
for i in range(0,44100*10,256):
 time_at(i);run(e,np.zeros(256));f=round(getp(e,18)*36)
 if f:frames_seen.add(f)
assert len(frames_seen)>3;close(e)
e=fresh();time_at(0,flags=0);m.deltaFrames=100;m.midiData[:]=[0x90,36,127,0];assert e.contents.dispatcher(e,25,0,0,ct.addressof(ev),0)==1;run(e,np.zeros(512));assert getp(e,18)>0;close(e)
print('PASS: AUTO visual events and MIDI visual events')

# ALPHA06: verify pure AYO eligibility against actual PCM (not the displayed word).
import re, collections
eligible={r['id'] for r in index if re.fullmatch(r'ayo(?:\s+soft|(?:\s+ayo)+)?',r['label'].strip(),re.I)}
assert len(eligible)==29 and collections.Counter(r['group'] for r in index if r['id'] in eligible)=={0:9,1:16,2:2,3:1,4:1}
assert all(byid[i]['sprite']=='AYO' for i in eligible)
def identify(a,gain):
 matches=[]
 for r in index:
  ref=pcm[r['offset']+88:r['offset']+512].astype(np.float32)*np.float32(1/8388608)*np.float32(gain)
  if np.allclose(a[88:512],ref,atol=2e-7,rtol=0):matches.append(r['id'])
 assert len(matches)==1,matches
 return matches[0]
e=fresh();time_at(0,flags=0);setp(e,3,0);assert getp(e,19)==0 and e.contents.dispatcher(e,26,19,0,None,0)
setp(e,19,1);assert getp(e,19)==1
mode_seen=set()
for j in range(600):
 group=j%6;setp(e,6+group,1);a,_=run(e,np.zeros(512));ident=identify(a,.62);assert ident in eligible
 assert group==5 or next(r['group'] for r in index if r['id']==ident)==group
 assert round(getp(e,18)*36) in byid[ident]['frames'].values();mode_seen.add(ident)
 setp(e,12,1);run(e,np.zeros(16));assert getp(e,19)==1
assert mode_seen==eligible,(eligible-mode_seen)
# MIDI note ranges and random MIDI, all filtered using the same mode.
for note in [36,37,38,39,40,41]*10:
 m.deltaFrames=31;m.midiData[:]=[0x90,note,127,0];assert e.contents.dispatcher(e,25,0,0,ct.addressof(ev),0)==1
 a,_=run(e,np.zeros(543));assert not np.any(a[:31]);ident=identify(a[31:],.7);assert ident in eligible
 assert note==41 or next(r['group'] for r in index if r['id']==ident)==note-36
 setp(e,12,1);run(e,np.zeros(16))
setp(e,19,0);assert getp(e,19)==0
seen_off=set()
for j in range(100):
 setp(e,11,1);a,_=run(e,np.zeros(512));seen_off.add(identify(a,.62));setp(e,12,1);run(e,np.zeros(16))
assert seen_off-eligible
close(e);e=fresh();assert getp(e,19)==0;close(e)
print('PASS: AYO MODE manual banks/random 600 events, all 29 eligible samples by PCM; MIDI 60 events; PANIC retains mode, OFF restores non-AYO, reopen defaults OFF')
# Test AUTO in both modes. Actual rendered audio must be a concatenation of only
# eligible PCM voices at gain .58, with no delay and no overlaps. Identify every
# onset using the first nonzero frame and the subsequent 424-frame PCM prefix.
by_sample={r['id']:r for r in index}
first_nonzero={}
for r in index:
 arr=pcm[r['offset']:r['offset']+r['frames']];first_nonzero[r['id']]=int(np.flatnonzero(arr[1:])[0])+1

def inspect_auto(a):
 ids=[];cursor=0
 while cursor<len(a):
  nz=np.flatnonzero(a[cursor:]);
  if not len(nz):break
  onset=cursor+int(nz[0]);matches=[]
  for ident,r in by_sample.items():
   start=onset-first_nonzero[ident];end=start+512
   if start<cursor or end>len(a):continue
   ref=pcm[r['offset']+88:r['offset']+512].astype(np.float32)*np.float32(1/8388608)*np.float32(.58)
   if np.allclose(a[start+88:end],ref,atol=2e-7,rtol=0):matches.append((ident,start))
  if not matches and onset>len(a)-512:break
  assert len(matches)==1,(onset,matches)
  ident,start=matches[0];assert ident in eligible,(ident,by_sample[ident]['label']);ids.append(ident);cursor=start+by_sample[ident]['frames']
 return ids

def render_mode(chaos,mode,block=511,bpm=120,seconds=36):
 e=fresh();setp(e,19,1);setp(e,0,1);setp(e,1,.6);setp(e,2,chaos);setp(e,3,0);setp(e,4,1);setp(e,5,mode);parts=[];n=int(seconds*44100)
 for i in range(0,n,block):
  time_at(i,bpm);a,_=run(e,np.zeros(min(block,n-i)));parts.append(a)
  f=round(getp(e,18)*36);assert not f or f in byid[next(iter(eligible))]['frames'].values()
 close(e);return np.concatenate(parts)
for chaos,mode in [(0,1),(1,1),(.5,0)]:
 a=render_mode(chaos,mode);b=render_mode(chaos,mode,1024);assert np.array_equal(a,b);ids=inspect_auto(a);assert len(ids)>2
 if chaos==0:
  assert all(matched_ayo(a,k*88200) for k in (4,8,12,16))
 print('PASS: AYO MODE AUTO chaos=%s mode=%s: %d PCM-identified AYO events only; block-size invariant'%(chaos,mode,len(ids)))
# Verify old components unchanged and only the independent two-state toggle added.
assert cs[-2]['componentData']['name']=='ayo_mode' and cs[-1]['componentData']['name']=='ayo_mode_touch'
assert cs[-2]['componentData']['data']['numFrames']==2 and cs[-2]['componentData']['data']['handleName']=='Parameter 19'
print('PASS: AYO MODE toggle parameter 19, two frames; parameter indices 0-18 untouched')
