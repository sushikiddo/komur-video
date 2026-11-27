"""Anlatım tarzları: her video scenes.json kökündeki "style" ile birini seçer (yoksa klasik).

guide, yazar istemine girer: hikâye yapısı ve hangi görsel tür/düzen karışımının uyduğu.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Style:
    id: str
    name: str  # arayüzde görünen ad
    guide: str  # yazar için 2-3 cümlelik yapı tarifi


ORDER = [
    Style("klasik", "Klasik",
          "Kanca, ardından 'ama asıl ilginç olan' gibi geçişlerle akan hikâye gibi bir anlatım, sonda yorum çağrısı; maddeleri sayma. "
          "Görsel olarak list, models, agents, skills; düzenlerde kart ağırlıklı, araya yan ve ust."),
    Style("geri-sayim", "Geri sayım",
          "'3... 2... 1...' diye geri sayarak ilerle ama sıra sözcükleri yerine hikâye geçişleri kullan ('tam o sırada', 've en çarpıcısı'); son sahne en çarpıcı olsun. "
          "Başlıklarda numarayı öne çıkar; list ve models görselleri, itis ve parcacik efektleri, düzenlerde dev ile kart karışımı uyar."),
    Style("soru-cevap", "Soru-cevap",
          "İzleyicinin merak ettiği bir soruyla aç, sonra Kömür'ün cevaplarını akan bir sohbet gibi ver; her cevap bir sonraki soruyu doğurur ('peki sonra?'). "
          "ask ve chat ağırlıklı görseller, yan ve kart düzenleri, sarsinti ve vurgu efektleri uyar."),
    Style("mit-gercek", "Mit mi gerçek mi",
          "Yaygın bir inanışı söyle, hemen ardından gerçeği göster; mit ve gerçek sahneleri art arda ya da dönüşümlü gelsin. "
          "vs ve lie görselleri ağırlıkta, kart ve ust düzenleri, sarsinti ve kayma efektleri uyar."),
    Style("hikaye", "Hikâye",
          "Küçük bir senaryo anlat: biri bir sorunla karşılaşır, ne denediğini gösterirsin, sonunda çözüm gelir. "
          "made, chat ve ask görselleri, dev ve yakin düzenleri ile Kömür'ün yer değiştirmesi, itis ve parcacik efektleri uyar."),
    Style("once-sonra", "Önce-sonra",
          "Önce sorunlu hâli göster, sonra yöntemi anlat, sonunda sonucu karşılaştır. "
          "vs görseli ağırlıkta, ust ve kart düzenleri, kayma ve vurgu efektleri uyar."),
]

STYLES: dict[str, Style] = {s.id: s for s in ORDER}
DEFAULT = "klasik"


def get(style_id: str | None) -> Style:
    """None, boş ya da bilinmeyen kimlik -> klasik."""
    return STYLES.get(style_id or DEFAULT, STYLES[DEFAULT])
