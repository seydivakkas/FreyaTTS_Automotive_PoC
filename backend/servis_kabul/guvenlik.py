# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Kırmızı bayraklar: önce can güvenliği, sonra randevu.

Üç düzey:

* ``ACIL``   — Aracı kullanmaya devam etmeyin; yol yardım/çekici önerilir.
* ``BUGUN``  — Uzun yol yapmadan, en kısa sürede kontrol.
* ``PLANLI`` — Normal servis randevusu.

Var olan ``automotive_dispatch.dispatch_emergency`` (kaza, yangın, fren
tutmuyor) diyalogda bu katmandan önce çalışmaya devam eder; burası onun
yakalamadığı, servis hattına gelen "sessiz" kırmızı bayrakları kapsar
(kırmızı yağ lambası, yakıt kokusu, metal-metal fren sesi …).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from backend.servis_kabul.metin import IzKumesi

SEVIYE_SIRASI = {"PLANLI": 0, "BUGUN": 1, "ACIL": 2}

_ACIL = {
    "FREN_PEDAL_BOS": "Fren pedalı boşa gidiyor — fren sistemi güvenilir değil.",
    "DIREKSIYON_KILIT": "Direksiyon kilitlenmesi bildirildi.",
    "LASTIK_PATLAK": "Lastik patlak veya basınç kaybı var.",
    "HARARET": "Motor hararet yapıyor — devam etmek motora kalıcı zarar verebilir.",
    "DUMAN": "Araçtan duman geldiği bildirildi.",
    "KOKU_YAKIT": "Yakıt kokusu yangın riski taşır.",
    "SIZINTI_FREN": "Fren hidroliği sızıntısı bildirildi.",
    "LAMBA_YAG": "Yağ basıncı lambası yanıyor — motoru çalıştırmayın.",
    "LAMBA_HARARET": "Hararet lambası yanıyor.",
    "LAMBA_FREN": "Fren uyarı lambası yanıyor (hidrolik seviyesi düşük olabilir).",
}
_BUGUN = {
    "LAMBA_ABS": "ABS uyarısı: fren çalışır ancak kilitlenme önleme devre dışı olabilir.",
    "LAMBA_AIRBAG": "Hava yastığı sistemi uyarısı.",
    "LAMBA_AKU": "Şarj sistemi uyarısı — araç yolda kalabilir.",
    "LAMBA_ESP": "Denge kontrol sistemi uyarısı.",
    "TEKLEME": "Tekleme katalitik konvertöre zarar verebilir.",
    "DIREKSIYON_SERT": "Direksiyon sertleşmesi direksiyon yardımında arıza işareti olabilir.",
    "KOKU_YANIK": "Yanık kokusu: debriyaj, fren veya elektrik kaynaklı olabilir.",
    "STOP": "Araç seyir hâlinde stop ediyor.",
}


@dataclass
class GuvenlikSonucu:
    seviye: str = "PLANLI"
    nedenler: list[str] = field(default_factory=list)
    musteri_mesaji: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def degerlendir(kume: IzKumesi) -> GuvenlikSonucu:
    sonuc = GuvenlikSonucu()
    etiketler = set(kume.etiketler("belirti")) | set(kume.etiketler("lamba"))
    sesler = set(kume.etiketler("yansima"))
    kosullar = set(kume.etiketler("kosul"))

    def yukselt(seviye: str, neden: str) -> None:
        if SEVIYE_SIRASI[seviye] > SEVIYE_SIRASI[sonuc.seviye]:
            sonuc.seviye = seviye
        if neden not in sonuc.nedenler:
            sonuc.nedenler.append(neden)

    for e in sorted(etiketler):
        if e in _ACIL:
            yukselt("ACIL", _ACIL[e])
        elif e in _BUGUN:
            yukselt("BUGUN", _BUGUN[e])
    for iz in kume.tur("lamba"):
        if iz.etiket == "LAMBA_MOTOR" and iz.deger == "yanıp sönüyor":
            yukselt("BUGUN", "Motor arıza lambası yanıp sönüyor — ciddi tekleme işareti; yüksek devirden kaçının.")
    if "SURTUNME" in sesler and "FREN" in kosullar:
        yukselt("BUGUN", "Frende metal-metal sürtünme sesi: balata bitmiş olabilir, fren mesafesi uzar.")
    if "CEKME" in etiketler and "FREN" in kosullar:
        yukselt("BUGUN", "Fren yaparken araç bir yana çekiyor.")

    if sonuc.seviye == "ACIL":
        sonuc.musteri_mesaji = (
            "Söylediklerinize göre aracınızı şu an kullanmamanızı öneririm. "
            "Güvenli bir yerde durun; isterseniz sizi hemen yol yardım ekibimize aktarayım. "
            "Can güvenliği riski varsa lütfen 112'yi arayın."
        )
    elif sonuc.seviye == "BUGUN":
        sonuc.musteri_mesaji = (
            "Bu belirti beklememesi gereken türden; uzun yola çıkmadan aracınızı en kısa sürede görmemiz iyi olur."
        )
    return sonuc
