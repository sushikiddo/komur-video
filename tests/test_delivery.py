import json
from pathlib import Path
import subprocess
import pytest
import delivery


def timed():
    return {'slug':'15-test','title':'Bir örnek','scenes':[{'id':'one','text':'Bir <örnek> & soru.',
        'wt':[('Bir',0,.3),('<örnek>',.4,.8),('&',.85,.9),('soru.',1,1.4)],'start':0,'speech':1.4,'dur':2}],
        'delivery':{'platform':'shorts','clean':True,'subtitles':True}}


def test_srt_vtt_keep_exact_words_and_escape_vtt_markup():
    srt,vtt=delivery.subtitles(timed())
    assert '00:00:00,000 --> 00:00:02,000' in srt and '<örnek>' in srt
    assert vtt.startswith('WEBVTT\n') and '&lt;örnek&gt;' in vtt and '&amp;' in vtt


def test_platform_contract_and_validation_are_explicit():
    assert set(delivery.PROFILES)=={'universal','shorts','reels','tiktok'}
    assert not delivery.validate(timed())
    cfg=timed();cfg['delivery']['platform']='evil'
    assert delivery.validate(cfg)
    cfg=timed();cfg['delivery']['clean']='false'
    assert delivery.validate(cfg)


def test_manifest_and_approval_are_bound_to_real_output_hash(tmp_path):
    out=tmp_path/'out';out.mkdir();video=out/'15-test.mp4';video.write_bytes(b'video')
    cfg=timed();manifest=delivery.register(tmp_path,out,cfg,{'video':video},{'errors':[],'warnings':[]})
    assert not manifest['approved']
    assert delivery.resolve(tmp_path,out,manifest['id'],video.name)==video
    with pytest.raises(ValueError):delivery.approve(tmp_path,out,manifest['id'],'0'*64,True,True)
    assert delivery.approve(tmp_path,out,manifest['id'],manifest['sha256'],True,True)['approved']
    video.write_bytes(b'replaced')
    stale=delivery.list_outputs(tmp_path,out)[0]
    assert not stale['approved'] and stale['stale'] and not stale['ok']
    assert 'video_url' not in stale
    assert delivery.resolve(tmp_path,out,manifest['id'],video.name) is None
    for name in ('../.env','..%2F.env','not-listed.txt'):
        assert delivery.resolve(tmp_path,out,manifest['id'],name) is None


def test_quality_check_reads_real_finished_media_and_reports_missing_audio(tmp_path):
    video=tmp_path/'silent.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','color=c=black:s=1080x1920:r=30:d=0.5',
                    '-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p',str(video)],check=True)
    report=delivery.inspect(video,.5)
    assert report['errors'] and any('ses' in e.lower() for e in report['errors'])


def test_missing_or_corrupt_media_is_not_a_success(tmp_path):
    report=delivery.inspect(tmp_path/'absent.mp4',2)
    assert report['errors']
