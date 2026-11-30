"""Masaüstü gösterileri: kostümler, replikler ve özel efektler.

Her gösterinin bir kostümü, bir repliği ve bir hareketi vardır:
- süpermen: pelerin + aşırı hızlı uçuş + gözlerden lazer
- ninja: shuriken fırlatma, ışınlanma adımları
- uzay: kask + yerçekimsiz süzülme
- dj: kulaklık + ritim zıplaması
- kedi: kulaklar + gerinme ve mırlama
- robot: metal + mekanik tarama
- hayalet: beyaz çarşaf + duvardan geçme
- yarışçı: kask + drift
- bilim insanı: gözlük + deney
- kovboy: şapka + kement

Replikler `LINES`, hareketler `SHOW_MOVES` içinde tanımlıdır.
"""

from __future__ import annotations

import random

# show -> (ad, replik listesi)
LINES = {
    "superman": (
        "Süper Kilo geldi! Gözlere dikkat.",
        "Hızım ışıktan hızlı, pelerinim rüzgârda.",
        "Bu şehri bu gece ben koruyorum.",
        "Lazerler hazır. Kirpma sakin.",
    ),
    "ninja": (
        "Beni göremezsin. Gölgeyim.",
        "Shurikenim seninle konuşur.",
        "Sessizlik… sonra bir anda oradayım.",
    ),
    "space": (
        "Yörüngedeyim. Yerçekimi yok.",
        "Dünya ne kadar küçük, ekranın tamamı bir gezegen.",
        "Kask taktım, güvenli seyahat.",
    ),
    "dj": (
        "Remix hazır, ritim bende!",
        "Bu parçayı senin için çaldım.",
        "Bas yükseldi, masaüstü dans ediyor.",
    ),
    "cat": (
        "Miyav. Ekranın köşesi benim artık.",
        "Uyuyorum ama bir kulağım açık.",
        "Klavyen sıcak, buraya kıvrılacağım.",
    ),
    "robot": (
        "Bip bop. Sistemler çevrimiçi.",
        "İnsanlar yorulur, ben yorulmam.",
        "Tarama tamamlandı: %100 Kilo.",
    ),
    "ghost": (
        "Buuu! Korkmadın mı?",
        "Duvarlardan geçerim, dosyalardan değil.",
        "Ben hayalet değilim, sadece saydamım.",
    ),
    "racer": (
        "Vites yükseldi, masaüstü pist oldu.",
        "Formula Kilo yarışa hazır.",
        "Drift atarken pencere taşımam, söz.",
    ),
    "scientist": (
        "Deney başlıyor. Hipotez: çalışacak.",
        "Ölçtüm, biçtim: sonuç umut verici.",
        "Bilim sabır ister, ben de biraz.",
    ),
    "cowboy": (
        "Burada kanun benim, kement de benim.",
        "Yeehaw! Bu masaüstü artık benim çiftliğim.",
        "Görev tamam, atımı bağlıyorum.",
    ),
}

SHOW_NAMES = {
    "superman": "Süper Kilo",
    "ninja": "Gölge Ninja",
    "space": "Uzay Kaskı",
    "dj": "DJ Kilo",
    "cat": "Kedi Kilo",
    "robot": "Robot Kilo",
    "ghost": "Hayalet Kilo",
    "racer": "Yarışçı Kilo",
    "scientist": "Profesör Kilo",
    "cowboy": "Kovboy Kilo",
}

# show -> (süre saniye, hız çarpanı, lazer?, hareket türü)
SHOW_MOVES = {
    "superman": (7.0, 5.0, True, "fly"),
    "ninja": (6.0, 3.4, False, "dash"),
    "space": (8.0, 1.25, False, "float"),
    "dj": (6.5, 1.0, False, "bounce"),
    "cat": (7.0, 1.0, False, "stretch"),
    "robot": (6.0, 1.6, True, "scan"),
    "ghost": (6.5, 2.2, False, "drift"),
    "racer": (5.5, 4.2, False, "drift"),
    "scientist": (6.0, 1.0, False, "bounce"),
    "cowboy": (6.0, 2.6, False, "dash"),
}

SHOW_ORDER = tuple(LINES.keys())


def pick_line(show: str) -> str:
    options = LINES.get(show) or LINES["superman"]
    return random.choice(options)


def pick_show(exclude: str = "") -> str:
    options = [s for s in SHOW_ORDER if s != exclude] or list(SHOW_ORDER)
    return random.choice(options)


def move_for(show: str) -> tuple[float, float, bool, str]:
    return SHOW_MOVES.get(show, SHOW_MOVES["superman"])
