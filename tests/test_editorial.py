from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_review_reports_facts_and_never_fabricates_winners_or_naturalness():
    import editorial
    draft = {'scenes': [{'id': 'a', 'text': '[curious] Dosya açık. Cevap yanlış.'}]}
    before = deepcopy(draft)
    result = editorial.review(draft)
    assert result['word_count'] == 4
    assert result['estimated_seconds'] == 1.6
    assert draft == before
    assert all(c['state'] in ('pass', 'warn') for c in result['checks'])
    assert all(set(c) == {'id', 'label', 'state'} for c in result['checks'])
    assert all(set(n) == {'scene', 'kind', 'message'} for n in result['notes'])
    assert not {'score', 'winner', 'naturalness', 'viral', 'ready'} & result.keys()
    assert any(n['kind'] == 'estimate' and 'tahmin' in n['message'].lower() for n in result['notes'])


def test_review_flags_long_opening_clause_repeated_filler_and_unverified_claims():
    import editorial
    text = ' '.join(['kelime'] * 30) + '.'
    draft = {'scenes': [{'id': 'a', 'text': text},
                        {'id': 'b', 'text': 'İşte ben dün denedim ve 10 kat hızlandım.'},
                        {'id': 'c', 'text': 'İşte bu hook kesin viral olur.'}]}
    result = editorial.review(draft)
    checks = {c['id']: c['state'] for c in result['checks']}
    for key in ('opening', 'clauses', 'repetition', 'truthfulness'):
        assert checks[key] == 'warn'
    assert any(n['scene'] == 'b' and n['kind'] == 'truthfulness' for n in result['notes'])
    assert any(n['scene'] == 'c' and n['kind'] == 'truthfulness' for n in result['notes'])


def test_review_recognizes_linked_payoff_and_visible_action_without_icon_quota():
    import editorial
    draft = {'story': {'promise': 'Dosya neden görünmüyor?', 'payoff_scene': 'son'},
             'scenes': [{'id': 'ilk', 'text': 'Dosya açık. Peki neden görünmüyor?', 'beat': 'hook'},
                        {'id': 'son', 'text': 'Dosya bağlamın dışında.', 'beat': 'callback',
                         'stage': {'set': 'desk', 'prop': 'file', 'action': 'resolve',
                                   'emotion': 'pleased', 'shot': 'close'}}]}
    checks = {c['id']: c['state'] for c in editorial.review(draft)['checks']}
    assert checks['promise_payoff'] == checks['visible_action'] == 'pass'
    draft['story']['payoff_scene'] = 'yok'
    assert next(c for c in editorial.review(draft)['checks'] if c['id'] == 'promise_payoff')['state'] == 'warn'


def test_legacy_or_malformed_draft_gets_advice_not_validation_failure():
    import editorial
    for draft in ({}, None, {'scenes': [None, {'id': 'a', 'text': None}]}, {'scenes': 'bad'}):
        result = editorial.review(draft)
        assert 'errors' not in result and result['word_count'] == 0
    old = {'scenes': [{'id': 's', 'text': 'Açık dosya burada.'}]}
    result = editorial.review(old)
    assert any(n['kind'] == 'promise_payoff' for n in result['notes'])
    assert all(c['state'] in ('pass', 'warn') for c in result['checks'])


def test_support_diagram_counts_as_visible_support_but_bg_alone_does_not():
    import editorial
    scene = {'id': 'proof', 'beat': 'proof', 'text': 'Dosya burada.', 'bg': 'file'}
    assert next(c for c in editorial.review({'scenes': [scene]})['checks'] if c['id'] == 'visible_action')['state'] == 'warn'
    scene['support'] = {'kind': 'diagram', 'model': 'boundary', 'alt': 'Dosya dışarıda.'}
    assert next(c for c in editorial.review({'scenes': [scene]})['checks'] if c['id'] == 'visible_action')['state'] == 'pass'


def test_review_counts_filler_repetition_inside_one_scene():
    import editorial
    result = editorial.review({'scenes': [{'id': 'a', 'text': 'İşte dosya. İşte cevap.'}]})
    assert next(c for c in result['checks'] if c['id'] == 'repetition')['state'] == 'warn'


def test_resolved_topic_animation_counts_as_visible_action_without_mutating_draft():
    import editorial
    draft = {'scenes': [{'id': 'result', 'beat': 'reveal', 'text': 'Kül kraterden yükselir.',
                        'support': {'kind': 'animation', 'alt': 'Kraterden yükselen kül.'}}]}
    before = deepcopy(draft)
    checks = {c['id']: c['state'] for c in editorial.review(draft)['checks']}
    assert checks['visible_action'] == 'pass'
    assert draft == before


def test_unresolved_visual_plan_is_not_yet_visible_evidence():
    import editorial
    draft = {'scenes': [{'id': 'result', 'beat': 'reveal', 'text': 'Kül kraterden yükselir.',
                        'visual_plan': {'mode': 'realistic', 'prompt': 'Kraterden yükselen kül.'}}]}
    checks = {c['id']: c['state'] for c in editorial.review(draft)['checks']}
    assert checks['visible_action'] == 'warn'


def test_review_flags_greeting_opening_and_ai_signs_in_hooks():
    import editorial
    greeting = {'scenes': [{'id': 'ilk', 'text': '[excited] Merhaba arkadaşlar bugün buna bakalım.'}]}
    res = editorial.review(greeting)
    checks = {c['id']: c['state'] for c in res['checks']}
    assert checks['hook_first_word'] == 'warn'
    assert checks['hook_ai_signs'] == 'pass'
    assert any(n['scene'] == 'ilk' and n['kind'] == 'hook_first_word' for n in res['notes'])

    em_dash = {
        'scenes': [{'id': 'ilk', 'text': 'Dosya açık ama cevap yanlış.'}],
        'hooks': [
            {'label': 'A', 'mechanism': 'ters-hukum', 'text': 'Dosya açık — cevap yanlış.', 'head': ['A', 'B']},
            {'label': 'B', 'mechanism': 'bedel', 'text': 'Her gün zaman kaybediyorsun.', 'head': ['C', 'D']},
        ],
    }
    res_dash = editorial.review(em_dash)
    checks_dash = {c['id']: c['state'] for c in res_dash['checks']}
    assert checks_dash['hook_first_word'] == 'pass'
    assert checks_dash['hook_ai_signs'] == 'warn'

    phrase = {'scenes': [{'id': 'ilk', 'text': 'Hız ile kalite ARASINDAKİ FARK BU.'}]}
    checks_phrase = {c['id']: c['state'] for c in editorial.review(phrase)['checks']}
    assert checks_phrase['hook_ai_signs'] == 'warn'


def test_review_checks_hook_mechanisms_when_hooks_present():
    import editorial
    no_hooks = {'scenes': [{'id': 'ilk', 'text': 'Dosya açık ama cevap yanlış.'}]}
    assert 'hook_mechanisms' not in {c['id'] for c in editorial.review(no_hooks)['checks']}

    base_hooks = [
        {'label': 'A', 'mechanism': 'ters-hukum', 'text': 'Dosya açık.', 'head': ['A', 'B']},
        {'label': 'B', 'mechanism': 'merak-boslugu', 'text': 'Bir parça gizli.', 'head': ['C', 'D']},
        {'label': 'C', 'mechanism': 'bedel', 'text': 'Her yedekte iki kopya.', 'head': ['E', 'F']},
    ]
    good = {'scenes': [{'id': 'ilk', 'text': 'Dosya açık.'}], 'hooks': base_hooks}
    assert {c['id']: c['state'] for c in editorial.review(good)['checks']}['hook_mechanisms'] == 'pass'

    missing = {'scenes': [{'id': 'ilk', 'text': 'Dosya açık.'}],
               'hooks': [base_hooks[0], {k: v for k, v in base_hooks[1].items() if k != 'mechanism'}, base_hooks[2]]}
    assert {c['id']: c['state'] for c in editorial.review(missing)['checks']}['hook_mechanisms'] == 'warn'

    repeated = {'scenes': [{'id': 'ilk', 'text': 'Dosya açık.'}],
                'hooks': [base_hooks[0], {**base_hooks[1], 'mechanism': 'ters-hukum'}, base_hooks[2]]}
    assert {c['id']: c['state'] for c in editorial.review(repeated)['checks']}['hook_mechanisms'] == 'warn'


def test_review_flags_ending_closure_question_and_hook_repetition():
    import editorial
    question = {
        'scenes': [
            {'id': 'ilk', 'text': 'Pompeii fırınında taşlaşmış bir somun bulundu.'},
            {'id': 'son', 'text': '[curious] Fırın mühürlendi. Peki bu ekmek neden bozulmadı?'},
        ],
    }
    res_q = editorial.review(question)
    checks_q = {c['id']: c['state'] for c in res_q['checks']}
    assert checks_q['ending_closure'] == 'warn'
    assert any(n['scene'] == 'son' and n['kind'] == 'ending_closure' for n in res_q['notes'])

    repeated_hook = {
        'hook_index': 1,
        'hooks': [
            {'label': 'A', 'mechanism': 'ters-hukum', 'text': 'Bambaşka bir giriş.'},
            {'label': 'B', 'mechanism': 'merak-boslugu', 'text': 'Pompeii fırınındaki ekmek iki bin yıl bozulmadan kaldı.'},
        ],
        'scenes': [
            {'id': 'ilk', 'text': 'Açılış cümlesi farklı.'},
            {'id': 'son', 'text': 'Fırın açıldı. Pompeii fırınındaki ekmek bozulmadan kaldı.'},
        ],
    }
    res_rep = editorial.review(repeated_hook)
    checks_rep = {c['id']: c['state'] for c in res_rep['checks']}
    assert checks_rep['ending_closure'] == 'warn'
    assert any(n['scene'] == 'son' and n['kind'] == 'ending_closure' for n in res_rep['notes'])


def test_review_passes_short_fresh_ending_closure_and_skips_without_scenes():
    import editorial
    good = {
        'scenes': [
            {'id': 'ilk', 'text': 'Pompeii fırınında iki bin yıllık taşlaşmış ekmek bulundu.'},
            {'id': 'son', 'text': '[calm] Fırın küle gömüldü. Bugün o ekmek, bir uyarı olarak anılıyor.'},
        ],
    }
    res_good = editorial.review(good)
    checks_good = {c['id']: c['state'] for c in res_good['checks']}
    assert checks_good['ending_closure'] == 'pass'
    assert not any(n['kind'] == 'ending_closure' for n in res_good['notes'])

    for empty in ({}, {'scenes': []}):
        res_empty = editorial.review(empty)
        assert 'ending_closure' not in {c['id'] for c in res_empty['checks']}
