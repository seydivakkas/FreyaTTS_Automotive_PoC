# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı giriş noktası: müşteri cümleleri → servis kabul sonucu.

``analiz_et()`` yan etkisizdir: veritabanına yazmaz, randevu açmaz.
Hafıza yalnız okunur. İş emri taslağı ve hafızaya kayıt, operatörün açık
onayıyla ayrı uç noktalardan yapılır.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from backend.servis_kabul import SURUM
from backend.servis_kabul.baglam import BELIRTI_ADLARI, KONUM_ADLARI, KOSUL_ADLARI, LAMBA_ADLARI, SIKLIK_ADLARI, baglami_bul
from backend.servis_kabul.ek import ek_denetle
from backend.servis_kabul.guvenlik import degerlendir
from backend.servis_kabul.hafiza import (
    HafizaGorunumu,
    gecmis,
    plaka_anahtari,
    plaka_son_haneleri_dogrula,
    tarih_soyle,
    tekrar_ariza_bul,
    _tarih,
)
from backend.servis_kabul.metin import Iz, IzKumesi, tr_kucuk
from backend.servis_kabul.sezer import yer_adlarini_bul
from backend.servis_kabul.teshis import siniflandir
from backend.servis_kabul.yanit import Soru, olustur
from backend.servis_kabul.yansima import SINIFLAR, yansimalari_bul

UYARI = (
    "Kural tabanlı ön sınıflama: usta muayenesinin yerini tutmaz. Kural puanı olasılık değildir; "
    "doğruluk pilotta usta bulgularıyla ölçülmelidir."
)


@dataclass
class KabulGirdisi:
    metin: str
    gecmis: list[str] = field(default_factory=list)
    plaka: str | None = None
    kimlik_dogrulandi: bool = False
    dogrulama_yaniti: str | None = None  # plakanın son haneleri (sözlü)
    km: int | None = None
    sorulanlar: list[str] = field(default_factory=list)
    bugun: date | None = None
    kapanis: str | None = None


def _kume_olustur(parcalar: list[str]) -> IzKumesi:
    kume = IzKumesi()
    for i, p in enumerate(parcalar):
        yansimalari_bul(p, kume, i)
        baglami_bul(p, kume, i)
        for y in yer_adlarini_bul(p):
            kume.ekle(
                Iz(
                    tur="yer",
                    etiket=y["ad"],
                    metin=y["yuzey"],
                    bas=y["bas"],
                    son=y["son"],
                    aciklama=f"Sezer vurgusu: {y['gosterim']} ({y['kural']})",
                    parca=i,
                    deger=y["gosterim"],
                )
            )
    return kume


def ariza_bildirimi_mi(kume: IzKumesi) -> bool:
    sesler = [i for i in kume.tur("yansima") if i.etiket != "BELIRSIZ_SES"]
    if sesler or kume.tur("belirti") or kume.tur("lamba"):
        return True
    return bool(kume.tur("yansima") and (kume.tur("kosul") or kume.tur("konum")))


def analiz_et(girdi: KabulGirdisi, db=None) -> dict[str, Any]:
    parcalar = [p for p in (*girdi.gecmis, girdi.metin) if p and p.strip()]
    kume = _kume_olustur(parcalar)
    guvenlik = degerlendir(kume)
    hipotezler = siniflandir(kume)
    bugun = girdi.bugun or date.today()

    # ---------------------------------------------------------------- hafıza
    gorunum = HafizaGorunumu(plaka_anahtar=plaka_anahtari(girdi.plaka))
    kimlik = bool(girdi.kimlik_dogrulandi)
    if girdi.plaka and db is not None:
        gorunum.ogeler = gecmis(db, girdi.plaka)
        if not kimlik and girdi.dogrulama_yaniti:
            kimlik = plaka_son_haneleri_dogrula(girdi.plaka, girdi.dogrulama_yaniti)
        gorunum.kimlik_dogrulandi = kimlik
        gorunum.tekrar_ariza = tekrar_ariza_bul(
            [h.sistem for h in hipotezler[:2]], gorunum.ogeler, bugun=bugun, km_simdi=girdi.km
        )
    servis_sonrasi = any(i.etiket == "SERVIS_SONRASI" for i in kume.tur("baslangic"))

    hafiza_cumlesi = None
    hafiza_sorusu = None
    dogrulama_sorusu = None
    ariza = ariza_bildirimi_mi(kume)
    if ariza and guvenlik.seviye != "ACIL" and gorunum.ogeler:
        if not kimlik and "dogrulama" not in girdi.sorulanlar:
            dogrulama_sorusu = Soru(
                "dogrulama", "Kaydınıza bakabilmem için plakanızın son üç hanesini söyler misiniz?"
            )
        elif kimlik and gorunum.tekrar_ariza and "hafiza" not in girdi.sorulanlar:
            t = gorunum.tekrar_ariza[0]
            d = _tarih(t.tarih)
            zaman = tarih_soyle(d, bugun) if d else "yakın zamanda"
            hafiza_cumlesi = f"Kayıtlarımızda {zaman} {tr_kucuk(t.onarim[:1]) + t.onarim[1:]} işlemi görünüyor."
            if not servis_sonrasi:
                hafiza_sorusu = Soru("hafiza", "Bu durum o işlemden sonra mı başladı?")

    yanit = olustur(
        kume,
        guvenlik,
        hipotezler,
        hafiza_cumlesi=hafiza_cumlesi,
        hafiza_sorusu=hafiza_sorusu,
        dogrulama_sorusu=dogrulama_sorusu,
        sorulanlar=girdi.sorulanlar,
        kapanis=girdi.kapanis,
    )

    # ---------------------------------------------------------------- iş emri taslağı
    ust = hipotezler[:2]
    kontroller: list[str] = []
    for h in ust:
        for k in h.kontroller:
            if k not in kontroller:
                kontroller.append(k)
    dtc: list[dict[str, str]] = []
    for h in ust:
        for d in h.ilgili_dtc:
            if d not in dtc:
                dtc.append(d)
    sure = None
    if ust:
        sure = ust[0].tahmini_sure_dk
        if len(ust) > 1 and ust[0].kural_puani - ust[1].kural_puani <= 0.15:
            sure = max(ust[0].tahmini_sure_dk, ust[1].tahmini_sure_dk)

    def adlar(tur: str, sozluk: dict[str, str]) -> list[str]:
        return [sozluk.get(e, e) for e in kume.etiketler(tur)]

    is_emri = {
        "durum": "TASLAK — servis danışmanı onayı gerekir",
        "musteri_ifadesi": " / ".join(parcalar),
        "ses_imzasi": [
            {
                "sinif": i.etiket,
                "ad": SINIFLAR[i.etiket].ad,
                "yuzey": i.metin,
                "cozumleme": i.cozumleme,
                "guven": i.guven,
            }
            for i in kume.tur("yansima")
        ],
        "belirtiler": adlar("belirti", BELIRTI_ADLARI),
        "ikaz_lambalari": [
            LAMBA_ADLARI.get(i.etiket, i.etiket) + (f" ({i.deger})" if i.deger else "") for i in kume.tur("lamba")
        ],
        "kosullar": adlar("kosul", KOSUL_ADLARI),
        "konum": adlar("konum", KONUM_ADLARI),
        "baslangic": [i.metin for i in kume.tur("baslangic")],
        "siklik": adlar("siklik", SIKLIK_ADLARI),
        "guvenlik_seviyesi": guvenlik.seviye,
        "on_kontrol_listesi": kontroller,
        "tahmini_sure_dk": sure,
        "uzmanlik": ust[0].uzmanlik if ust else None,
        "ilgili_dtc": dtc,
        "tekrar_ariza_incelemesi": bool(gorunum.tekrar_ariza) or servis_sonrasi,
    }

    return {
        "surum": SURUM,
        "ariza_bildirimi": ariza,
        "parcalar": parcalar,
        "izler": [i.to_dict() for i in sorted(kume.izler, key=lambda i: (i.parca, i.bas))],
        "guvenlik": guvenlik.to_dict(),
        "hipotezler": [h.to_dict() for h in hipotezler],
        "servis_sonrasi_basladi": servis_sonrasi,
        "hafiza": gorunum.to_dict() if (girdi.plaka and db is not None) else None,
        "yanit": yanit.to_dict(),
        "yanit_ek_denetimi": ek_denetle(yanit.metin),
        "yer_adlari": [y for p in parcalar for y in yer_adlarini_bul(p)],
        "is_emri_taslagi": is_emri,
        "uyari": UYARI,
    }
