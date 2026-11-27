"""Sekiz ek dekor dünyası; ortak sahne yuvaları ve Kömür aynen korunur.

Süsler yerel SVG'dir. Hareket yalnız World.motion üzerinden ana, seek edilebilir
zaman çizelgesine eklenir; dekorun kendi saati veya sonsuz animasyonu yoktur.
"""

from dataclasses import replace

from worlds import Font, World


_LAYOUT = """
      html, body { background: linear-gradient(165deg, var(--ground-2), var(--ground) 78%); }
      .dots { background-image: none; }
      .extra-decor { position: absolute; inset: 0; width: 1080px; height: 1920px; pointer-events: none; }
      .head { top: 190px; text-align: left; line-height: 1.12; }
      .head span { text-shadow: none; }
      .l1 { font: 700 58px var(--font-body); color: var(--muted); letter-spacing: 1px; }
      .l2 { font: 700 104px var(--font-display); color: var(--title); margin-top: 12px; }
      .card { top: 630px; border: 3px solid var(--line); border-top: 10px solid var(--accent);
        box-shadow: 0 18px 38px #00000025; }
      .m { font: 700 44px var(--font-display); min-width: 210px; border-radius: 12px; }
      .agent { font-size: 46px; border-radius: 16px; }
      .bubble { font-size: 46px; border-radius: 24px 24px 6px 24px; }
      .ai { font-size: 44px; border-color: var(--bad); color: var(--bad); }
      .sk, .li { font-size: 44px; }
      .stamp { font: 700 80px var(--font-display); }
      .li span { font: 700 40px var(--font-display); }
      .sub span { font-size: 58px; border: 2px solid var(--line); }
"""

_BASE = World(
    id="", name="", desc="",
    head_chars=(16, 10),
    transition="wipe",
    motion={
        "l1": '{opacity: 0, y: 24, duration: 0.4, ease: "power2.out"}',
        "l2": '{opacity: 0, y: 36, duration: 0.5, ease: "power3.out"}',
        "card": '{opacity: 0, y: 48, duration: 0.5, ease: "power3.out"}',
    },
)


def _world(wid, name, desc, *, ground, light, ink, title, muted, accent,
           font, art, detail="", transition="wipe"):
    """Palet + özgün dekor; mevcut dünyalardan miras veya değişiklik yok."""
    family, stem = font
    palette = f"""
      :root {{ --ground: {ground}; --ground-2: {light}; --ink: {ink}; --title: {title}; --muted: {muted};
        --accent: {accent}; --card: #fffdf8; --card-ink: #182b36; --line: #bdc9c8; --soft: #e2e9e6;
        --muted-ink: #485c65; --good: #176545; --bad: #a52f3f; --pill-1: #176545; --pill-2: #28567f;
        --pill-3: #a52f3f; --pill-ink: #fff; --on-ink: #fff; --off: #52616c; --off-ink: #fff;
        --bubble: {accent}; --bubble-ink: #fff; --paper: #ffffff; --accent-ink: #fff; --ok-ink: #176545;
        --sub-bg: #fffdf8; --sub-ink: #182b36; --radius: 20px; --fx: {ground};
        --font-display: "{family}", sans-serif; --font-body: "Inter", sans-serif; }}
"""
    return replace(
        _BASE, id=wid, name=name, desc=desc,
        fonts=(Font(family, stem, "700"), Font("Inter", "inter", "400 900")),
        motion=dict(_BASE.motion), transition=transition,
        css=palette + _LAYOUT + detail,
        decor=f'<svg class="extra-decor extra-{wid}" viewBox="0 0 1080 1920" '
              f'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">{art}</svg>',
    )


EXTRA_WORLDS = (
    _world(
        "sera", "Sera", "botanik sera, cam çatı, yapraklar ve bitki kasaları (büyüme, bakım, sürdürülebilirlik)",
        ground="#d8e9d9", light="#f2f7e9", ink="#163d30", title="#1d5c3c", muted="#345947", accent="#286244",
        font=("Quicksand", "quicksand"), transition="iris",
        art="""
          <g fill="none" stroke="#6e947d" stroke-width="5" opacity=".55">
            <path d="M0 160 L540 20 L1080 160 M0 170 H1080 M200 110 V170 M540 20 V170 M880 110 V170"/>
            <path d="M970 170 V1690 M1050 170 V1690 M950 530 H1080 M950 1010 H1080"/>
          </g>
          <path d="M0 1740 H1080 V1920 H0Z" fill="#9bb39c"/>
          <g stroke="#396a48" stroke-width="8" fill="#56875c">
            <path d="M825 1740 Q790 1540 870 1370 M830 1630 Q715 1600 735 1510 Q825 1520 830 1630Z"/>
            <path d="M842 1540 Q940 1515 938 1435 Q850 1445 842 1540Z"/>
            <path d="M837 1480 Q765 1460 784 1390 Q855 1405 837 1480Z"/>
          </g>
          <path d="M735 1710 H920 L890 1840 H765Z" fill="#a66d48"/>
          <path d="M750 1740 H905" stroke="#d1aa7a" stroke-width="10"/>
        """,
        detail=".card { border-radius: 32px 8px 32px 8px; }",
    ),
    _world(
        "atolye", "Atölye", "malzeme atölyesi, delikli alet panosu, çalışma tezgâhı ve ahşap parçalar (üretim, araçlar, beceri)",
        ground="#d8c9b2", light="#f4ecdf", ink="#382b24", title="#784425", muted="#5d5144", accent="#75432b",
        font=("IBM Plex Sans", "plexsans"),
        art="""
          <rect x="950" y="110" width="130" height="1420" rx="8" fill="#b49b77"/>
          <g fill="#7f6a52" opacity=".7">
            <circle cx="990" cy="230" r="9"/><circle cx="1040" cy="230" r="9"/>
            <circle cx="990" cy="390" r="9"/><circle cx="1040" cy="390" r="9"/>
            <circle cx="990" cy="550" r="9"/><circle cx="1040" cy="550" r="9"/>
            <circle cx="990" cy="710" r="9"/><circle cx="1040" cy="710" r="9"/>
            <circle cx="990" cy="870" r="9"/><circle cx="1040" cy="870" r="9"/>
          </g>
          <path d="M988 1010 V1250" stroke="#505c62" stroke-width="18"/>
          <path d="M976 980 L958 1024 L977 1050 H1001 L1020 1024 L1002 980 L1002 1016 H976Z" fill="#505c62"/>
          <path d="M0 1690 H1080 V1740 H0Z" fill="#9b714e"/>
          <path d="M0 1740 H1080 V1920 H0Z" fill="#b28b62"/>
          <path d="M0 1810 H1080 M0 1890 H1080" stroke="#8e6948" stroke-width="4"/>
          <rect x="720" y="1648" width="260" height="42" rx="4" fill="#e7c893"/>
          <path d="M740 1668 H950" stroke="#b28758" stroke-width="3"/>
          <path d="M790 1570 L940 1600 L922 1670 L772 1640Z" fill="#6d7c72"/>
        """,
        detail=".card { border-radius: 8px; border-bottom: 8px solid #ae8860; }",
    ),
    _world(
        "muze", "Müze", "müze galerisi, ışık konileri, çerçeveler ve sergi kaideleri (arşiv, köken, seçki, tarihçe)",
        ground="#282e35", light="#464a4c", ink="#f6eedb", title="#f5d59c", muted="#e0d6c5", accent="#65472a",
        font=("Playfair Display", "playfair"), transition="page",
        art="""
          <path d="M170 30 L10 510 H330Z M830 30 L670 510 H990Z" fill="#efdba5" opacity=".045"/>
          <g stroke="#998771" fill="none">
            <rect x="962" y="390" width="154" height="300" stroke-width="12"/>
            <rect x="982" y="410" width="114" height="260" stroke-width="2"/>
            <path d="M985 620 L1030 540 L1090 650" stroke-width="5"/>
          </g>
          <path d="M0 1760 H1080 V1920 H0Z" fill="#353d43"/>
          <rect x="710" y="1610" width="270" height="220" fill="#a6a394"/>
          <path d="M710 1610 L755 1570 H1025 L980 1610Z" fill="#c9c4b3"/>
          <path d="M980 1610 L1025 1570 V1790 L980 1830Z" fill="#817f76"/>
          <path d="M800 1550 Q740 1480 812 1420 Q880 1370 924 1450 Q965 1525 902 1550Z" fill="#9d815e"/>
          <rect x="780" y="1670" width="134" height="48" fill="#e7e1d0"/>
          <path d="M800 1685 H892 M800 1701 H868" stroke="#6c6559" stroke-width="4"/>
        """,
        detail=".card { border: 3px solid #c2ad8f; border-top-width: 3px; border-radius: 2px; }",
    ),
    _world(
        "buzul", "Buzul", "buzul araştırması, kristal buz yüzeyleri ve katman çizgileri (bilim, veri, iklim, derin inceleme)",
        ground="#b6d5e3", light="#f0fafb", ink="#193d55", title="#175377", muted="#345b70", accent="#225b78",
        font=("Exo 2", "exo2"),
        art="""
          <path d="M954 130 L1080 30 V1450 L1006 1290 L970 880 L1025 570Z" fill="#85bed2"/>
          <path d="M1025 570 L1080 480 M970 880 L1080 810 M1006 1290 L1080 1170" stroke="#edfaff" stroke-width="5"/>
          <path d="M0 1720 L190 1540 L380 1670 L600 1480 L820 1600 L1080 1430 V1920 H0Z" fill="#75adc4"/>
          <path d="M0 1800 L200 1690 L430 1770 L670 1600 L870 1740 L1080 1660 V1920 H0Z" fill="#d7edf3"/>
          <g fill="none" stroke="#edfaff" stroke-width="5">
            <path d="M600 1480 L650 1600 L560 1740 M190 1540 L230 1670 L140 1730"/>
            <path d="M820 1600 L870 1740 L830 1920"/>
          </g>
          <path d="M28 720 V1120 M28 760 H48 M28 850 H48 M28 940 H48 M28 1030 H48" stroke="#426e84" stroke-width="3"/>
        """,
        detail=".card { border-radius: 8px 32px 8px 32px; border-color: #78a7b9; }",
    ),
    _world(
        "kum", "Kum", "çöl keşfi, kum tepeleri, kazı alanı ve buluntu siluetleri (arkeoloji, keşif, saklı bilgi)",
        ground="#e4bb7e", light="#fff0cb", ink="#472e23", title="#74381f", muted="#62412c", accent="#81472c",
        font=("Archivo", "archivo"), transition="iris",
        art="""
          <circle cx="965" cy="210" r="115" fill="#d88d4f" opacity=".5"/>
          <path d="M0 1530 Q250 1360 550 1530 T1080 1480 V1920 H0Z" fill="#cb935b"/>
          <path d="M0 1720 Q310 1460 680 1660 T1080 1650 V1920 H0Z" fill="#e5af6e"/>
          <path d="M0 1840 Q550 1550 1080 1810 V1920 H0Z" fill="#ba7d4c"/>
          <path d="M985 510 V1200 M965 550 H1005 M965 710 H1005 M965 870 H1005 M965 1030 H1005" stroke="#8d5e3b" stroke-width="4"/>
          <path d="M755 1730 V1590 H900 V1730 M740 1590 H915 M768 1568 H888" fill="none" stroke="#865e41" stroke-width="16"/>
          <path d="M970 1690 L1045 1750 L970 1810Z" fill="#8d6144"/>
          <path d="M785 1742 Q825 1714 870 1742" fill="none" stroke="#efd29b" stroke-width="6"/>
        """,
        detail=".card { border-radius: 12px; border-top-style: double; }",
    ),
    _world(
        "sehir", "Şehir", "şehir planlama, maket blokları, sokak ağı ve bina cepheleri (sistemler, topluluk, ölçek, planlama)",
        ground="#d9e2e0", light="#f1f3e9", ink="#20383c", title="#185b60", muted="#435d61", accent="#245b61",
        font=("Space Grotesk", "spacegrotesk"),
        art="""
          <g fill="none" stroke="#8fa8a6" stroke-width="3" opacity=".6">
            <path d="M950 90 H1070 V1480 H950 M990 90 V1480 M950 360 H1070 M950 630 H1070 M950 900 H1070 M950 1170 H1070"/>
          </g>
          <path d="M0 1740 H1080 V1920 H0Z" fill="#9baead"/>
          <path d="M0 1830 H1080" stroke="#e9efdd" stroke-width="6" stroke-dasharray="40 35"/>
          <g stroke="#547775" stroke-width="4">
            <path d="M610 1740 V1550 H710 V1740Z" fill="#93aeab"/>
            <path d="M730 1740 V1460 H875 V1740Z" fill="#668e8d"/>
            <path d="M900 1740 V1580 H1030 V1740Z" fill="#b8c9bb"/>
          </g>
          <g stroke="#dfebdc" stroke-width="10">
            <path d="M757 1500 H850 M757 1540 H850 M757 1580 H850 M757 1620 H850 M757 1660 H850"/>
            <path d="M635 1590 H687 M635 1640 H687 M925 1620 H1000 M925 1670 H1000"/>
          </g>
          <path d="M950 1440 V1340 M930 1370 L950 1340 L970 1370" stroke="#245b61" stroke-width="4" fill="none"/>
        """,
        detail=".card { border-radius: 0; border-left: 12px solid var(--accent); border-top-width: 3px; }",
    ),
    _world(
        "dag", "Dağ", "dağ keşfi, yükselti eğrileri, zirve siluetleri ve rota izi (hedefler, yolculuk, zorluk, ilerleme)",
        ground="#293e48", light="#475b60", ink="#f2f2dc", title="#f3d18b", muted="#d6e4d8", accent="#345a49",
        font=("Oswald", "oswald"),
        art="""
          <g fill="none" stroke="#b8c8ad" stroke-width="3" opacity=".32">
            <path d="M920 230 Q1030 160 1120 300 M930 280 Q1010 220 1110 350 M940 330 Q1020 280 1100 400"/>
            <path d="M948 1030 Q1020 930 1120 1020 M948 1090 Q1030 980 1120 1090 M948 1150 Q1040 1040 1120 1160"/>
          </g>
          <path d="M0 1750 L260 1430 L490 1720 L780 1340 L1080 1740 V1920 H0Z" fill="#728b83"/>
          <path d="M260 1430 L188 1520 L247 1505 L280 1550 L318 1500Z M780 1340 L690 1460 L760 1440 L808 1490 L846 1430Z" fill="#dae3d3"/>
          <path d="M0 1900 L190 1700 L420 1840 L625 1570 L850 1810 L1080 1640 V1920 H0Z" fill="#405f58"/>
          <path d="M700 1890 L780 1810 L750 1760 L824 1680 L800 1610" stroke="#f3d18b" stroke-width="6" stroke-dasharray="12 18" fill="none"/>
          <circle cx="800" cy="1610" r="10" fill="#f3d18b"/>
        """,
        detail=".card { border-radius: 16px; border-bottom: 8px solid #6a846d; }",
    ),
    _world(
        "yagmur", "Yağmur", "yağmurlu pencere, cam damlaları ve uzak kent ışıkları (düşünme, odaklanma, sakin hikâye)",
        ground="#1d3445", light="#3c5260", ink="#f1eadf", title="#e8c7a0", muted="#d6e1e7", accent="#3b5871",
        font=("Source Serif 4", "sourceserif"), transition="page",
        art="""
          <g fill="#a7c5d5" opacity=".45">
            <path d="M980 270 Q962 300 980 302 Q998 300 980 270Z"/>
            <path d="M1030 510 Q1012 540 1030 542 Q1048 540 1030 510Z"/>
            <path d="M975 770 Q957 800 975 802 Q993 800 975 770Z"/>
            <path d="M1020 990 Q1002 1020 1020 1022 Q1038 1020 1020 990Z"/>
            <path d="M40 640 Q25 665 40 667 Q55 665 40 640Z"/>
            <path d="M30 1100 Q15 1125 30 1127 Q45 1125 30 1100Z"/>
          </g>
          <path d="M992 330 V460 M1042 570 V710 M988 850 V950 M1032 1070 V1240" stroke="#a7c5d5" stroke-width="3" opacity=".3"/>
          <g fill="#d9ae79" opacity=".45">
            <circle cx="670" cy="1600" r="25"/><circle cx="820" cy="1510" r="18"/>
            <circle cx="980" cy="1670" r="32"/><circle cx="750" cy="1740" r="15"/>
          </g>
          <path d="M940 0 V1850 M0 1850 H1080" stroke="#132b3a" stroke-width="28"/>
          <path d="M0 1880 H1080" stroke="#7c8b91" stroke-width="12"/>
        """,
        detail=".card { border-radius: 26px; border-color: #9baeb7; }",
    ),
)
