# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı (servis kabul) uç noktaları.

* ``analiz`` ve ``hafiza`` uç noktaları ``SERVIS_KABUL_ENABLED`` bayrağına
  bağlıdır; bayrak kapalıyken 404 döner ve hiçbir veri okunmaz/yazılmaz.
* ``ek``, ``ek-denetle`` ve ``sezer`` saf dilbilim araçlarıdır (yan etkisiz).
* Hafızaya yazma: rıza + kaynak etiketi + idempotency anahtarı zorunlu.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend import db as db_module
from backend.config import settings
from backend.deps import auth
from backend.servis_kabul import SURUM
from backend.servis_kabul import hafiza as hafiza_mod
from backend.servis_kabul.ek import EK_ADLARI, EK_SABLONLARI, ek_denetle, ek_duzelt, ekle
from backend.servis_kabul.motor import UYARI, KabulGirdisi, analiz_et
from backend.servis_kabul.sezer import il_tablosu, vurgu, yer_adlarini_bul

router = APIRouter(prefix="/api/servis-kabul", tags=["servis-kabul"])

ORNEKLER = [
    {"baslik": "Fren gıcırtısı", "metin": "Merhaba, arabam fren yapınca gıcır gıcır ediyor, üç gündür böyle."},
    {"baslik": "Tümsekte takırtı", "metin": "Tümsekten geçerken sağ önden takırtı geliyor, arada bir oluyor."},
    {"baslik": "Uğultu", "metin": "Otoyolda 90'ın üstünde bir uğultu başladı, hızlandıkça artıyor."},
    {"baslik": "Marş tık tık", "metin": "Marşa basıyorum tık tık yapıyor ama çalışmıyor."},
    {"baslik": "Kırmızı bayrak", "metin": "Yağ lambası yandı, bir de motor ısınıyor galiba."},
    {"baslik": "Ses sembolizmi", "metin": "Torpidodan zırrr diye bir ses geliyor."},
    {"baslik": "ASCII ASR", "metin": "arabam frene basinca gicirdiyor"},
    {"baslik": "Tekrar arıza (hafıza)", "metin": "Frenlerden gıcırtı geliyor, fren yapınca daha çok.", "plaka": "61 TS 061"},
]


def _acik_mi() -> None:
    if not settings.servis_kabul_enabled:
        raise HTTPException(404, "Usta Kulağı kapalı. Açmak için .env içinde SERVIS_KABUL_ENABLED=true yapın.")


class AnalizIstegi(BaseModel):
    metin: str = Field(..., min_length=1, max_length=2000)
    gecmis: list[str] = Field(default_factory=list, max_length=8)
    plaka: str | None = Field(default=None, max_length=32)
    kimlik_dogrulandi: bool = False
    dogrulama_yaniti: str | None = Field(default=None, max_length=120)
    km: int | None = Field(default=None, ge=0, le=2_000_000)
    sorulanlar: list[str] = Field(default_factory=list, max_length=10)


class EkIstegi(BaseModel):
    yazilis: str = Field(..., min_length=1, max_length=80)
    ek_turu: str
    okunus: str | None = Field(default=None, max_length=120)


class MetinIstegi(BaseModel):
    metin: str = Field(..., min_length=1, max_length=4000)


class HafizaIstegi(BaseModel):
    plaka: str = Field(..., min_length=5, max_length=32)
    tur: str
    ozet: str = Field(..., min_length=1, max_length=500)
    kaynak: str
    sistem: str = Field(default="", max_length=40)
    km: int | None = Field(default=None, ge=0, le=2_000_000)
    olay_tarihi: str | None = Field(default=None, max_length=40)
    idempotency_key: str = Field(..., min_length=8, max_length=80)
    riza: bool = False


@router.get("/durum", dependencies=[Depends(auth)])
def durum():
    return {
        "enabled": settings.servis_kabul_enabled,
        "surum": SURUM,
        "max_soru": settings.servis_kabul_max_soru,
        "uyari": UYARI,
        "ek_turleri": [{"kod": k, "ad": EK_ADLARI[k]} for k in EK_SABLONLARI],
        "olcum": {
            "durum": "NOT_RUN",
            "not": "Sınıflandırma doğruluğu ölçülmedi; pilotta usta bulgularıyla karşılaştırılacak.",
        },
    }


@router.get("/ornekler", dependencies=[Depends(auth)])
def ornekler():
    return {"etiket": "örnek (sentetik müşteri cümleleri)", "ornekler": ORNEKLER}


@router.post("/analiz", dependencies=[Depends(auth)])
def analiz(istek: AnalizIstegi):
    _acik_mi()
    girdi = KabulGirdisi(
        metin=istek.metin,
        gecmis=istek.gecmis,
        plaka=istek.plaka,
        kimlik_dogrulandi=istek.kimlik_dogrulandi,
        dogrulama_yaniti=istek.dogrulama_yaniti,
        km=istek.km,
        sorulanlar=istek.sorulanlar,
        bugun=date.today(),
    )
    with db_module.Session() as db:
        return analiz_et(girdi, db if istek.plaka else None)


@router.post("/ek", dependencies=[Depends(auth)])
def ek_uret(istek: EkIstegi):
    if istek.ek_turu not in EK_SABLONLARI:
        raise HTTPException(422, f"Bilinmeyen ek türü. Geçerli: {', '.join(EK_SABLONLARI)}")
    return ekle(istek.yazilis, istek.ek_turu, okunus=istek.okunus).to_dict()


@router.post("/ek-denetle", dependencies=[Depends(auth)])
def ek_denetim(istek: MetinIstegi):
    return {"sorunlar": ek_denetle(istek.metin), "duzeltilmis": ek_duzelt(istek.metin)}


@router.get("/sezer", dependencies=[Depends(auth)])
def sezer(ad: str = Query(..., min_length=2, max_length=60)):
    bulunan = yer_adlarini_bul(ad)
    return {"vurgu": vurgu(bulunan[0]["ad"] if bulunan else ad).to_dict(), "tanindi": bool(bulunan)}


@router.get("/sezer/iller", dependencies=[Depends(auth)])
def sezer_iller():
    return {
        "not": "FreyaTTS'e vurgu işareti gönderilmez; bu tablo dinleme QA'sı ve prozodi planı için meta veridir.",
        "iller": il_tablosu(),
    }


@router.get("/hafiza/{plaka}", dependencies=[Depends(auth)])
def hafiza_getir(plaka: str):
    _acik_mi()
    with db_module.Session() as db:
        ogeler = hafiza_mod.gecmis(db, plaka)
    return {
        "plaka_anahtar": hafiza_mod.plaka_anahtari(plaka),
        "gorunum": "personel (kimlik doğrulaması arayana söylenecek cümleler için ayrıca gerekir)",
        "ogeler": [o.to_dict() for o in ogeler],
        "llm_baglami": hafiza_mod.llm_baglami(ogeler),
    }


@router.post("/hafiza", dependencies=[Depends(auth)])
def hafiza_kaydet(istek: HafizaIstegi):
    _acik_mi()
    with db_module.Session() as db:
        try:
            kayit, yeni = hafiza_mod.kaydet(
                db,
                plaka=istek.plaka,
                tur=istek.tur,
                ozet=istek.ozet,
                kaynak=istek.kaynak,
                sistem=istek.sistem,
                km=istek.km,
                olay_tarihi=istek.olay_tarihi,
                idempotency_key=istek.idempotency_key,
                riza=istek.riza,
            )
        except hafiza_mod.HafizaRizaYok as e:
            raise HTTPException(409, str(e))
        except ValueError as e:
            raise HTTPException(422, str(e))
        return {"id": kayit.id, "yeni": yeni, "plaka_anahtar": kayit.plaka_anahtar, "sistem": kayit.sistem}


@router.delete("/hafiza/{plaka}", dependencies=[Depends(auth)])
def hafiza_unut(plaka: str):
    _acik_mi()
    with db_module.Session() as db:
        silinen = hafiza_mod.unut(db, plaka)
    return {
        "silinen": silinen,
        "not": "Usta Kulağı hafızası silindi. CRM bakım kayıtları için KVKK silme talebi sürecini kullanın.",
    }
