"""Generate three self-contained, seekable local HyperFrames projects. No API calls."""
from pathlib import Path
import json
import subprocess
import shutil
import sys
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RATE = 44100


def sound(name, words, length, folder):
    pcm = subprocess.check_output(['ffmpeg','-v','error','-i',str(HERE/(name+'.mp3')),
                                   '-ar',str(RATE),'-ac','1','-f','f32le','-'])
    count = round(RATE*length)
    mix = np.zeros((count,2))
    voice = np.frombuffer(pcm,'<f4').copy()
    if name=='ses':
        # The old recording plays through a little toy speaker.
        start,stop = round(13.35*RATE),round(15.56*RATE)
        take=voice[start:stop]
        fx=subprocess.check_output(['ffmpeg','-v','error','-f','f32le','-ar','44100','-ac','1','-i','-',
            '-af','asetrate=52500,aresample=44100,atempo=0.84,highpass=f=410,lowpass=f=3600','-f','f32le','-'],input=take.tobytes())
        clip=np.frombuffer(fx,'<f4')
        take[:]=0
        size=min(len(take),len(clip))
        take[:size]=clip[:size]*1.2
    mix[round(.16*RATE):round(.16*RATE)+len(voice)] += (voice*.81/abs(voice).max())[:,None]
    rng=np.random.default_rng(33)
    def add(s, signal, pan=.0):
        j=round(s*RATE)
        if j < count:
            mix[j:j+len(signal)] += signal[:count-j,None]*[1-pan,1+pan]
    def note(s,midi,gain,decay=1.2,pan=0):
        t=np.arange(4*RATE)/RATE
        q=2*np.pi*440*2**((midi-69)/12)*t
        env=np.exp(-decay*t)*(1-np.exp(-98*t))
        add(s, gain*env*(np.sin(q)+.3*np.sin(2.003*q)*np.exp(-t*2)+.12*np.sin(3*q)),pan)
    if name=='ses':
        for j,key in enumerate([74,69,77,72,69,74,81,77,72,74]):
            if j in (4,5):continue
            t=.45+j*2.47
            note(t,key-24,.026,.74,-.1)
            note(t+.38,key,.015,1.14,.34)
            note(t+1.18,key-5,.011,1.6,-.23)
        for start in [7.18,13.36,19.03]:
            t=np.arange(11025)/RATE
            add(start,rng.normal(size=len(t))*.028*np.exp(-16*t))
            note(start,51,.037,38)
    if name=='mesai':
        for i in range(43):
            t=.14+i*.5
            if 15.5<t<17.7: continue
            note(t,[43,50,53,57,48,55,59,62][i%8],.031,6)
            note(t+.25,91-i%2*5,.008,45,-.3)
        for i in range(48):
            t=10.92+i*.061
            note(t,82+i%7,.013,33,(-1)**i*.35)
        note(17.67,76,.05,2)
    if name=='yol':
        for j,k in enumerate([52,45,50,43,48,45,50,43,48]):
            if j==6: continue
            for z,d in enumerate([0,12,19,15 if k in (52,45,50) else 16,24]):
                note(.12+j*2.53+z*.41,k+d,.02 if z else .031,1.7,(z%2-.5)*.45)
        for t in [14.66,14.99]: note(t,77,.024,7)
        t=np.arange(2*RATE)/RATE
        noise=np.convolve(rng.normal(size=len(t)),np.ones(26)/26,mode='same')
        add(15.34,.09*noise*np.sin(t*np.pi/2)**2)
    mix[-RATE:]*=np.linspace(1,0,RATE)[:,None]
    with wave.open(str(folder/'sound.wav'),'wb') as w:
        w.setparams((2,2,RATE,0,'NONE',''))
        w.writeframes((np.clip(mix,-.99,.99)*32767).astype('<i2').tobytes())


for name in (sys.argv[1:] or ['ses','mesai','yol']):
    assert name in ('ses','mesai','yol')
    folder=ROOT/'.build/kisa'/name
    folder.mkdir(exist_ok=True,parents=True)
    words=json.loads((HERE/f'{name}.json').read_text(encoding='utf8'))
    assert len(words)==len((HERE/f'{name}.txt').read_text(encoding='utf8').split())
    length=round(words[-1]['e']+1.95,2)
    sound(name,words,length,folder)
    shutil.copy(ROOT/'assets/vendor/gsap-3.15.0.min.js',folder)
    template=(HERE/'stage.html.in').read_text(encoding='utf8')
    script=(HERE/f'{name}.js').read_text(encoding='utf8')
    (folder/'index.html').write_text(template.replace('EPISODE',name).replace('LENGTH',str(length))
        .replace('SCRIPT_HERE',script).replace('ALIGNMENT',json.dumps(words,ensure_ascii=False)),encoding='utf8')
    print(name,length)