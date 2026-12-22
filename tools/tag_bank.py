#!/usr/bin/env python3
"""Match hand-labelled WAVs to original export by SHA256; preserve approved PCM.
Offsets estimated offline by two-token forced alignment; reviewable metadata.
Requires system PocketSphinx 0.8, numpy, scipy, soundfile (only for tag generation).
"""
import ctypes as c, numpy as np, soundfile as sf, zipfile, io, re, scipy.signal as sig, hashlib,json,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
P=c.CDLL('libpocketsphinx.so.3'); S=c.CDLL('libsphinxbase.so.3'); ptr=c.c_void_p; st=c.c_char_p; i=c.c_int
for lib,n,ret,args in [(P,'ps_args',ptr,[]),(S,'cmd_ln_parse_r',ptr,[ptr,ptr,i,c.POINTER(st),i]),(P,'ps_init',ptr,[ptr]),(P,'ps_start_utt',i,[ptr]),(P,'ps_process_raw',i,[ptr,ptr,c.c_size_t,i,i]),(P,'ps_end_utt',i,[ptr]),(P,'ps_set_search',i,[ptr,st]),(P,'ps_set_jsgf_string',i,[ptr,st,st]),(P,'ps_seg_iter',ptr,[ptr]),(P,'ps_seg_next',ptr,[ptr]),(P,'ps_seg_word',st,[ptr]),(P,'ps_seg_frames',None,[ptr,c.POINTER(i),c.POINTER(i)])]:
 f=getattr(lib,n); f.restype=ret;f.argtypes=args
model=Path('/usr/share/pocketsphinx/model/en-us'); tmp=tempfile.TemporaryDirectory(); d=Path(tmp.name)/'dict';d.write_text('aprefix EY\naprefix(2) AH\naprefix(3) AA\naprefix(4) AE\naprefix(5) AY\naprefix(6) EH\nyotail Y OW\nyotail(2) Y AO\n')
args=['ps','-hmm',str(model/'en-us'),'-dict',str(d),'-logfn','/dev/null','-samprate','16000','-remove_silence','no','-bestpath','no']; a=(st*len(args))(*[x.encode() for x in args]); cfg=S.cmd_ln_parse_r(None,P.ps_args(),len(args),a,1); ps=P.ps_init(cfg); assert ps
assert P.ps_set_jsgf_string(ps,b'align',b'#JSGF V1.0; grammar syllable; public <word> = aprefix yotail;')==0
assert P.ps_set_search(ps,b'align')==0
with zipfile.ZipFile(sys.argv[1]) as old, zipfile.ZipFile(sys.argv[2]) as new:
 old_by_hash={hashlib.sha256(old.read(n)).hexdigest():int(re.search(r'Track (\d+)',n).group(1)) for n in old.namelist() if n.endswith('.wav')}; assert len(old_by_hash)==79
 tags={}
 for n in new.namelist():
  if not n.endswith('.wav'):continue
  raw=new.read(n); tid=old_by_hash[hashlib.sha256(raw).hexdigest()]; assert tid not in tags
  name=Path(n).stem; m=re.search(r'Track (\d+)\s*(.*)',name); label=m.group(2).strip() if m else name.split(' - ',1)[1]; assert not m or int(m.group(1))==tid
  pure=bool(re.fullmatch(r'ayo(?:\s+soft)?',label,re.I)); offset=0; segments=[]; method='not_structural'
  if pure:
   x,sr=sf.read(io.BytesIO(raw)); assert sr==44100 and x.ndim==1
   y=sig.resample_poly(x,160,441);y=np.pad(y,(1600,4800));y=(np.clip(y/max(np.max(np.abs(y)),.001)*.9,-1,1)*32767).astype(np.int16)
   P.ps_start_utt(ps);P.ps_process_raw(ps,y.ctypes.data,len(y),0,1);P.ps_end_utt(ps); seg=P.ps_seg_iter(ps)
   while seg:
    a=i();b=i();P.ps_seg_frames(seg,c.byref(a),c.byref(b));segments.append([P.ps_seg_word(seg).decode(),a.value,b.value]);seg=P.ps_seg_next(seg)
   found=[a for w,a,b in segments if w.startswith('yotail')]; assert len(found)==1,(tid,segments)
   offset=(found[0]-10)*441;assert 0<offset<len(x),(tid,offset,segments);method='forced_two_token_alignment_10ms_unverified'
  tags[tid]=dict(id=tid,label=label,source=Path(n).name,ayo_single=pure,yo_offset_frames=offset,method=method,segments=segments)
 assert len(tags)==79
index=json.loads((root/'bank/index.json').read_text());assert {r['id'] for r in index}==set(tags)
for r in index:r.update(tags[r['id']]); assert r['yo_offset_frames']<r['frames']
(root/'bank/index.json').write_text(json.dumps(index,indent=2)+'\n')
(root/'src/bank_index.h').write_text('/* Generated from bank/index.json; PCM unchanged. */\n#define BANK_COUNT %d\n#define BANK_FRAMES %d\nstatic const Sample bank[BANK_COUNT]={\n'%(len(index),sum(r['frames'] for r in index))+''.join(' {%d,%d,%d,%d,%d},\n'%(r['offset'],r['frames'],r['group'],r['id'],r['yo_offset_frames']) for r in index)+'};\n')
for r in index:
 if r['ayo_single']: print(r['id'],r['label'],round(r['yo_offset_frames']/44100,3),round(r['duration'],3),r['segments'])
print('exact WAV matches',len(tags),'single AYO',sum(r['ayo_single'] for r in index))
