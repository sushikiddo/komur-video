"""Local, advisory measurements. Schema validation stays with storytelling et al.

These checks cannot judge whether a story is true, natural, funny or successful.
They expose observable signals so an operator can review them before production.
"""
from __future__ import annotations

from collections import Counter
import re

import narration
import storytelling
import tones

_FILLERS = ('işte', 'aslında', 'tam da bu noktada', 'ama asıl ilginç olan',
            'peki ya', 'vay be', 'hadi gelin', 'sonuç olarak')
_HOOK_GREETING = re.compile(r'^(?:selam|merhaba|herkese|bu\s+videoda|bugün\s+size|arkadaşlar)\b')
_CLAIMS = re.compile(
    r'\bben\s+(?:dün\s+)?(?:denedim|yaptım|kullandım|uğraştım|gördüm)\b'
    r'|\b(?:saatlerce uğraştım|biz denedik|test ettim)\b'
    r'|\b\d+(?:[.,]\d+)?\s*kat\b|%\s*\d+'
    r'|\b(?:kesin viral|kesin tutar|en doğal|kazanan (?:hook|açılış))\b'
)


def review(cfg) -> dict:
    """Return non-blocking pass/warn checks, scene notes and a speech estimate.

    Estimate assumes 150 displayed words/minute; it is not measured audio length.
    Missing optional fields in legacy drafts invite review, never invalidate them.
    """
    cfg = cfg if isinstance(cfg, dict) else {}
    raw_scenes = cfg.get('scenes')
    scenes = [s for s in raw_scenes if isinstance(s, dict)] if isinstance(raw_scenes, list) else []
    texts = [s.get('text') if isinstance(s.get('text'), str) else '' for s in scenes]
    counts = [len(narration.words(text)) for text in texts]
    checks, notes = [], []

    def note(scene, kind, message):
        notes.append({'scene': scene, 'kind': kind, 'message': message})

    def check(identifier, label, warned):
        checks.append({'id': identifier, 'label': label, 'state': 'warn' if warned else 'pass'})

    def sid(index):
        value = scenes[index].get('id')
        return value if isinstance(value, str) else str(index + 1)

    opening = counts[0] if counts else 0
    opening_warn = not 1 <= opening <= 16
    check('opening', f'Açılış: {opening} kelime (kısa açılış için 1–16)', opening_warn)
    if opening_warn:
        note(sid(0) if scenes else None, 'opening',
             f'İlk sahne {opening} kelime. Tek somut olayı kısa bir cümleyle açmayı gözden geçir; bu bir üslup önerisidir.')

    story = cfg.get('story')
    story = story if isinstance(story, dict) else {}
    promise = story.get('promise')
    payoff_id = story.get('payoff_scene')
    payoff = next((s for s in scenes if s.get('id') == payoff_id), None) if isinstance(payoff_id, str) else None
    promise_ok = (isinstance(promise, str) and bool(promise.strip()) and payoff is not None
                  and isinstance(payoff.get('text'), str) and bool(payoff['text'].strip()))
    check('promise_payoff', 'Vaat ve dolu cevap sahnesi bağlantısı', not promise_ok)
    note(payoff_id if payoff is not None else None, 'promise_payoff',
         'Vaat bir cevap sahnesine bağlı; cevabın gerçekten açılıştaki soruyu karşıladığını okuyarak kontrol et.'
         if promise_ok else 'Vaat/cevap bağlantısı tanımlı değil. Eski taslak için zorunlu değildir; açılışın cevabını elle kontrol et.')

    long_clauses = []
    for i, text in enumerate(texts):
        lengths = [len(narration.words(part)) for part in re.split(r'[.!?…;,:]+', tones.strip_tags(text)) if part.strip()]
        if lengths and max(lengths) > 24:
            long_clauses.append(i)
            note(sid(i), 'clauses', f'Noktalama arası en uzun parça {max(lengths)} kelime. Tek nefeste söylenmesini kontrol et; anlam değişiyorsa böl.')
    check('clauses', 'Noktalama arası parçalar en çok 24 kelime', bool(long_clauses))

    lowered = [narration.lower(tones.strip_tags(text)) for text in texts]
    repeated = [f for f in _FILLERS if sum(len(re.findall(r'\b' + re.escape(f) + r'\b', t)) for t in lowered) >= 2]
    starts = Counter(' '.join(re.findall(r'\w+', t)[:3]) for t in lowered if len(re.findall(r'\w+', t)) >= 3)
    formulas = [start for start, count in starts.items() if count >= 3]
    check('repetition', 'Tekrarlanan dolgu/geçiş ve sahne başlangıçları', bool(repeated or formulas))
    if repeated or formulas:
        note(None, 'repetition', 'Konuşmada tekrar: ' + ', '.join(repeated + formulas)
             + '. Olayı ilerletmiyorsa sadeleştir; gerekli tekrar/callback korunabilir.')

    def supported(scene):
        support = scene.get('support')
        if isinstance(support, dict) and support.get('kind') in ('diagram', 'image', 'video', 'animation'):
            return True
        stage = scene.get('stage')
        return (isinstance(stage, dict) and stage.get('prop') not in (None, 'none')
                and stage.get('action') in ('inspect', 'point', 'try', 'react', 'resolve'))

    important = [s for s in scenes if s.get('beat') in ('proof', 'reveal', 'payoff')]
    missing = [s for s in important if not supported(s)]
    visible_warn = bool(missing) or not any(supported(s) for s in scenes)
    check('visible_action', 'Önemli anlatımda eylem veya açıklayıcı destek', visible_warn)
    for scene in missing:
        note(scene.get('id'), 'visible_action', 'Bu önemli beat için ilgili görüntü veya nesnenin değişimi gösteren canlandırmasını gözden geçir. Arka plan ikonu tek başına açıklama sayılmaz.')
    if visible_warn and not missing:
        note(None, 'visible_action', 'Açıklayıcı destek veya nesneyle eylem görünmüyor. Eski taslak geçerlidir; önemli değişimi ses kapalıyken de anlaşılır kılmayı kontrol et.')

    import visuals
    if visuals.is_hybrid(cfg) and scenes:
        opening = re.split(r'[.!?…]', tones.strip_tags(texts[0]), maxsplit=1)[0]
        long_opening = len(narration.words(opening)) > 12
        check('hybrid_opening', 'İlk cümle yaklaşık beş saniye içinde', long_opening)
        if long_opening:
            note(sid(0), 'hybrid_opening', 'İlk cümle 12 kelimeyi geçiyor. Önce kapaktaki olayı göster, açıklamayı sonraya taşı.')
        absent = visuals.missing_images(cfg)
        check('hybrid_frames', 'Tam ekran çizimler hazır', bool(absent))
        for key in absent:
            note(key, 'hybrid_frames', 'Çizim eksik. Render öncesi görseli yeniden üret veya yerel görsel seç.')

    claims = []
    for i, text in enumerate(lowered):
        if _CLAIMS.search(text):
            claims.append(i)
            note(sid(i), 'truthfulness', 'Kişisel deneyim, ölçüm veya başarı iddiası sinyali var. Kaydı/kaynağı elle doğrula; yoksa iddiayı kaynakta doğrulanabilen bilgiyle sınırla. Bu kontrol doğruluğa karar vermez.')
    check('truthfulness', 'Kaynak gerektiren konuşma kalıpları', bool(claims))

    first_text = narration.lower(tones.strip_tags(texts[0])).lstrip(' \t\n\r"\'“”‘’') if texts else ''
    first_word_warn = bool(_HOOK_GREETING.match(first_text))
    check('hook_first_word', 'Açılış ilk kelimede konuya giriyor', first_word_warn)
    if first_word_warn:
        note(sid(0), 'hook_first_word',
             'İlk sahne selamlaşma veya giriş kalıbıyla başlıyor. Selamlaşma yerine ilk kelimede doğrudan konunun kendisiyle açmayı dene.')

    raw_hooks = cfg.get('hooks')
    hook_texts = [h.get('text') for h in raw_hooks if isinstance(h, dict) and isinstance(h.get('text'), str)] if isinstance(raw_hooks, list) else []
    ai_candidates = ([texts[0]] if texts else []) + hook_texts
    ai_signs_warn = any(
        '—' in tones.strip_tags(t) or 'arasındaki fark bu' in narration.lower(tones.strip_tags(t))
        for t in ai_candidates
    )
    check('hook_ai_signs', "Açılışta 'AI yazmış' işareti yok", ai_signs_warn)
    if ai_signs_warn:
        note(sid(0) if scenes else None, 'hook_ai_signs',
             "Açılışta veya alternatiflerde uzun tire (—) ya da 'arasındaki fark bu' kalıbı var. Daha doğal konuşma Türkçesiyle yaz.")

    if isinstance(raw_hooks, list) and raw_hooks:
        mechs = [h.get('mechanism') if isinstance(h, dict) else None for h in raw_hooks]
        valid_mechs = all(isinstance(m, str) and m in storytelling.MECHANISMS for m in mechs)
        unique_mechs = len(set(mechs)) == len(mechs)
        mech_warn = not (valid_mechs and unique_mechs)
        check('hook_mechanisms', 'Açılış alternatifleri farklı mekanizmalara dayanıyor', mech_warn)
        if mech_warn:
            note(None, 'hook_mechanisms',
                 'Açılış alternatiflerinin her birinde geçerli ve birbirinden farklı bir kanca mekanizması kullanmayı gözden geçir.')

    if scenes:
        last_clean = tones.strip_tags(texts[-1]).strip()
        sentences = [part.strip() for part in re.findall(r'[^.!?…]+[.!?…]*', last_clean) if part.strip()]
        last_sentence = sentences[-1] if sentences else ''
        last_lower = narration.lower(last_sentence)
        open_ended = (
            last_lower.rstrip(' \t\n\r"\'“”‘’').endswith('?')
            or bool(re.match(r'^(?:ama|fakat|peki)\b', last_lower.lstrip(' \t\n\r"\'“”‘’')))
        )
        too_long = len(narration.words(last_sentence)) > 12
        hook_text = ''
        if isinstance(raw_hooks, list) and raw_hooks:
            hook_idx = cfg.get('hook_index', 0)
            if type(hook_idx) is int and 0 <= hook_idx < len(raw_hooks):
                chosen = raw_hooks[hook_idx]
                if isinstance(chosen, dict) and isinstance(chosen.get('text'), str) and chosen['text'].strip():
                    hook_text = chosen['text']
        if not hook_text and len(scenes) > 1:
            hook_text = texts[0]
        end_words = set(re.findall(r'[^\W\d_]{4,}', last_lower))
        hook_words = set(re.findall(r'[^\W\d_]{4,}', narration.lower(tones.strip_tags(hook_text)))) if hook_text else set()
        repeats_hook = bool(end_words and hook_words and len(end_words & hook_words) / len(end_words) >= 0.6)
        ending_warn = open_ended or too_long or repeats_hook
        check('ending_closure', 'Kapanış tamamlanıyor', ending_warn)
        if ending_warn:
            note(sid(len(scenes) - 1), 'ending_closure',
                 'Kapanış yarım kalmış gibi: önce akıbeti (sonunda ne oldu) söyle, en son kısa ve tam bir yankı cümlesi kur; kancadaki cevabı tekrarlama, yeni soru açma.')

    note(None, 'estimate', 'Süre tahmini 150 kelime/dakika varsayar; dinlenmiş veya ölçülmüş ses değildir. Hazırlık kontrolleri doğallık, mizah ya da izlenme başarısı puanlamaz.')
    word_count = sum(counts)
    return {'checks': checks, 'notes': notes, 'word_count': word_count,
            'estimated_seconds': round(word_count / 2.5, 1)}
