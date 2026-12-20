"""Contact-driven playback of actual recorded Foley. No oscillator/noise synthesis."""
import array,math,random,sys,wave
from pathlib import Path
SR=48000
def clamp(x,a=0.,b=1.):return max(a,min(b,x))
def load_sample_file(path):
    with wave.open(str(path),'rb') as w:
        ch=w.getnchannels();sr=w.getframerate();n=w.getnframes()
        if ch not in (1,2) or w.getsampwidth()!=2 or not 8000<=sr<=96000 or not .05<=n/sr<=10:
            raise ValueError(f'{path.name}: use 16-bit PCM mono/stereo WAV, 8–96 kHz, 0.05–10 sec')
        raw=array.array('h',w.readframes(n))
    if sys.byteorder!='little':raw.byteswap()
    vals=[sum(raw[i:i+ch])/ch for i in range(0,len(raw),ch)]
    dc=sum(vals)/len(vals);peak=max(abs(x-dc) for x in vals)
    return ([(x-dc)/max(peak,1) for x in vals],sr)
def load_sample(folder,mode,flavor):
    """Optional user overrides retain the previous filename convention."""
    if folder is None:return None
    for name in (f'{mode}_{flavor}.wav',f'{flavor}.wav'):
        path=Path(folder)/name
        if path.is_file():return load_sample_file(path)
    return None
def bank(folder,category,flavor,mode=''):
    custom=load_sample(folder,mode,flavor)
    if custom:return [custom]
    if folder is None:return []
    return [load_sample_file(p) for p in sorted((Path(folder)/'recordings').glob(f'{category}_{flavor}_*.wav'))]
class Mixer:
    def __init__(self,duration,seed,gain_db):
        self.n=round(duration*SR);self.L=array.array('f',[0])*self.n;self.R=array.array('f',[0])*self.n
        self.rng=random.Random(seed);self.gain=10**(gain_db/20)
    def cue(self,t,amp,pan,samples,rate=1.,max_duration=.75):
        if not samples or amp<=0:return
        data,sr=self.rng.choice(samples);step=sr/SR*rate*self.rng.uniform(.94,1.06)
        start=max(0,round(t*SR));count=min(self.n-start,int((len(data)-1)/step),int(max_duration*SR))
        if count<=0:return
        l=amp*math.sqrt((1-pan)/2);r=amp*math.sqrt((1+pan)/2)
        for i in range(count):
            pos=i*step;ix=int(pos);f=pos-ix
            x=(data[ix]*(1-f)+data[ix+1]*f)*min(1,i/(.009*SR),(count-1-i)/(.045*SR))
            self.L[start+i]+=l*x;self.R[start+i]+=r*x
    def save(self,path):
        # Fixed gain, no loudness normalization. Soft limiter below -12 dBFS.
        gain=self.gain*2.5;pcm=array.array('h')
        for i,(l,r) in enumerate(zip(self.L,self.R)):
            fade=min(1,i/(.008*SR),(self.n-1-i)/(.035*SR))
            pcm.extend((round(32767*.25*math.tanh(l*gain/.25)*fade),round(32767*.25*math.tanh(r*gain/.25)*fade)))
        if sys.byteorder!='little':pcm.byteswap()
        with wave.open(str(path),'wb') as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes(pcm.tobytes())
def synth_jelly(path,duration,trace,seed,sample_dir=None,gain_db=-10):
    if sample_dir is None:sample_dir=Path(__file__).resolve().parent/'foley_samples'
    mode=trace['mode'];soft=clamp(trace['softness']/100);fps=float(trace['fps']);rows=trace['frames']
    if not rows or abs(len(rows)/fps-duration)>1/fps+.001:raise ValueError('Foley trace duration mismatch')
    mix=Mixer(duration,seed,gain_db)
    samples={k:bank(sample_dir,'gelatin',k,mode) for k in ('land','press','release','rub')}
    # Missing recordings must not silently bring back synthetic metal noise.
    if not all(samples.values()):raise ValueError('Missing gelatin Foley recordings; reinstall foley_samples/recordings.')
    rate=1.10-.24*soft
    nc=len(rows[0][1]);last=[-10.]*nc;active=[False]*nc;last_rub=[-10.]*nc
    # Contact onsets and visible compression drive one-shot samples, not continuous static.
    for f,(shape,src) in enumerate(rows):
        t=f/fps
        for j,(area,slip,closing,opening,pan) in enumerate(src):
            prev=rows[max(0,f-1)][1][j][0]
            d=(area-prev)*fps;pan=clamp(pan,-.42,.42)
            if not active[j] and area>.032:
                active[j]=True
                amp=.31+.26*clamp(closing/2.8+area*2)
                mix.cue(t,amp,pan,samples['land' if j==0 else 'press'],rate);last[j]=t
            elif active[j] and area<.012:
                active[j]=False
                if t-last[j]>.24 and (opening>.04 or prev>.045):
                    mix.cue(t,.15+.13*clamp(opening),pan,samples['release'],rate,max_duration=.35);last[j]=t
            elif active[j] and t-last[j]>.38 and (closing>.23 or d>.70):
                amp=(.15+.23*clamp(closing+d*.22))*(.70 if j==0 else 1)
                mix.cue(t,amp,pan,samples['press'],rate);last[j]=t
            # Short recorded rubs only when moving against the plate/fixture; silence at rest.
            elif active[j] and area>.035 and slip>(.50 if j==0 else .28) and t-last[j]>.31 and t-last_rub[j]>.52:
                amp=(.10+.20*clamp((slip-.28)/1.2))*clamp(area*12)
                mix.cue(t,amp,pan,samples['rub'],rate,max_duration=.53);last_rub[j]=t
    mix.save(path)
def material_category(kind,material):
    if kind in ('jelly_course','ring_softness','softness','elasticity','stretch'):return 'gelatin'
    if kind=='brushes':return 'brush'
    if kind in ('viscosity','stair_flow'):return 'syrup'
    if kind in ('fluidity','surface_tension'):return 'water'
    if material=='Matte silicone':return 'rubber'
    if material=='Brushed metal':return 'metal'
    if 'glass' in material.lower():return 'glass'
    return 'rubber'
def synth_material(path,duration,kind,events,seed,material,folder,gain_db=-10,category='Auto'):
    """Legacy cue-only scenes: recorded impact cues, not full sliding telemetry."""
    cat=material_category(kind,material) if category=='Auto' else category.lower()
    flavor={'gelatin':'press','slime':'press','syrup':'press','sand':'rub','brush':'rub'}.get(cat,'land')
    clips=bank(folder,cat,flavor)
    if not clips:raise ValueError(f'No installed recorded Foley for {cat}. Select a material with a bank or disable sound.')
    mix=Mixer(duration,seed,gain_db);last=-1
    for t,amp in sorted(events):
        if 0<=t<duration and t-last>.09:
            mix.cue(t,.33+.25*clamp(amp),mix.rng.uniform(-.2,.2),clips,max_duration=.5);last=t
    mix.save(path)
