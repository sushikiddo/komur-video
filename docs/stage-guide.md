# Özgün Kömür sahneleri

`stage` eski sahneler için zorunlu değildir. Verildiğinde seti ve nesneyi seçer;
anlatım kartının yerine aynı zeminde nesneye yaklaşma, temas ve tepki oynanır.
Aynı sahnedeki `support` saklanabilir fakat gösterimde `stage` önceliklidir.
Bu çizimler özgündür; gerçek bir uygulama ekranı, yer veya deney sonucu değildir.

```json
{
  "text": "Kömür düğmeye dokundu, ışık yandı.",
  "stage": {
    "set": "workshop",
    "prop": "lamp",
    "action": "try",
    "emotion": "pleased",
    "shot": "medium",
    "at_word": 3,
    "reveal_word": 5
  }
}
```

Kelime numaraları 1'den başlar ve söylenen `text` üzerinden sayılır. `at_word`
teması veya hareketi, `reveal_word` görünür sonucu ve tepkiyi başlatır. İkisi de
isteğe bağlıdır; yoksa sahne süresinin %22 ve %62 noktaları kullanılır. Çok kısa
sahnelerde hareketler aynı süre içine sıkıştırılır; sonraki sahneye taşmaz.
Sonuçtan sonraki kalan süre sakin bir tepkide tutulur. Başlık veya altyazı
metnini tekrar etmeyen kısa bir `caption` (en fazla 140 karakter) eklenebilir.

| Alan | Seçenekler |
| --- | --- |
| `set` | `space`, `desk`, `street`, `workshop`, `abstract` |
| `prop` | `rocket`, `wall`, `lamp`, `phone`, `file`, `box`, `balloon`, `none` |
| `action` | `enter`, `inspect`, `point`, `try`, `react`, `resolve` |
| `emotion` | `curious`, `thinking`, `surprised`, `pleased`, `serious` |
| `shot` | `wide`, `medium`, `close` |

Rokete `enter` kapıyı açar, Kömür'ü kapağa götürür ve camda pilot başını gösterir.
`resolve` roketi kısa bir mesafe kaldırır. Duvarda geçit, lambada gerçek düğme
ve ışık konisi, telefonda sade bir ışıklı ekran, dosyada açılan kapak ve kâğıt,
kutuda açılan kapak ve paket, balonda serbest kalan ip görülür. `none` açık
yolda ilerleme için kullanılır. Nesneler ölçüm veya bilimsel kanıt sayılmaz;
anlatımı somutlaştıran hikâye eşyalarıdır. `inspect` ve `point` küçük bir ayrıntıyı
gösterir; `try` ve `resolve` nesnenin durumunu değiştirir.

## Build sözleşmesi

`markup(scene)` sahnenin içine yerleşen SVG üretir; kendi zamanlı medya öğesini
oluşturmaz. `animation(scene)` ve `mascot_animation(scene,index,first=False)`
var olan `tl` değişkenine sonlu GSAP komutları üretir. Root timeline kaydı ve
sahne görünürlüğü build'e aittir. `direction.CSS` eklenmeli, sahneye
`.with-stage`, kompozisyona `.story-film` verilmelidir.

1080×1920 tuvalde sahne (90,500) konumunda 900×560 alandır. Zemin y=1020;
başlık y=250–450, isteğe bağlı açıklama y≈1062, altyazı y=1160'tır. Global rig
480px genişlikte, 400/640 oranında, altı -30px olmalıdır. Kömür'ün kendi z-index'i
sahnenin üzerinde olmalıdır. `wide` / `medium` / `close` ölçekleri .84 / 1 / 1.18
olup yakında uzun nesnenin üstünün kırpılması bilinçli kadrajdır.

Bir `stage` sahnesinde eski tilt, kulak ve blink animasyonları çalıştırılmamalıdır.
Direction gözler, gözbebekleri, kapaklar, kulaklar, ağız `scaleX`, kol/bacaklar ve
gövde pozunu yönetir. Ses zarfı ağız `scaleY` animasyonunu yönetmeye devam eder.
Sonraki eski sahnenin başında `reset_animation(scene)` çağrılmalı, eski konum
dalı da x/y/scale değerlerini yerleştirmelidir. Bu reset roketten sonra opacity'yi
ve ifadeleri geri getirir; ses zarfını değiştirmez.

SVG'ler harici kaynağa dayanmaz; rastgelelik, timer, callback ve kesintisiz
döngü içermez. İleri/geri seek aynı anda aynı pozu verir.
