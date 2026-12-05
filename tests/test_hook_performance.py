from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import channel
import engagement


def _cfg(slug, text):
    return {'slug': slug, 'scenes': [{'text': text}],
            'hooks': [{'text': 'Başka açılış', 'mechanism': 'bedel'},
                      {'text': 'Seçilen açılış', 'mechanism': 'merak-boslugu'}]}


def _remember(root, cfg):
    (root / 'v.mp4').write_bytes(b'video')
    return channel.remember_episode(root, cfg, {'ok': True, 'video': 'v.mp4'})


def test_episode_keeps_mechanism_of_the_opening_actually_used(tmp_path):
    assert _remember(tmp_path, _cfg('a', 'Seçilen açılış'))['mechanism'] == 'merak-boslugu'
    # Elle değiştirilmiş açılış hiçbir alternatife ait sayılmaz.
    assert 'mechanism' not in _remember(tmp_path, _cfg('b', 'Elle yazılmış'))


def _row(slug, views, platform='youtube', test='t1', **extra):
    return {'slug': slug, 'platform': platform, 'test_id': test, 'variant': 'x', 'views': views, **extra}


def test_mechanism_summary_counts_each_video_once_per_platform():
    records = [_row('a', 100, viewed_3s=10), _row('a', 300, test='t2', viewed_3s=150),
               _row('b', 100, viewed_3s=90), _row('a', 50, platform='tiktok'),
               _row('bilinmeyen', 999)]
    rows = engagement.by_mechanism(records, {'a': 'bedel', 'b': 'bedel'})
    youtube = next(r for r in rows if r['platform'] == 'youtube')
    assert (youtube['mechanism'], youtube['videos'], youtube['views']) == ('bedel', 2, 400)
    assert youtube['viewed_3s_rate'] == 240 / 400
    assert [r['videos'] for r in rows if r['platform'] == 'tiktok'] == [1]
