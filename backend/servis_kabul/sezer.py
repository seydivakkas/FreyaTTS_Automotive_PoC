# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Yer adları için algoritmik Sezer vurgusu.

Türkçede vurgu genellikle son hecededir; yer adlarının çoğu ise Sezer
(1981) kuralına uyar ve vurgu ekler eklense de kökte kalır:

* Sondan üçüncü hece **ağır** (kapalı hece veya uzun ünlü) ve sondan
  ikinci hece **hafif** ise vurgu sondan üçüncü hecededir: AN-ka-ra,
  KAY-se-ri, ER-zu-rum, ÜS-kü-dar.
* Aksi hâlde vurgu sondan ikinci hecededir: a-DA-na, an-TAL-ya,
  is-TAN-bul, sa-KAR-ya.
* İki heceli adlarda ilk hece: İZ-mir, BUR-sa.

Bu modül eski F4-C'deki altı kelimelik sabit listenin yerine 81 il ve
servis bölgesi ilçeleri için kuralı **hesaplar**. Bileşik adlar
(Eskişehir, Kırıkkale …) ve bilinen istisnalar ayrı işaretlenir.

FreyaTTS karakter tabanlıdır ve vurgu işareti almaz. Bu yüzden çıktı
modele gönderilmez; dinleme QA'sı ("Leyla 'Kayseri' derken vurgu KAY
hecesinde mi?") ve prozodi planı için meta veridir. Literatür örnekleri
dışındaki her satır "dinleme doğrulaması bekliyor" durumundadır.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from backend.servis_kabul.metin import UNLULER, derle, katla, tr_kucuk

try:  # F4 hecelemesi tek sahiptir; yoksa basit yedek kullanılır.
    from backend.morphology.syllabifier import TurkishSyllabifier as _Hece
except Exception:  # pragma: no cover
    _Hece = None

IL_ADLARI: tuple[str, ...] = (
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Amasya", "Ankara", "Antalya", "Artvin", "Aydın",
    "Balıkesir", "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı",
    "Çorum", "Denizli", "Diyarbakır", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir",
    "Gaziantep", "Giresun", "Gümüşhane", "Hakkari", "Hatay", "Isparta", "Mersin", "İstanbul", "İzmir",
    "Kars", "Kastamonu", "Kayseri", "Kırklareli", "Kırşehir", "Kocaeli", "Konya", "Kütahya", "Malatya",
    "Manisa", "Kahramanmaraş", "Mardin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Rize", "Sakarya",
    "Samsun", "Siirt", "Sinop", "Sivas", "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Şanlıurfa", "Uşak",
    "Van", "Yozgat", "Zonguldak", "Aksaray", "Bayburt", "Karaman", "Kırıkkale", "Batman", "Şırnak",
    "Bartın", "Ardahan", "Iğdır", "Yalova", "Karabük", "Kilis", "Osmaniye", "Düzce",
)
ILCE_ADLARI: tuple[str, ...] = (
    "Sirkeci", "Torbalı", "Marmaris", "Üsküdar", "Fethiye", "Alanya", "Bodrum", "Gebze", "Çorlu", "Pendik",
    "Kartal", "Tuzla", "Sapanca", "Silivri", "Çeşme", "Mudanya", "Gemlik", "Kemer", "Didim", "Ayvalık",
)
# Literatürde örneklenen adlar (Sezer 1981; Inkelas 1999; FreyaTTS telaffuz çalışma kitabı SEZER_VURGU).
LITERATUR = frozenset({"ankara", "adana", "antalya", "istanbul", "kayseri", "sirkeci", "torbalı", "marmaris", "izmir"})
# Bileşik adlar: vurgu ilk öğenin kendi vurgusunda kalır (eSKİ+şehir → es-KI-şe-hir).
# Aday değerlerdir; dinleme doğrulaması gerekir. Değer: vurgulu hecenin sırası.
BILESIK = {
    "afyonkarahisar": 0, "çanakkale": 1, "diyarbakır": 1, "eskişehir": 1, "gaziantep": 1,
    "gümüşhane": 1, "kahramanmaraş": 2, "kırklareli": 1, "kırşehir": 0, "kocaeli": 1,
    "nevşehir": 0, "şanlıurfa": 1, "tekirdağ": 1, "kırıkkale": 1, "karabük": 1,
}
# Kurala uymadığı bilinen yer adları (sözlük istisnası).
ISTISNA = {"ingiltere": 2}


@dataclass
class VurguSonucu:
    ad: str
    heceler: list[str]
    agirliklar: list[str]  # "ağır" | "hafif"
    vurgu: int
    gosterim: str  # "AN-ka-ra"
    kaynak: str  # literatür | sezer_kurali | bileşik_aday | istisna | tek_hece
    kural: str
    dinleme: str  # "literatür örneği" | "dinleme doğrulaması bekliyor"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _hecele(kelime: str) -> list[str]:
    w = tr_kucuk(kelime)
    if _Hece is not None:
        return _Hece.syllabify(w)
    return re.findall(r"[^aeıioöuü]*[aeıioöuü](?:[^aeıioöuü]*$|[^aeıioöuü](?=[^aeıioöuü]))?", w)  # pragma: no cover


def _agirlik(hece: str) -> str:
    if any(ch in "âîû" for ch in hece):
        return "ağır"
    return "ağır" if hece and hece[-1] not in UNLULER else "hafif"


def vurgu(ad: str) -> VurguSonucu:
    temiz = tr_kucuk(ad).strip()
    heceler = _hecele(temiz)
    agir = [_agirlik(h) for h in heceler]
    n = len(heceler)
    if n <= 1:
        idx, kaynak, kural = 0, "tek_hece", "Tek heceli ad"
    elif temiz in ISTISNA:
        idx, kaynak, kural = ISTISNA[temiz], "istisna", "Sözlük istisnası (kural dışı)"
    elif temiz in BILESIK:
        idx, kaynak, kural = BILESIK[temiz], "bileşik_aday", "Bileşik ad: vurgu ilk öğede (aday)"
    elif n == 2:
        idx, kaynak, kural = 0, "sezer_kurali", "İki heceli yer adı → ilk hece"
    elif agir[-3] == "ağır" and agir[-2] == "hafif":
        idx, kaynak, kural = n - 3, "sezer_kurali", "Sondan üçüncü ağır + sondan ikinci hafif → sondan üçüncü"
    else:
        idx, kaynak, kural = n - 2, "sezer_kurali", "Koşul sağlanmadı → sondan ikinci"
    if temiz in LITERATUR and kaynak == "sezer_kurali":
        kaynak = "literatür"
    gosterim = "-".join(tr_kucuk(h).translate(str.maketrans({"i": "İ", "ı": "I"})).upper() if i == idx else h
                        for i, h in enumerate(heceler))
    return VurguSonucu(
        ad=ad,
        heceler=heceler,
        agirliklar=agir,
        vurgu=idx,
        gosterim=gosterim,
        kaynak=kaynak,
        kural=kural,
        dinleme="literatür örneği" if temiz in LITERATUR else "dinleme doğrulaması bekliyor",
    )


_YERLER = sorted({*IL_ADLARI, *ILCE_ADLARI}, key=lambda x: -len(x))
_YER_ANAHTAR = {katla(a): a for a in _YERLER}
_YER_KALIP = r"\b(" + "|".join(re.escape(tr_kucuk(a)) for a in _YERLER) + r")(?:['’]?([a-zçğıöşü]+))?\b"


def yer_adlarini_bul(metin: str) -> list[dict[str, Any]]:
    """Metindeki il/ilçe adlarını (ekli hâlleri dâhil) bulur ve Sezer vurgusunu ekler.

    "Kayseri'den", "kayseriden", "Ankara’ya" → kök + ek ayrılır; vurgu kökte kalır.
    """
    out: list[dict[str, Any]] = []
    low = tr_kucuk(metin or "")
    for m in derle(_YER_KALIP).finditer(low):
        kok_low = m.group(1)
        ad = _YER_ANAHTAR.get(katla(kok_low))
        if not ad:
            continue
        sonuc = vurgu(ad)
        out.append(
            {
                "bas": m.start(),
                "son": m.end(),
                "yuzey": metin[m.start():m.end()],
                "ad": ad,
                "ek": m.group(2) or "",
                **{k: v for k, v in sonuc.to_dict().items() if k != "ad"},
            }
        )
    return out


def il_tablosu() -> list[dict[str, Any]]:
    return [vurgu(ad).to_dict() for ad in IL_ADLARI]
