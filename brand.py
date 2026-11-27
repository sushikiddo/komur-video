"""Persistent channel identity, shared by generation and the studio; no bans."""
from __future__ import annotations

RECOMMENDED_WORLDS = ('gece', 'atolye', 'muze')
IDENTITY = (
    "Kömür sıcak, meraklı bir kara kedidir. İzleyiciyle aynı olayı izler, ayrıntıya bakar, "
    "küçük bir deneme yapar ve sonucu anlaşılır kılar. Mizah yanlış adrese giden bir dosya "
    "ya da beklenmedik bir engel gibi olaydan doğar; ünlem ve espri kotası yoktur. "
    "Yapılmamış bir deneyi kişisel anısıymış gibi anlatmaz."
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


def training_context() -> str:
    return (
        'Kanal kimliği\n' + IDENTITY + '\n'
        'Üç tanınabilir ana görünüm: gece (sakin merak ve açıklama), '
        'atolye (deneme, nesne ve neden-sonuç), muze (inceleme, karşılaştırma ve keşif). '
        'Bunlar öneridir, zorunlu seçim veya konu sınırlaması değildir. '
        'Verilen 29 dünya kullanılabilir; son kullanıldı işareti bir yasak değildir. '
        'Konuya iyi gelen görünümü tekrar kullanabilirsin. Her yeni konu için rastgele yeni stil seçme; '
        'seri, anlatım style ve görsel world ayrı kararlardır. '
        'Aynı Kömür, okunur başlıklar ve ölçülü hareket kanal kimliğini taşır. '
        'Görsel, süs olarak konu adı tekrarlamak yerine olayda neyin değiştiğini göstersin.'
    )
