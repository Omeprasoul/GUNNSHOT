/* GUNNSHOT v0.6.0: independent stereo VST2 effect.
 * Visualizer ABI, static instance lifecycle and audio feed approach;
 * RE:CUE VST time layout. New sampler/scheduler; no neural code. */
#include "vst_abi.h"
#define VOICES 8
#define INSTANCES 4
#define RING 262144u /* two 1/32-note taps at 20 BPM / 192 kHz */
#define UID 0x47554e31
#define PLAYING 2
#define PPQ_VALID 512
#define TEMPO_VALID 1024
#define BARS_VALID 2048
#define SIG_VALID 8192
#define TIME_REQUEST (PPQ_VALID|TEMPO_VALID|BARS_VALID|SIG_VALID)
#define CLOSING 0x80000000u
#define READERS 0x7fffffffu
#define MIDI_MAX 64
/* 0..3 physical controls; 4 AUTO; 5 BAR mode; 6..10 manual length
 * 11 random manual; 12 panic. Read-only 13 clock status, 14 activity,
 * 15 bar phase, 16 last length; 17 wet volume (appended for compatibility). */
enum {DENSITY,LENGTH,CHAOS,DRIP,AUTO,BAR,TRIG_XS,TRIG_S,TRIG_M,TRIG_L,TRIG_XL,TRIG_ANY,PANIC,CLOCK,ACTIVITY,PHASE,LAST,VOLUME,COMIC,AYO_MODE,NP};
typedef struct {uint32_t offset,frames;uint8_t group,id;uint32_t yo;} Sample;
#include "bank_index.h"
#include "comic_index.h"
#include "ayo_mode_index.h"
extern const int32_t gunn_pcm[] __attribute__((visibility("hidden")));
typedef struct {int sample;float pos,step,gain;int automatic;} Voice;
typedef struct {int offset,group;float gain;} Midi;
typedef struct {AEffect e;audioMasterCallback host;uint32_t used,inflight;uint32_t param[NP],trigger[7],seen[7],reset; float sr;Voice voices[VOICES];uint32_t rng,visual_rng;int last,was_playing,clock_mode; double expected_sample,expected_ppq,bar_origin,last_tick,observed_ppq,observed_position;int observed_valid,observed_position_valid;int has_clock;float env,ref,prev;uint32_t ui,flash;uint8_t comic_frame;float ring[RING];uint32_t ring_pos,ring_age;double delay_tempo; int ayo_plan; double ayo_target, last_plan_bar, active_ayo_target; Midi midi[MIDI_MAX];int midi_n;} State;
static State states[INSTANCES];
static float af(float x){return x<0?-x:x;}
static double ad(double x){return x<0?-x:x;}
static float cf(float x,float l,float h){return !(x>=l)?l:x>h?h:x;}
static int finite_range(double x,double lo,double hi){return x>=lo && x<=hi;}
static uint32_t bits(float f){union{float f;uint32_t u;}v;v.f=f;return v.u;}
static float number(uint32_t u){union{float f;uint32_t u;}v;v.u=u;return v.f;}
static float get(State*s,int i){return number(__atomic_load_n(&s->param[i],__ATOMIC_ACQUIRE));}
static void put(State*s,int i,float f){__atomic_store_n(&s->param[i],bits(f),__ATOMIC_RELEASE);}
static void text(char*d,const char*x,int cap){if(!d)return;int i=0;while(i<cap-1&&x[i]){d[i]=x[i];i++;}d[i]=0;}
static void clear(void*p,unsigned n){volatile unsigned char*d=p;while(n--)*d++=0;}
static int eq(const char*a,const char*b){if(!a||!b)return 0;while(*a&&*a==*b){a++;b++;}return *a==*b;}
static float rnd(State*s){uint32_t x=s->rng;x^=x<<13;x^=x>>17;x^=x<<5;s->rng=x;return (float)(x>>8)*(1.f/16777216.f);}
static unsigned visual_color(State*s){uint32_t x=s->visual_rng;x^=x<<13;x^=x>>17;x^=x<<5;s->visual_rng=x;return x%3u;}
static int floori(double x){int i=(int)x;return (double)i>x?i-1:i;}
static int ceili(double x){int i=(int)x;return (double)i<x?i+1:i;}
static void kill(State*s,int auto_only){for(int i=0;i<VOICES;i++)if(!auto_only||s->voices[i].automatic)s->voices[i].sample=-1;s->ayo_plan=-1;if(!auto_only){s->ring_age=0;s->flash=0;s->comic_frame=0;put(s,COMIC,0);}}
static int choose(State*s,int group,float pref,double limit,int ordinary_auto,int ayo_mode){
 int selected=-1,alternative=-1;float total=0;float target=pref*4.f;
 for(int i=0;i<BANK_COUNT;i++){const Sample*b=&bank[i];if((ayo_mode&&!ayo_only[i])||(ordinary_auto&&b->yo)||(group>=0&&b->group!=group)||b->frames/44100.0>limit)continue;
  if(i==s->last){alternative=i;continue;}
  float w=group>=0?1.f:1.f/(1.f+3.f*af(b->group-target));total+=w;if(rnd(s)*total<w)selected=i;
 }return selected>=0?selected:alternative;
}
static int fire_index(State*s,int sample,float gain,int automatic){
 int slot=-1;for(int j=0;j<VOICES;j++)if(s->voices[j].sample<0){slot=j;break;}
 if(slot<0||sample<0)return 0;
 Voice*v=&s->voices[slot];v->sample=sample;v->pos=0;v->step=44100.f/s->sr;v->gain=gain;v->automatic=automatic;
 s->last=sample;s->comic_frame=(uint8_t)(comic_base[sample]+visual_color(s));s->flash=(uint32_t)(s->sr*.22f);put(s,LAST,(float)(bank[sample].group+1)*.2f);return 1;
}
static int fire(State*s,int group,float pref,double limit,float gain,int automatic,int ayo_mode){return fire_index(s,choose(s,group,pref,limit,automatic,ayo_mode),gain,automatic);}
/* Structural AYO: choose one at the preceding bar start; keep its onset window free.
 * Phrase length = four bars, PPQ zero origin. No inference in the callback. */
static int choose_ayo(State*s,float pref,double max_pre){
 int selected=-1,alternative=-1;float total=0;
 for(int i=0;i<BANK_COUNT;i++){const Sample*b=&bank[i];if(!b->yo||b->yo/44100.0>max_pre)continue;
  if(i==s->last){alternative=i;continue;}float w=1.f/(1.f+3.f*af(b->group-pref*4.f));total+=w;if(rnd(s)*total<w)selected=i;
 }return selected>=0?selected:alternative;
}
static int ayo_due(State*s,double ppq,double step){
 if(s->ayo_plan<0||step<=0)return -1;
 double target=(s->ayo_target-ppq)/step;
 int pre=(int)(bank[s->ayo_plan].yo*(double)s->sr/44100.0+.5);
 if(target>2147480000.||target< -2147480000.)return -1;
 return ceili(target-.000001)-pre;
}
static int any_voice(State*s){for(int j=0;j<VOICES;j++)if(s->voices[j].sample>=0)return 1;return 0;}
static float render(State*s){float sum=0;for(int j=0;j<VOICES;j++){Voice*v=&s->voices[j];if(v->sample<0)continue;const Sample*b=&bank[v->sample];unsigned k=(unsigned)v->pos;if(k>=b->frames){v->sample=-1;continue;}float a=(float)gunn_pcm[b->offset+k],z=k+1<b->frames?(float)gunn_pcm[b->offset+k+1]:0.f;float frac=v->pos-k;float ramp=cf(v->pos/44.f,0,1)*cf((b->frames-v->pos)/88.f,0,1);sum+=(a+(z-a)*frac)*(1.f/8388608.f)*v->gain*ramp;v->pos+=v->step;if(v->pos>=b->frames)v->sample=-1;}return sum;}
static float mix(float dry,float wet){/* preserve dry even if it is already over nominal full scale */if(wet==0.f)return dry;float lo=dry< -1?dry:-1,hi=dry>1?dry:1;return cf(dry+wet,lo,hi);}
static void set(AEffect*e,int i,float v){State*s=e->object;if(i<0||i>=NP||(i>PANIC&&i!=VOLUME&&i!=AYO_MODE))return;v=cf(v,0,1);if(i==VOLUME||i==AYO_MODE){put(s,i,i==AYO_MODE?(v>.5f?1.f:0.f):v);return;}if(i>=TRIG_XS){if(v>.5f)__atomic_fetch_add(&s->trigger[i-TRIG_XS],1,__ATOMIC_RELEASE);return;}put(s,i,v);}
static float param(AEffect*e,int i){State*s=e->object;return i>=0&&i<NP?get(s,i):0;}
static void process(AEffect*e,float**in,float**out,int n){
 State*s=e->object;if(n<=0||!out)return;uint32_t prev=__atomic_fetch_add(&s->inflight,1,__ATOMIC_ACQ_REL);if(prev&CLOSING){__atomic_fetch_sub(&s->inflight,1,__ATOMIC_RELEASE);return;}
 const float *L=in?in[0]:0,*R=in?in[1]:0;float*l=out[0],*r=out[1];
 if(__atomic_exchange_n(&s->reset,0,__ATOMIC_ACQ_REL)){kill(s,0);s->has_clock=0;s->was_playing=0;s->observed_valid=0;s->observed_position_valid=0;s->midi_n=0;s->env=0;s->ref=.01f;}
 float density=get(s,DENSITY),pref=get(s,LENGTH),chaos=get(s,CHAOS),drip=get(s,DRIP),volume=get(s,VOLUME);int enabled=get(s,AUTO)>.5f,bar_mode=get(s,BAR)>.5f,ayo_mode=get(s,AYO_MODE)>.5f;
 /* Get musical clock once per block. No filesystem, allocation or lock. */
 VstTimeInfo*t=s->host?(VstTimeInfo*)(uintptr_t)s->host(e,7,0,TIME_REQUEST,0,0):0;
 int clock=0,playing=0,ppq_valid=0,position_valid=0;double tempo=0,ppq=0,origin=0,barlen=4,step=0,position=0,grid=1,first=0;int next=-1,bar_next=-1,ayo_next=-1;double bar_tick=0;int signature_n=4;
 if((uintptr_t)t>=4096 && ((uintptr_t)t&7)==0){int f=t->flags;playing=!!(f&PLAYING);tempo=t->tempo;position=t->sample_position;
  if((f&TEMPO_VALID)&&finite_range(tempo,20,400))s->delay_tempo=tempo;
  if((f&TEMPO_VALID)&&finite_range(tempo,20,400)&&finite_range(position,-1e12,1e12)){
   if((f&SIG_VALID)&&t->numerator>0&&t->numerator<=32&&t->denominator>0&&t->denominator<=32){barlen=(double)t->numerator*4.0/t->denominator;signature_n=t->numerator;}
   if((f&PPQ_VALID)&&finite_range(t->ppq_position,-1e7,1e7)){ppq=t->ppq_position;ppq_valid=1;clock=2;origin=(f&BARS_VALID)&&finite_range(t->bar_start,-1e7,1e7)?t->bar_start:0; if(!(f&BARS_VALID)||!(f&SIG_VALID)||!finite_range(t->bar_start,-1e7,1e7)||t->numerator<1||t->numerator>32||t->denominator<1||t->denominator>32)clock=1;}
   else if(finite_range(position,-1e10,1e10)){position_valid=1;/* Estimated, not host bar lock. Require observed movement. */
    if(s->observed_position_valid&&s->was_playing&&ad(position-s->observed_position)>.5){ppq=position*tempo/(60*s->sr);origin=0;clock=1;}
   }
   if(!finite_range(ppq,-1e7,1e7)||barlen<.125)clock=0;
  }
 }
 if(clock&&playing&&s->observed_valid&&s->was_playing&&ad(ppq-s->observed_ppq)<1e-10)clock=0;
 s->observed_ppq=ppq;s->observed_valid=ppq_valid;s->observed_position=position;s->observed_position_valid=position_valid;
 int discontinuity=!s->has_clock||!s->was_playing||(!ppq_valid&&ad(position-s->expected_sample)>2.0)||ad(ppq-s->expected_ppq)>.05||s->clock_mode!=clock;
 if(!playing||!enabled||!clock||discontinuity){
  /* A genuine bar-aligned loop must not chop the YO at the wrap. Preserve only
   * the structural voice at its intended boundary. Prefer host cycle metadata;
   * otherwise allow a backward bar-aligned wrap near the scheduled target. */
  double oldstep=tempo/(60.0*s->sr),tol=oldstep*(n+2);
  int wrap=enabled&&playing&&clock&&s->has_clock&&s->was_playing&&ppq_valid&&ppq<s->expected_ppq-.05&&ad(ppq-origin)<tol&&ad(s->expected_ppq-s->active_ayo_target)<tol;
  if(wrap && (t->flags&4096) && (t->flags&4))wrap=ad(t->cycle_end-s->active_ayo_target)<tol&&ad(ppq-t->cycle_start)<tol;
  if(wrap){for(int j=0;j<VOICES;j++)if(s->voices[j].automatic==1)s->voices[j].sample=-1;s->ayo_plan=-1;}
  else kill(s,1);
  s->last_plan_bar=-1e30;if(!playing||discontinuity)s->last_tick=-1e30;
 }
 if(clock&&playing){step=tempo/(60.0*s->sr);grid=bar_mode?barlen*.25: .5; /* four musical subdivisions per bar in BAR; eighth notes in BEAT */
  first=origin+ceili((ppq-origin-step*.25)/grid)*grid;
  if(first<=s->last_tick+step*.25&&!discontinuity)first+=grid;
  next=ceili((first-ppq)/step-.000001);if(next<0)next=0;
  bar_tick=origin+ceili((ppq-origin-step*.25)/barlen)*barlen;
  if(bar_tick<=s->last_plan_bar+step*.25)bar_tick+=barlen;
  bar_next=ceili((bar_tick-ppq)/step-.000001);if(bar_next<0)bar_next=0;
  ayo_next=ayo_due(s,ppq,step);if(ayo_next<0)s->ayo_plan=-1;
  s->expected_sample=position+n;s->expected_ppq=ppq+n*step;
 }
 s->has_clock=clock!=0;s->was_playing=playing;s->clock_mode=clock;put(s,CLOCK,clock*.5f);
 if(clock){double phase=(ppq-origin)/barlen;phase-=floori(phase);put(s,PHASE,(float)phase);}else put(s,PHASE,0);
 /* Manual touch commands consumed at next block; panic takes precedence. */
 uint32_t panic=__atomic_load_n(&s->trigger[6],__ATOMIC_ACQUIRE);if(panic!=s->seen[6]){kill(s,0);s->seen[6]=panic;put(s,AUTO,0);enabled=0;ayo_next=-1;for(int j=0;j<6;j++)s->seen[j]=__atomic_load_n(&s->trigger[j],__ATOMIC_ACQUIRE);s->midi_n=0;}
 for(int j=0;j<6;j++){uint32_t c=__atomic_load_n(&s->trigger[j],__ATOMIC_ACQUIRE);unsigned count=c-s->seen[j];if(count>VOICES)count=VOICES;while(count--)fire(s,j==5?-1:j,pref,99,.62f,0,ayo_mode);s->seen[j]=c;}
 float attackCoeff=cf(1.f/(s->sr*.012f),0,1),releaseCoeff=cf(1.f/(s->sr*.15f),0,1);unsigned delay=(unsigned)(s->sr*7.5/s->delay_tempo+.5);if(delay<1)delay=1;if(delay>=RING/2)delay=RING/2-1;unsigned delay2=delay*2;
 for(int i=0;i<n;i++){
  float a=L?L[i]:0,b=R?R[i]:a;float energy=(af(a)+af(b))*.5f;s->env+=(energy>s->env?attackCoeff:releaseCoeff)*(energy-s->env);s->ref+=(s->env>s->ref?attackCoeff*.25f:releaseCoeff*.12f)*(s->env-s->ref);if(s->ref<.004f)s->ref=.004f;
  /* MIDI offsets supplied by host, not quantized; effect MIDI routing may be absent on hardware. */
  for(int m=0;m<s->midi_n;m++)if(s->midi[m].offset==i)fire(s,s->midi[m].group,pref,99,s->midi[m].gain,0,ayo_mode);
  if(bar_next>=0&&i==bar_next){
   s->last_plan_bar=bar_tick;s->ayo_plan=-1;ayo_next=-1;
   double target=bar_tick+barlen;int target_bar=floori(target/barlen+.5);
   float chance=density*((target_bar%4==0)?1.f:chaos);
   if(enabled&&playing&&clock&&chance>0&&rnd(s)<chance){
    double max_pre=barlen*60/tempo*(signature_n>1?2.0/signature_n:1.0);
    s->ayo_plan=choose_ayo(s,pref,max_pre);s->ayo_target=target;ayo_next=ayo_due(s,ppq,step);
    if(ayo_next<i){s->ayo_plan=-1;ayo_next=-1;}
   }
   bar_tick+=barlen;bar_next=ceili((bar_tick-ppq)/step-.000001);if(bar_next<=i)bar_next=i+1;
  }
  if(ayo_next>=0&&i==ayo_next&&s->ayo_plan>=0){
   if(enabled&&playing&&clock&&density>0&&!any_voice(s)){if(fire_index(s,s->ayo_plan,.58f,2))s->active_ayo_target=s->ayo_target;}
   s->ayo_plan=-1;ayo_next=-1;
  }
  if(next>=0&&i==next){double tick=first;s->last_tick=tick;double p=(tick-origin)/barlen;p-=floori(p+1e-8);if(p<0)p=0;double remain=(1-p)*barlen*60/tempo;
   float weight=bar_mode?(p>=.49?.95f:.12f+chaos*.48f):.65f;float quiet=cf(1.25f-s->env/(s->ref+.001f)*.35f,.2f,1.f);
   float chance=density*weight*(quiet+(1-quiet)*chaos);if(enabled&&playing&&density>0&&!any_voice(s)&&rnd(s)<chance){double limit=bar_mode?remain:.5*60/tempo+1.0;if(s->ayo_plan>=0){double free=(s->ayo_target-tick)*60/tempo-bank[s->ayo_plan].yo/44100.0;if(free<limit)limit=free;}fire(s,-1,pref,limit,.58f,1,ayo_mode);}
   first+=grid;next=ceili((first-ppq)/step-.000001);if(next<=i)next=i+1;
  }
  /* Two finite feed-forward taps, equivalent to a truncated 15% feedback delay. */
  float wet=render(s);float echo=s->ring_age>=delay?s->ring[(s->ring_pos-delay)&(RING-1)]:0.f;float echo2=s->ring_age>=delay2?s->ring[(s->ring_pos-delay2)&(RING-1)]:0.f;s->ring[s->ring_pos&(RING-1)]=wet;s->ring_pos++;if(s->ring_age<RING)s->ring_age++;wet=(volume*4.f)*(wet+drip*(echo*.55f+echo2*.0825f));
  if(l)l[i]=mix(a,wet);if(r)r[i]=mix(b,wet);if(s->flash)s->flash--;
 }
 s->midi_n=0;put(s,COMIC,s->flash?(float)s->comic_frame/(COMIC_FRAMES-1):0.f);put(s,ACTIVITY,(s->flash||any_voice(s))?1.f:0.f);s->ui+=(uint32_t)n;if(s->ui>=(uint32_t)(s->sr/20)){s->ui=0;if(s->host)s->host(e,42,0,0,0,0);}
 __atomic_fetch_sub(&s->inflight,1,__ATOMIC_RELEASE);
}
static const char*names[NP]={"Density","Length","Chaos","Drip","Auto","BarSync","XS","S","M","L","XL","Random","Panic","Clock","Active","Phase","Last","Volume","Comic","AyoMode"};
static void percent(char*d,float x){int v=(int)(cf(x,0,1)*100+.5f);if(v==100){text(d,"100",8);return;}int i=0;if(v>=10)d[i++]=(char)('0'+v/10);d[i++]=(char)('0'+v%10);d[i]=0;}
static VstIntPtr dispatch(AEffect*e,int op,int idx,VstIntPtr value,void*ptr,float opt){State*s=e->object;switch(op){
 case 0:return 1;case 1:__atomic_fetch_or(&s->inflight,CLOSING,__ATOMIC_ACQ_REL);while(__atomic_load_n(&s->inflight,__ATOMIC_ACQUIRE)&READERS){}s->host=0;__atomic_store_n(&s->used,0,__ATOMIC_RELEASE);return 1;
 case 2:return 1;case 3:return 0;case 5:text(ptr,"<none>",25);return 1;case 6:text(ptr,((idx>=0&&idx<4)||idx==VOLUME)?"%":"",8);return 1;
 case 7:if(!ptr)return 0;if(idx==VOLUME){int v=(int)(param(e,idx)*400.f+.5f);char b[8];int k=0;if(v>=100)b[k++]=(char)('0'+v/100);if(v>=10)b[k++]=(char)('0'+(v/10)%10);b[k++]=(char)('0'+v%10);b[k]=0;text(ptr,b,8);}else if(idx>=0&&idx<4)percent(ptr,param(e,idx));else if(idx==CLOCK)text(ptr,get(s,CLOCK)>.75?"HOST":get(s,CLOCK)>.25?"EST":"NONE",8);else text(ptr,param(e,idx)>.5?"ON":"OFF",8);return 1;
 case 8:text(ptr,idx>=0&&idx<NP?names[idx]:"",8);return 1;case 10:if(finite_range(opt,8000,192000))s->sr=opt;return 1;
 case 11:return 1;case 12:if(!value)__atomic_store_n(&s->reset,1,__ATOMIC_RELEASE);return 1;
 case 25:if(ptr){VstEvents*ev=ptr;int count=ev->numEvents;if(count<0)return 0;if(count>MIDI_MAX)count=MIDI_MAX;for(int j=0;j<count&&s->midi_n<MIDI_MAX;j++){VstMidiEvent*m=((VstMidiEvent**)((char*)ev+offsetof(VstEvents,events)))[j];if(!m||m->type!=1||m->byteSize<24||m->deltaFrames<0)continue;if((m->midiData[0]&0xf0)==0x90&&m->midiData[2]){int k=m->midiData[1];int g=(k>=36&&k<=40)?k-36:-1;s->midi[s->midi_n++]=(Midi){m->deltaFrames,g,m->midiData[2]*(.7f/127.f)};}}return 1;}return 0;
 case 26:return (idx>=0&&idx<=BAR)||idx==VOLUME||idx==AYO_MODE;case 33:case 34:if(!ptr||idx<0||idx>1)return 0;{VstPinProperties*p=ptr;clear(p,sizeof(*p));text(p->label,op==33?(idx?"Input R":"Input L"):(idx?"Output R":"Output L"),64);text(p->shortLabel,idx?"R":"L",8);p->flags=1|(idx==0?2:0);p->arrangementType=1;return 1;}
 case 35:return 1;case 45:text(ptr,"GUNNSHOT",33);return 1;case 47:text(ptr,"OMEPRASOUL",65);return 1;case 48:text(ptr,"GUNNSHOT",65);return 1;case 49:return 600;case 51:return eq(ptr,"receiveVstEvents")||eq(ptr,"receiveVstMidiEvent")||eq(ptr,"receiveVstTimeInfo")||eq(ptr,"2in2out")?1:0;case 58:return 2400;default:return 0;}}
EXPORT AEffect*VSTPluginMain(audioMasterCallback host){for(int i=0;i<INSTANCES;i++){State*s=&states[i];if(__atomic_exchange_n(&s->used,1,__ATOMIC_ACQ_REL))continue;/* clear state without exposing used=0 during init */clear(&s->e,sizeof(s->e));s->host=host;s->inflight=0;s->reset=0;s->sr=44100;s->delay_tempo=120.;s->rng=0x9e3779b9u^(0x85ebca6bu*(i+1u));s->visual_rng=0xa341316cu^(0xc8013ea4u*(i+1u));s->last=-1;s->was_playing=0;s->has_clock=0;s->clock_mode=0;s->observed_valid=0;s->observed_position_valid=0;s->last_tick=-1e30;s->last_plan_bar=-1e30;s->active_ayo_target=-1e30;s->env=0;s->ref=.01f;s->ui=0;s->ring_pos=0;s->midi_n=0;kill(s,0);for(int j=0;j<7;j++)s->trigger[j]=s->seen[j]=0;for(int j=0;j<NP;j++)put(s,j,0);put(s,DENSITY,.5f);put(s,LENGTH,.5f);put(s,CHAOS,.2f);put(s,DRIP,.15f);put(s,BAR,1.f);put(s,VOLUME,.25f);AEffect*e=&s->e;e->magic=0x56737450;e->dispatcher=dispatch;e->process=e->processReplacing=process;e->setParameter=set;e->getParameter=param;e->numPrograms=1;e->numParams=NP;e->numInputs=e->numOutputs=2;e->flags=16;e->ioRatio=1;e->object=s;e->uniqueID=UID;e->version=600;return e;}return 0;}
EXPORT AEffect*main_macho(audioMasterCallback host){return VSTPluginMain(host);}
