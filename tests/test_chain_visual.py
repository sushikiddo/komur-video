import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import build
import check_scenes

CHAIN = {'id': 'c', 'start': 2, 'dur': 8, 'speech': 7.5, 'text': 'Güve röleye girdi.', 'head': ['NEDEN', 'ZİNCİR'],
         'visual': 'chain', 'steps': ['Güve röleye girdi', 'Röle kısa devre yaptı', 'Bilgisayar durdu']}


def test_chain_html_has_every_step_and_arrows_between():
    h = build.visual_html(CHAIN)
    assert h.count('class="chain-step"') == 3 and h.count('class="chain-arrow"') == 2
    assert 'Röle kısa devre yaptı' in h


def test_chain_js_reveals_steps_in_order():
    js = build.scene_js(copy.deepcopy(CHAIN), build.worlds.get(None))
    at = [float(x.split('}, ')[-1].rstrip(');')) for x in js.split('\n') if '.chain-step:nth-of-type' in x]
    assert len(at) == 3 and at == sorted(at)


def test_chain_cue_times_follow_spoken_words():
    s = copy.deepcopy(CHAIN)
    s['wt'] = [('Güve', 2.5, 2.8), ('Röle', 4.0, 4.3), ('Bilgisayar', 6.0, 6.5)]
    s['cues'] = ['güve', 'röle', 'bilgisayar']
    assert build.item_times(s, 3, 2, 7.5) == [2.35, 3.85, 5.85]


def test_chain_needs_three_to_five_short_steps():
    for steps in (['a', 'b'], ['a'] * 6, ['a', 'b', ''], ['a', 'b', 'x' * 29], 'abc'):
        s = copy.deepcopy(CHAIN); s['steps'] = steps
        assert any("'chain'" in e for e in check_scenes._chain_errors('s', s['steps'])), steps
    assert check_scenes._chain_errors('s', CHAIN['steps']) == []
