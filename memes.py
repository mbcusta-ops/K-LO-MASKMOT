"""İnternet meme'leri: 10 klasik meme, her biri kostüm + replik + hareket.

Meme'ler "internetten" ilham alınmış pixel yorumlardır (telif riski olmadan kendi
çizimlerimiz). Her meme'in kendi replikleri ve kendi mikro-hareketi vardır.
"""

from __future__ import annotations

import random

# meme -> (ad, açıklama, replikler)
MEMES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "fine": (
        "This is Fine",
        "her yer yanıyor, o sakinken kahve içiyor",
        (
            "Her şey yolunda. Kesinlikle yolunda.",
            "Burası biraz sıcak ama sorun değil.",
            "Yangın mı? Ben sadece ısınıyorum.",
            "This is fine.",
        ),
    ),
    "stonks": (
        "Stonks",
        "yükselen yeşil grafik, kendinden emin bakış",
        (
            "Stonks! Grafik yukarı, moral yukarı.",
            "Yatırım tavsiyesi değil ama… stonks.",
            "Her şey yeşil, ben de yeşilim.",
        ),
    ),
    "doge": (
        "Doge",
        "such wow, çok parıltı",
        (
            "Such wow. Very masaüstü. Much Kilo.",
            "Wow. Çok piksel. Çok havalı.",
            "Amaze. Böyle çalışmak çok wow.",
        ),
    ),
    "nyan": (
        "Nyan Cat",
        "gökkuşağı izi bırakarak uçar",
        (
            "Nyan nyan nyan! Gökkuşağı benden.",
            "Arkamda renk bırakıyorum, dikkat et.",
            "Nyan~ uçuyorum ve hiç durmuyorum.",
        ),
    ),
    "drake": (
        "Drake Hotline Bling",
        "hayır derken el yukarı, evet derken aşağı",
        (
            "Şunu yapmak: hayır. Bunu yapmak: evet.",
            "Klasik görev: hayır. Seninle çalışmak: evet.",
            "Bu seferlik elimi yukarı kaldırdım.",
        ),
    ),
    "troll": (
        "Trollface",
        "sırıtan yaramaz yüz",
        (
            "Sorun değil… sorun değil. Hiç sorun değil.",
            "Bunu bilerek yapmadım. Belki yaptım.",
            "Dosyayı ben taşımadım. Belki taşıdım.",
        ),
    ),
    "rage": (
        "Rage Face",
        "damarları çıkmış öfkeli yüz",
        (
            "Yine mi güncelleme? YİNE Mİ?",
            "Sakinim. Tamamen sakinim. Hiç değilim.",
            "Bu pencereyi kapatmadan çıldıracağım.",
        ),
    ),
    "coffin": (
        "Coffin Dance",
        "şapkalı dans, tabut taşıma ritmi",
        (
            "Görev iptal oldu… müziği başlatın.",
            "Hata kodu geldi, dans zamanı.",
            "Bunu beraber gömdük. Şapkaları çıkar.",
        ),
    ),
    "chad": (
        "Gigachad",
        "keskin çene, takım elbise",
        (
            "Görev zordu. Ben de kolaylaştırdım.",
            "Hata yok. Sadece beklenmeyen özellik.",
            "Sen dinlen, ben hallederim.",
        ),
    ),
    "cheems": (
        "Cheems",
        "sarkık kulaklar, utangaç bakış",
        (
            "Belki de… biraz uyusam iyi olur.",
            "Ben küçük bir maskotum, büyük işler yapmam.",
            "Özür dilerim, sadece biraz yorgunum.",
        ),
    ),
}

MEME_ORDER = tuple(MEMES.keys())

# meme -> (süre saniye, hız çarpanı, lazer?, hareket)
MEME_MOVES = {
    "fine": (6.0, 1.0, False, "shake"),
    "stonks": (6.0, 1.0, False, "rise"),
    "doge": (5.5, 1.6, False, "hop"),
    "nyan": (7.0, 3.2, False, "fly"),
    "drake": (5.0, 1.0, False, "sway"),
    "troll": (5.0, 1.4, False, "dash"),
    "rage": (4.5, 1.0, False, "shake"),
    "coffin": (6.0, 2.4, False, "dance"),
    "chad": (5.0, 1.0, False, "rise"),
    "cheems": (6.5, 1.0, False, "crouch"),
}


def pick_line(meme: str) -> str:
    entry = MEMES.get(meme)
    if not entry:
        return "This is fine."
    return random.choice(entry[2])


def pick_meme(exclude: str = "") -> str:
    options = [m for m in MEME_ORDER if m != exclude] or list(MEME_ORDER)
    return random.choice(options)


def move_for(meme: str) -> tuple[float, float, bool, str]:
    return MEME_MOVES.get(meme, (6.0, 1.0, False, "shake"))


def title(meme: str) -> str:
    entry = MEMES.get(meme)
    return entry[0] if entry else "Meme"


def subtitle(meme: str) -> str:
    entry = MEMES.get(meme)
    return entry[1] if entry else ""
