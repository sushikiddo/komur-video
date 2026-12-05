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


NUMBER = {'id': 'n', 'start': 2, 'dur': 8, 'speech': 7.5, 'text': 'Kırk yedi bin kayıt.', 'head': ['KAYIT', 'SAYISI'],
          'visual': 'number', 'number': {'value': 47000, 'unit': 'kayıt', 'label': 'Günde okunan'}}


def test_number_text_keeps_decimals_and_groups_thousands():
    assert build.number_text(5.6, 5.6) == '5,6'
    assert build.number_text(47000, 47000) == '47.000'
    assert build.number_text(1947, 1947) == '1947'
    assert build.number_text(10, 3.0) == '3'


def test_number_html_and_count_up_js():
    h = build.visual_html(NUMBER)
    assert 'Günde okunan' in h and 'class="num-value">0<' in h  # sayım 0'dan başlar
    js = build.scene_js(copy.deepcopy(NUMBER), build.worlds.get(None))
    assert 'v: 47000' in js and '.num-value' in js
    # Render kare kare atlar (seek); GSAP o sırada onUpdate'i bastırır, sayaç 0'da kalır.
    assert 'onUpdate' not in js and 'modifiers' in js
    assert 'color: var(--card-ink' in build.NUMBER_CSS


def test_number_validation():
    assert check_scenes._number_errors('s', NUMBER['number']) == []
    for bad in (None, {'value': -1, 'label': 'a'}, {'value': '5', 'label': 'a'}, {'value': 5, 'label': ''},
                {'value': 5, 'label': 'a', 'unit': 'x' * 13}):
        assert check_scenes._number_errors('s', bad), bad


def test_image_quota_message_names_reset_time():
    import visuals
    out = 'ResourceExhausted (HTTP 429): image generation quota exceeded — Your quota will reset after 2h30m51s.'
    assert visuals._quota_message(out) == 'Gemini görsel kotası doldu (yaklaşık 2h30m51s sonra sıfırlanır)'
    assert visuals._quota_message('{"path": "x.png"}') is None
    assert 'kotası doldu' in visuals._failure_note(visuals.ImageQuotaError('Gemini görsel kotası doldu'))
    assert visuals._failure_note(ValueError('x')).startswith('Gemini görsel servisi kullanılamadı')


def test_chain_and_number_cards_win_over_automatic_support():
    anim = {'kind': 'animation', 'art': {'background': '#000', 'layers': []}, 'presentation': 'scene'}
    cfg = {'scenes': [
        {**copy.deepcopy(CHAIN), 'layout': 'ust', 'support': copy.deepcopy(anim)},
        {**copy.deepcopy(NUMBER), 'layout': 'kart', 'support': copy.deepcopy(anim)},
        {**copy.deepcopy(CHAIN), 'id': 'sin', 'layout': 'sinema', 'support': copy.deepcopy(anim)},
    ]}
    build.cards_over_support(cfg)
    chain, number, cinema = cfg['scenes']
    assert 'support' not in chain and 'support' not in number
    assert 'support' in cinema  # sinemada kart yok, görsel kalır
    markup = build.scene_html(chain, build.worlds.get(None))
    assert 'with-support' not in markup and 'class="chain-step"' in markup


def test_ust_layout_keeps_side_margins_and_card_subtitle_clears_head(tmp_path):
    assert 'padding: 200px 90px 0' in build.ENGINE_CSS
    scene={**copy.deepcopy(CHAIN),'layout':'ust','start':0,'dur':4,'speech':3}
    cfg={'title':'T','slug':'t','scenes':[scene,{**copy.deepcopy(CHAIN),'id':'sin','layout':'sinema','start':4,'dur':4,'speech':3,
                           'support':{'kind':'image','src':'x.png','alt':'x','presentation':'scene'}}]}
    (tmp_path/'.build').mkdir()
    build.build_html(cfg,8,output_root=tmp_path)
    page=(tmp_path/'index.html').read_text(encoding='utf-8')
    assert 'class="clip sub card-sub"' in page and '.sub.card-sub' in page
