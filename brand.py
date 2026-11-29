"""Persistent channel identity, shared by generation and the studio; no bans."""
from __future__ import annotations

RECOMMENDED_WORLDS = ('gece', 'atolye', 'muze')


def visible_caption(value):
    """Production notes stay in metadata, never become the film's narration or labels."""
    if not isinstance(value,str):return ''
    import narration
    label=value.strip()
    normalized=narration.lower(label)
    if normalized.startswith(('açıklayıcı model','açıklayıcı benzetme','kurgusal hikâye modeli','görsel örnek')):
        return ''
    return label
IDENTITY = (
    "Kömür sıcak, meraklı bir kara kedidir. İzleyiciyle aynı olayı izler, ayrıntıya bakar, "
    "küçük bir deneme yapar ve sonucu anlaşılır kılar. Mizah yanlış adrese giden bir dosya "
    "ya da beklenmedik bir engel gibi olaydan doğar; ünlem ve espri kotası yoktur. "
    "Yapılmamış bir deneyi kişisel anısıymış gibi anlatmaz. Kolay açıklamayı hemen kabul etmez; "
    "izleyicinin aklına gelecek itirazı somut ayrıntıyla sınar. İnsanların acısını espri veya "
    "şaşkınlık gösterisine çevirmez. Anlatımda dikkatini çeken şeyi gösterir, duyguyu dayatmaz."
)


def recommended_worlds() -> list[str]:
    """Return advisory existing IDs; recent use never removes an option."""
    return list(RECOMMENDED_WORLDS)


def summary() -> dict:
    return {
        'name': 'Kömür',
        'identity': IDENTITY,
        'recommended_worlds': recommended_worlds(),
        'world_policy': 'Üç tanınabilir ana görünüm önerilir; 29 dünya seçilebilir. Son kullanım yasak değildir.',
    }


def training_context(root=None) -> str:
    base = (
        'Kanal kimliği\n' + IDENTITY + '\n'
        'Üç tanınabilir ana görünüm: gece (sakin merak ve açıklama), '
        'atolye (deneme, nesne ve neden-sonuç), muze (inceleme, karşılaştırma ve keşif). '
        'Bunlar öneridir, zorunlu seçim veya konu sınırlaması değildir. '
        'Verilen 29 dünya kullanılabilir; son kullanıldı işareti bir yasak değildir. '
        'Konuya iyi gelen görünümü tekrar kullanabilirsin. Her yeni konu için rastgele yeni stil seçme; '
        'seri, anlatım style ve görsel world ayrı kararlardır. '
        'Aynı Kömür, okunur başlıklar ve ölçülü hareket kanal kimliğini taşır. '
        'Görsel, süs olarak konu adı tekrarlamak yerine olayda neyin değiştiğini göstersin.'
        '\nGörsel anlatım tercihi: izleyici somut olayı görsün. Gerçek görüntü, gerçekçi canlandırma '
        'veya nesnenin gerçekten eylem yaptığı animasyon kullan. Her hikâyeye aynı dosya/kutu, '
        'nokta-ok şeması veya durağan ikon koyma. "Açıklayıcı model", "görsel örnek", '
        '"bu modele bakalım" gibi üretim ifadelerini konuşma, başlık ve caption içine yazma. '
        'Kaynak ve canlandırma bilgisi post.description ile medya metadata alanlarında bulunur; '
        'üretilmiş bir sahneyi gerçek arşiv kaydı diye sunma. Yerel image/video desteklerinde '
        'presentation:"scene" seçerek görseli geniş sahne olarak göster. Görsel yoksa yalnız '
        'visual_plan ile konuya özel canlandırma hazırla; uydurma dosya yolu yazma.'
        '\nYeni sahnede ilgili yerel kayıt yoksa visual_plan yaz: mode realistic veya animation, '
        'somut olay prompt ve konuya özel katmanlı animation. Sistem gerçekçi görseli otomatik '
        'hazırlar; servis yoksa aynı plandaki hareketli çizimi kullanır. Sıradan stage veya '
        'nokta-ok şeması yeni sahnenin visual_plan alanını yerine geçmez.'
        '\nSomut nesne seçimi: stage.prop eski rocket/wall/lamp/phone/file/box/balloon/none '
        'yanında battery (pil/devre), magnet (mıknatıs/demir), gear (birbirine geçen dişliler), '
        'scale (iki kefeli terazi), globe (Dünya modeli) olabilir. Elektriği pilin devresiyle, '
        'çekimi mıknatısın yaklaştırdığı demirle, aktarımı iki dişlinin zıt dönüşüyle göster; '
        'her konuya aynı dosya/kutu nesnesini yapıştırma. support.model için circuit (açık/kapalı devre), '
        'orbit (merkez/uydu), balance (kefelerdeki fark), network (düğümler arası mesaj) da vardır; '
        'bunlar açıklayıcı modellerdir, gerçek deney/kayıt diye sunulmaz.'
        '\nSüreklilik: aynı gerçek sahne nesnesi için ardışık stage.object_id aynı kısa küçük '
        'harf/tireli kimlik olsun (en fazla 48 karakter). Açılmış lamba veya kutu sonraki sahnede '
        'kendiliğinden kapanmaz. Yeni denemeye gerçekten dönülüyorsa stage.reset:true yaz ve metinde '
        'sebebini açıkla. Aynı nesnede set/prop değiştirirken bunu sahne geçişi olarak gerekçelendir. '
        'Kadrajı sonuca bakmak için yaklaştır; shot değişiminde stage.camera_reason (en fazla '
        '200 karakter) alanına izleyicinin neyi göreceğini yaz. Hareketin nedeni nesneyle temas, '
        'görünür değişiklik veya Kömürün buna tepkisi olsun. at_word teması, reveal_word sonucu '
        'taşıyan konuşma kelimesidir; pozu bu kelimelerle eşleştir.'
        '\nYeni ses tasarımı isteğe bağlıdır: kökte sound_design:{"enabled":true}. '
        'Bir düşüncenin sessizce anlaşılacağı aralık için sahnede sound:{"quiet":true}; '
        'görünür düğme/temas varsa accent:"contact", gerçekten sonuç/roket girişi varsa '
        'accent:"reveal" eklenebilir. at_word ile sesin kelime numarası belirtilebilir. '
        'Her kesime efekt koyma. Ambiyans yalnız gerçekten içe aktarılmış yerel MP3/WAV/M4A '
        'varsa sound_design.ambience:{"src":"assets/support/...","volume_db":-32} ile seçilir; '
        'dosya veya kaynak kaydı uydurma. quiet aralığında müzik/ambiyans geri çekilir, '
        'anlatıcı sesi değiştirilmez. Eski videoya sound_design eklenmedikçe eski ses yolu korunur.'
    )
    if root is not None:
        import channel
        base += '\n\n' + channel.context(root)
        import json,media_store
        media=[m for m in media_store.library(root) if m['kind'] in ('image','video')]
        if media:
            base+='\n\nKullanılabilir yerel görseller (yalnız gerçekten aynı konuyu destekliyorsa seç):\n'
            base+='\n'.join(json.dumps({k:m[k]for k in ('path','name','kind','source','credit','license')},ensure_ascii=False) for m in media[-16:])
    return base
