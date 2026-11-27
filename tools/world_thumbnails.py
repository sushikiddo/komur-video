"""Prepare actual world compositions for static picker thumbnails; no TTS.

Run python tools/world_thumbnails.py. HTMLs/fonts are written to
.build/world-thumbnails for browser capture at 2 seconds. Ship 270x480 WebP
captures as app/static/worlds/<world id>.webp. Root scenes/audio stay untouched.
"""
import sys
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
import build
import worlds


def main():
    folder=ROOT/'.build/world-thumbnails'
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'.build').mkdir(exist_ok=True)
    shutil.copytree(ROOT/'assets/fonts',folder/'assets/fonts',dirs_exist_ok=True)
    original_root,original_tmp=build.ROOT,build.TMP
    try:
        build.ROOT=folder;build.TMP=folder/'.build'
        for world in worlds.WORLDS.values():
            scene={'id':'ornek','head':[world.name.upper(),'KÖMÜR ANLATIYOR'],
                   'visual':'ask','ask':'Küçük bir fikir…','note':'Bir hikâyeye dönüşür.',
                   'text':'Küçük bir fikir bir hikâyeye dönüşür.', 'say':'Küçük bir fikir bir hikâyeye dönüşür.',
                   'start':0,'dur':4,'speech':3.5,'wt':[]}
            build.build_html({'title':world.name,'slug':'world-preview','world':world.id,'scenes':[scene]},4)
            (folder/'index.html').replace(folder/f'{world.id}.html')
    finally:
        build.ROOT,build.TMP=original_root,original_tmp
    print(f'{len(worlds.WORLDS)} world compositions: {folder}')


if __name__=='__main__':main()
