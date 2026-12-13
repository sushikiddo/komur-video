"""Build the isolated HyperFrames project with local narration takes and a small original score."""
import json
from pathlib import Path
import shutil
import subprocess
import wave
import numpy as np

here = Path(__file__).resolve().parent
root = here.parents[1]
work = root / '.build/album'
out = work / 'film'
out.mkdir(parents=True,exist_ok=True)
scenes = json.loads((here.parent / 'annem-nerede.json').read_text(encoding='utf8'))['scenes']
rate = 44100
words = json.loads((here/'words.json').read_text(encoding='utf8'))
assert [w['w'] for w in words] == ' '.join(s['text'] for s in scenes).split(), "Narration changed; replace the take and timestamps"
pcm = subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(here/'komur.mp3'),'-ar',str(rate),'-ac','1','-f','f32le','-'])
voice = np.frombuffer(pcm,'<f4')
voice = np.pad(voice*.81/max(abs(voice).max(), .02),(0,int(1.45*rate)))
cuts = []
idx = 0
for scene in scenes:
    start=words[idx]['s']
    idx+=len(scene['text'].split())
    cuts.append([start,round(words[idx-1]['e']-start,3)])
duration = round(len(voice)/rate,2)-.01
n = int(duration*rate)
music = np.zeros((n,2))
rng = np.random.default_rng(8)
def note(at, key, volume, pan):
    pos = int(at*rate)
    if pos>=n: return
    t = np.arange(min(n-pos,rate*5))/rate
    phase = 2*np.pi*440*2**((key-69)/12)*t
    bell = np.sin(phase)+.24*np.sin(2.002*phase)*np.exp(-2*t)+.085*np.sin(3.01*phase)
    env = (1-np.exp(-t*64))*np.exp(-1.03*t)
    music[pos:pos+len(t)] += (bell*env*volume)[:,None]*[1-pan,1+pan]
for bar in range(int(duration/3.6)+1):
    chord = [(50,57,65,69),(46,53,62,65),(41,48,60,69),(48,55,64,67)][bar%4]
    for j,k in enumerate(chord):
        note(bar*3.6+j*.44,k,.045 if j<2 else .025,(-1)**j*.24)
    if bar%2==0:note(bar*3.6+2.63,chord[2]+12,.017,.32)
for at in [cuts[1][0],cuts[2][0]+.75]:
    t=np.arange(rate//3)/rate
    r=rng.standard_normal(len(t))
    music[int(at*rate):int(at*rate)+len(t)] += (.012*np.diff(r,prepend=0)*np.sin(t*3*np.pi)**3)[:,None]
flash=cuts[-1][0]+cuts[-1][1]*.71
for at in (flash,flash+.09):
    t=np.arange(rate//12)/rate
    music[int(at*rate):int(at*rate)+len(t)] += (.075*rng.standard_normal(len(t))*np.exp(-65*t))[:,None]
note(flash,81,.044,.15)
music[-rate*2:]*=np.linspace(1,0,rate*2)[:,None]
mix = music+voice[:n,None]
with wave.open(str(out/'mix.wav'),'wb') as w:
    w.setparams((2,2,rate,0,'NONE',''))
    w.writeframes((np.clip(mix,-.99,.99)*32767).astype('<i2').tobytes())
for src in ['vendor/gsap-3.15.0.min.js','support/annem-nerede.png','fonts/nunito-latin.woff2','fonts/nunito-latin-ext.woff2']:
    shutil.copy(root/'assets'/src,out)
template=(here/'film.html.in').read_text(encoding='utf8')
rig=(root/'assets/komur-oyuncu.svg').read_text(encoding='utf8')
defs,body=rig.split('</defs>')
body,paw=body.split('<g id="arm">')
template=template.replace('CAT_FUR',defs.split('<defs>')[1]).replace('CAT_BODY',body).replace('CAT_PAW','<g id="arm">'+paw.split('</svg>')[0])
html=template.replace('DURATION',str(duration)).replace('CUTS',json.dumps(cuts)).replace('WORDS',json.dumps(words,ensure_ascii=False))
(out/'index.html').write_text(html,encoding='utf8')
print(cuts,duration,flash)