"""Prepare two independent HyperFrames films from existing takes, without API calls."""
import json
import sys
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np

base = Path(__file__).resolve().parent
root = base.parents[1]
rate = 44100


def mix(name, out, words):
    # Leave space between the answer and the realization, without stretching the voice.
    # Identical instrumentation, distinct cadences. Keep the voice in front.
    pcm = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(base/f'{name}.mp3'),
                                   '-ar', str(rate), '-ac', '1', '-f', 'f32le', '-'])
    voice = np.frombuffer(pcm, '<f4')
    if name == 'C':
        for index, pause in [(57, .42), (53, .52), (15, .28)]:
            split = round(rate*(words[index]['s']-.10))
            voice = np.insert(voice, split, np.zeros(round(pause*rate)))
            for word in words[index:]:
                for field in ('s', 'e'):
                    word[field] = round(word[field]+pause,3)
    length = round(words[-1]['e']+1.64, 2)
    n = round(length*rate)
    stem = np.zeros((n, 2))
    start = int(.16*rate)
    stem[start:start+len(voice)] = voice[:, None] * (.80/np.max(abs(voice)))
    track = np.zeros_like(stem)
    def key(at, pitch, gain, pan=.0):
        pos = round(at*rate)
        if pos >= n:
            return
        t = np.arange(min(n-pos, rate*6))/rate
        phase = 2*np.pi*t*440*2**((pitch-69)/12)
        signal = np.sin(phase)+.27*np.sin(phase*2.001)*np.exp(-t*2)+.1*np.sin(phase*3.002)
        signal *= (1-np.exp(-t*48))*np.exp(-t*.84)
        track[pos:pos+len(t)] += (gain*signal)[:, None]*[1-pan, 1+pan]
    chords = [(50,57,65,69),(46,53,62,65),(41,48,60,64),(48,55,62,67)]
    if name == 'C':
        for index, chord in [(15,0),(19,2),(26,3),(33,1),(39,2),(45,0),(60,2)]:
            at = words[index]['s']+.16
            for j,pitch in enumerate(chords[chord]):
                key(at+[0,.15,.48,1.07][j],pitch,[.028,.014,.021,.014][j],(-1)**j*.24)
        # Distant ferry whistle, gently dying away under the first line.
        sec = np.arange(2*rate)/rate
        horn = np.sin(np.pi*sec/2)**2 * (.005*np.sin(2*np.pi*147*sec)+.003*np.sin(2*np.pi*220*sec))
        track[:len(sec)] += horn[:,None]
    for bar in range(0 if name=='C' else 9):
        at = .15+3.63*bar
        if bar == 7:
            continue
        chord = chords[(bar+(name=='B')*2)%4]
        for j, pitch in enumerate(chord):
            key(at + [.0,.075,.67,1.26][j], pitch, [.024,.014,.022,.016][j], (-1)**j*.27)
        if bar%2==1:
            key(at+2.3, chord[2]+12, .009, .3)
    key(words[-2]['s']+.2, 69 if name=='A' else 65, .021)
    track[-2*rate:] *= np.linspace(1, 0, 2*rate)[:, None]
    with wave.open(str(out/'mix.wav'), 'wb') as w:
        w.setparams((2,2,rate,0,'NONE',''))
        w.writeframes((np.clip(stem+track,-.99,.99)*32767).astype('<i2').tobytes())


    return length


for name in (sys.argv[1:] or list('ABC')):
    if name not in ('A','B','C'):
        raise ValueError(name)
    folder = root/'.build'/'dostluk'/name
    folder.mkdir(parents=True, exist_ok=True)
    words = json.loads((base/f'{name}.json').read_text(encoding='utf8'))
    assert [w['w'] for w in words] == (base/f'{name}.txt').read_text(encoding='utf8').split()
    length = mix(name, folder, words)
    for image in (['sabah.png','canta.png'] if name=='C' else ['vapur.png','canta.png']):
        shutil.copy(base/image, folder)
    shutil.copy(root/'assets/vendor/gsap-3.15.0.min.js', folder)
    html = (base/'story.html.in').read_text(encoding='utf8')
    html = html.replace('@NAME@',name).replace('@LEN@',str(length)).replace('@WORDS@',json.dumps(words,ensure_ascii=False))
    (folder/'index.html').write_text(html, encoding='utf8')
    print(name, length)