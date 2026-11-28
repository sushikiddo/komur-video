import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_profile_persists_explicit_listening_and_never_reuses_take_in_prompt(tmp_path):
    import channel
    from app import core
    assert channel.profile(tmp_path)['listened'] is False
    ref = {'request_key': 'a' * 64, 'id': '1' * 32}
    value = channel.save_profile(tmp_path, {'personality': 'Soruyu deneyerek aç.',
        'voice_notes': 'Son kelimeyi yutma.', 'listened': True, 'favourite': ref,
        'favourite_notes': 'Sakin ve açık bitiriş.'})
    assert value['listened'] is True and channel.profile(tmp_path)['favourite'] == ref
    prompt = core.writer_prompt('Yeni metin', 15, [], '{brandguide}', root=tmp_path)
    assert 'Soruyu deneyerek aç.' in prompt and 'Son kelimeyi yutma.' in prompt
    assert 'Sakin ve açık bitiriş.' in prompt and '1' * 32 not in prompt
    channel.save_profile(tmp_path, {'name': 'Kömür'})
    assert channel.profile(tmp_path)['listened'] is True
    channel.save_profile(tmp_path, {'favourite': {'request_key': 'b' * 64, 'id': '2' * 32}})
    assert channel.profile(tmp_path)['listened'] is False


@pytest.mark.parametrize('bad', [{'listened': 'yes'}, {'identity': 'x' * 4001},
    {'favourite': {'request_key': 'a' * 64, 'id': '../escape'}}, {'unexpected': True}])
def test_invalid_profile_update_preserves_saved_profile(tmp_path, bad):
    import channel
    old = channel.save_profile(tmp_path, {'personality': 'Meraklı'})
    with pytest.raises(ValueError):
        channel.save_profile(tmp_path, bad)
    assert channel.profile(tmp_path) == old


def test_only_real_completed_outputs_enter_deduplicated_episode_memory(tmp_path):
    import channel
    cfg = {'slug': '15-isik', 'title': 'Işık deneyi', 'scenes': [
        {'id': 'a', 'text': 'Kömür lambayı açtı.', 'stage': {'set': 'desk', 'prop': 'lamp', 'action': 'try'}},
        {'id': 'b', 'text': 'Işık dosyayı ortaya çıkardı.', 'beat': 'payoff'}]}
    assert channel.remember_episode(tmp_path, cfg, {'ok': False}) is None
    assert channel.remember_episode(tmp_path, cfg, {'ok': True, 'output': 'missing.mp4'}) is None
    (tmp_path/'out.mp4').write_bytes(b'real-render-for-unit-test')
    record = channel.remember_episode(tmp_path, cfg, {'ok': True, 'output': 'out.mp4'})
    channel.remember_episode(tmp_path, cfg, {'ok': True, 'output': 'out.mp4'})
    assert len(channel.episodes(tmp_path)) == 1
    assert record['props'] == ['lamp'] and record['title'] == cfg['title']
    context = channel.context(tmp_path)
    assert 'lambayı açtı' in context and 'dosyayı ortaya çıkardı' in context
    assert 'Başarılı' in context and channel.profile(tmp_path)['listened'] is False


def test_channel_store_rejects_symlink_escape(tmp_path):
    import channel
    outside = tmp_path/'elsewhere'
    outside.mkdir()
    try:
        (tmp_path/'.studio').symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip('Symlink privilege unavailable')
    with pytest.raises(ValueError):
        channel.save_profile(tmp_path, {'name': 'Other'})
    assert list(outside.iterdir()) == []


def test_episode_output_directory_must_be_explicitly_trusted(tmp_path):
    import channel
    project=tmp_path/'project';project.mkdir()
    outputs=tmp_path/'videos';outputs.mkdir()
    video=outputs/'15-isik.mp4';video.write_bytes(b'real output')
    cfg={'slug':'15-isik','title':'Işık','scenes':[]}
    manifest={'ok':True,'video':str(video)}
    assert channel.remember_episode(project,cfg,manifest) is None
    assert channel.remember_episode(project,cfg,manifest,output_root=outputs)['video']=='15-isik.mp4'
    manifest['sha256']='0'*64
    with pytest.raises(ValueError):
        channel.remember_episode(project,cfg,manifest,output_root=outputs)
    assert len(channel.episodes(project))==1
