# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Canlı Türkçe ek hataları için regresyon (bayraktan bağımsız düzeltmeler, EK01–EK06).

Önce: diyalog teyit cümlesi "yarın 15.00’da" yazıyordu; F4 normalizasyonu noktalı
saati tanımadığı için Leyla "on beş. sıfırda" diyordu. Marka sorusu "Ford’nın",
"BMW’nın" gibi sabit ekle kuruluyordu.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import backend.dialogue as dialogue
from backend.db import Base, Quote, Slot, Vehicle
from backend.servis_kabul.ek import ek_denetle
from backend.text import normalize


@pytest.mark.parametrize(
    "girdi,beklenen",
    [
        ("Yarın 15.00’da gelin.", "Yarın on beşte gelin."),
        ("yarın 10.00’da, 2.500 TL tutarında", "yarın onda, iki bin beş yüz Türk lirası tutarında"),
        ("Saat 09.30'da uygun.", "Saat dokuz otuzda uygun."),
        ("yarın 15.00 uygun mu", "yarın on beş uygun mu"),
    ],
)
def test_ek01_noktali_saat_okunur(girdi, beklenen):
    """EK01: TDK yazımı noktalı saat (15.00) saat olarak okunur, ek okunuşa uyar."""
    assert normalize(girdi)["normalized"] == beklenen


@pytest.mark.parametrize(
    "girdi,beklenen",
    [("Motor 1.6 TDI", "Motor bir nokta altı te de i"), ("fiyat 1.250.000 TL", "fiyat bir milyon iki yüz elli bin Türk lirası")],
)
def test_ek02_motor_hacmi_ve_fiyat_etkilenmez(girdi, beklenen):
    """EK02: Noktalı saat kuralı motor hacmini ve binlik ayracı bozmaz."""
    assert normalize(girdi)["normalized"] == beklenen


@pytest.fixture
def katalog_db(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "ek.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(dialogue, "Session", factory)
    yarin = datetime.now(ZoneInfo("Europe/Istanbul")) + timedelta(days=1)
    with factory() as db:
        for ad in ("Ford Focus", "Toyota Corolla", "Renault Clio"):
            v = Vehicle(description=ad, plate="")
            db.add(v)
            db.flush()
            db.add(Quote(vehicle_id=v.id, amount_kurus=250000))
        db.add(Slot(starts_at=yarin.replace(hour=15, minute=0, second=0, microsecond=0).isoformat()))
        db.commit()
    yield factory
    engine.dispose()


@pytest.mark.parametrize("marka,soru", [("Ford", "Ford’un modeli nedir"), ("Renault", "Renault’nun modeli nedir")])
async def test_ek03_marka_sorusu_okunusa_uyar(katalog_db, marka, soru):
    """EK03: Yalnız marka söylenince sorulan soru doğru ilgi ekini kullanır."""
    d = dialogue.Dialogue(f"EK03-{marka}")
    r = await d.answer(f"{marka} için yarına ekspertiz istiyorum.")
    assert soru in r
    assert ek_denetle(r) == []


async def test_ek04_teyit_cumlesi_saat_eki(katalog_db):
    """EK04: 15.00 için teyit cümlesi '15.00’te' der ve TTS metni 'on beşte' olur."""
    d = dialogue.Dialogue("EK04")
    r1 = await d.answer("Corolla için yarın saat on beşte ekspertiz istiyorum.")
    r2 = r1 if "onaylıyor musunuz" in r1 else await d.answer("15.00 olur, plakam 34 ABC 123.")
    if "onaylıyor musunuz" not in r2:
        r2 = await d.answer("Plakam 34 ABC 123.")
    assert "15.00’te" in r2, r2
    assert "on beşte" in normalize(r2)["normalized"]
    assert ek_denetle(r2) == []
