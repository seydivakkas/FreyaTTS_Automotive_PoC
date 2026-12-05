# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı API ve diyalog bağlantısı; bayrak kapalıyken davranış değişmez (SK70–SK89)."""

import base64

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import dialogue
from backend.caller_memory import seed_default_profiles
from backend.config import settings
from backend.db import Session
from backend.routers import servis_kabul as router_mod


@pytest.fixture
def istemci(monkeypatch):
    monkeypatch.setattr(settings, "admin_password", "test-parola")
    app = FastAPI()
    app.include_router(router_mod.router)
    tok = base64.b64encode(b"admin:test-parola").decode()
    c = TestClient(app)
    c.headers.update({"Authorization": f"Basic {tok}"})
    return c


def test_sk70_bayrak_kapaliyken_404(istemci, monkeypatch):
    """SK70: Bayrak kapalıyken analiz ve hafıza uç noktaları kapalıdır."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", False)
    assert istemci.get("/api/servis-kabul/durum").json()["enabled"] is False
    assert istemci.post("/api/servis-kabul/analiz", json={"metin": "fren gıcırdıyor"}).status_code == 404
    assert istemci.get("/api/servis-kabul/hafiza/61TS061").status_code == 404


def test_sk71_kimliksiz_istek_reddedilir(monkeypatch):
    """SK71: Uç noktalar kimlik doğrulaması ister."""
    monkeypatch.setattr(settings, "admin_password", "test-parola")
    app = FastAPI()
    app.include_router(router_mod.router)
    assert TestClient(app).get("/api/servis-kabul/durum").status_code == 401


def test_sk72_analiz_ve_hafiza_akisi(istemci, monkeypatch):
    """SK72: Analiz yan etkisiz; hafızaya yazma rıza + idempotency ister; unut siler."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    r = istemci.post("/api/servis-kabul/analiz", json={"metin": "Fren yapınca gıcır gıcır ediyor"})
    assert r.status_code == 200
    body = r.json()
    assert body["hipotezler"][0]["kod"] == "FREN_BALATA"
    assert body["is_emri_taslagi"]["durum"].startswith("TASLAK")
    kayit = {
        "plaka": "06 SK 072",
        "tur": "sikayet",
        "ozet": "Fren yapınca gıcırtı",
        "kaynak": "musteri_beyani",
        "idempotency_key": "sk72-idem-0001",
    }
    assert istemci.post("/api/servis-kabul/hafiza", json=kayit).status_code == 409
    ilk = istemci.post("/api/servis-kabul/hafiza", json={**kayit, "riza": True}).json()
    ikinci = istemci.post("/api/servis-kabul/hafiza", json={**kayit, "riza": True}).json()
    assert ilk["yeni"] is True and ikinci["yeni"] is False and ilk["id"] == ikinci["id"]
    assert ilk["sistem"] == "fren"
    assert len(istemci.get("/api/servis-kabul/hafiza/06SK072").json()["ogeler"]) == 1
    assert istemci.delete("/api/servis-kabul/hafiza/06 SK 072").json()["silinen"] == 1


def test_sk73_dilbilim_araclari(istemci):
    """SK73: Ek ve Sezer araçları bayraktan bağımsız, yan etkisiz."""
    assert istemci.post("/api/servis-kabul/ek", json={"yazilis": "Renault", "ek_turu": "ilgi"}).json()["yazili"] == "Renault'nun"
    assert istemci.post("/api/servis-kabul/ek", json={"yazilis": "x", "ek_turu": "yok"}).status_code == 422
    assert istemci.get("/api/servis-kabul/sezer", params={"ad": "Kayseri'den"}).json()["vurgu"]["gosterim"] == "KAY-se-ri"
    assert len(istemci.get("/api/servis-kabul/sezer/iller").json()["iller"]) == 81
    d = istemci.post("/api/servis-kabul/ek-denetle", json={"metin": "Yarın 15.00’da"}).json()
    assert d["duzeltilmis"] == "Yarın 15.00’te"


async def test_sk80_bayrak_kapaliyken_diyalog_degismez(monkeypatch):
    """SK80: SERVIS_KABUL_ENABLED=false → arıza cümlesi Usta Kulağı'na girmez (sahte LLM, ağ yok)."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", False)
    llm_cagrilari = []

    async def sahte_chat(messages):
        llm_cagrilari.append(messages[-1]["content"])
        yield "{}"

    def yasak(*_a, **_k):
        raise AssertionError("bayrak kapalıyken Usta Kulağı çağrılmamalı")

    monkeypatch.setattr(dialogue.models, "chat", sahte_chat)
    monkeypatch.setattr(dialogue.Dialogue, "_servis_kabul_turu", yasak)
    d = dialogue.Dialogue("SK80")
    ans = await d.answer("Arabam fren yapınca gıcır gıcır ediyor.")
    assert d.servis_kabul is None
    assert "not aldım" not in ans


async def test_sk81_kabul_turu_ve_soru_butcesi(monkeypatch):
    """SK81: Arıza anlatımı → yankı + tek soru; soru bütçesi bitince randevuya bağlanır."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    monkeypatch.setattr(settings, "servis_kabul_max_soru", 2)
    d = dialogue.Dialogue("SK81")
    r1 = await d.answer("Arabam fren yapınca gıcır gıcır ediyor.")
    assert r1.startswith("Fren yaparken gelen gıcırtıyı not aldım.") and r1.endswith("?")
    r2 = await d.answer("Önden geliyor.")
    assert r2.startswith("Anladım")
    r3 = await d.answer("İki gündür böyle.")
    assert "adınızı ve soyadınızı" in r3
    assert d.servis_kabul["bekleyen"] is None
    assert d.servis_kabul["sonuc"]["hipotezler"][0]["kod"] == "FREN_BALATA"
    assert "Ön kabul: Fren balatası" in d.get_transfer_summary()


async def test_sk82_dogrulama_ile_hafiza(monkeypatch):
    """SK82: Kayıtlı arayan → önce plaka son haneleri, sonra kayda dayalı soru."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    with Session() as db:
        seed_default_profiles(db)
    d = dialogue.Dialogue("SK82", customer_phone="05321234567")
    r1 = await d.answer("Frenlerden gıcırtı geliyor, fren yapınca daha çok.")
    assert "son üç hanesini" in r1 and "balata" not in r1.lower()
    r2 = await d.answer("sıfır altmış bir")
    assert r2.startswith("Teşekkürler, kaydınızı buldum.")
    assert "ön fren balatası ve disk değişimi" in r2


async def test_sk83_yanlis_dogrulama_bilgi_vermez(monkeypatch):
    """SK83: Eşleşmeyen son haneler → kayıt ayrıntısı söylenmez."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    with Session() as db:
        seed_default_profiles(db)
    d = dialogue.Dialogue("SK83", customer_phone="05321234567")
    await d.answer("Frenlerden gıcırtı geliyor, fren yapınca daha çok.")
    r2 = await d.answer("dokuz dokuz dokuz")
    assert "eşleşmedi" in r2 and "balata" not in r2.lower()


async def test_sk84_randevu_cumlesi_normal_akista(monkeypatch):
    """SK84: Arıza olmayan cümlede normal randevu akışı sürer."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    d = dialogue.Dialogue("SK84")
    ans = await d.answer("Merhaba, ekspertiz randevusu almak istiyorum.")
    assert d.servis_kabul is None and "Adınızı" in ans


async def test_sk85_teyit_beklerken_devreye_girmez(monkeypatch):
    """SK85: Randevu teyidi beklenirken Usta Kulağı araya girmez."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    async def sahte_chat(messages):
        yield "{}"

    monkeypatch.setattr(dialogue.models, "chat", sahte_chat)
    d = dialogue.Dialogue("SK85")
    d.awaiting = True
    ans = await d.answer("fren yapınca gıcırtı da var")
    assert d.servis_kabul is None
    assert "not aldım" not in ans


async def test_sk86_kabul_turu_llm_cagirmaz(monkeypatch):
    """SK86: Bayrak açıkken arıza anlatımı turu LLM'e gitmez (kural tabanlı hızlı yol)."""
    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    cagri = []

    async def sahte_chat(messages):
        cagri.append(1)
        yield "{}"

    monkeypatch.setattr(dialogue.models, "chat", sahte_chat)
    d = dialogue.Dialogue("SK86")
    await d.answer("Tümsekten geçerken sağ önden takırtı geliyor.")
    await d.answer("İki haftadır.")
    assert cagri == []


def test_sk87_dinleme_seti_uretici(tmp_path):
    """SK87: Dinleme seti DINLEME_QA sütunlarıyla üretilir; hiçbir satır 'dinlendi' sayılmaz."""
    from scripts import usta_kulagi_dinleme_seti as ds

    satirlar = ds.satirlari_uret()
    ds.yaz_csv(satirlar, tmp_path / "set.csv")
    assert len(satirlar) >= 100
    assert {s["Durum"] for s in satirlar} == {"Dinlenmedi"}
    senaryolar = {s["Senaryo"] for s in satirlar}
    assert {"Teknokent brifi örnek cümlesi", "Söylenişe göre ek", "Noktalı saat + ek", "Yer adı vurgusu (Sezer)"} <= senaryolar
    saat = next(s for s in satirlar if s["Test ID"] == "SAAT-15.00")
    assert saat["Yazılı metin"] == "Yarın 15.00'te sizi bekliyoruz." and "on beşte" in saat["Beklenen TTS metni"]
    assert (tmp_path / "set.csv").read_text(encoding="utf-8-sig").startswith("QA ID,Test ID")


async def test_sk88_tekrar_soru_butcesini_harcamaz(monkeypatch):
    from backend import dialogue

    monkeypatch.setattr(settings, "servis_kabul_enabled", True)
    monkeypatch.setattr(settings, "servis_kabul_max_soru", 1)
    gorusme = dialogue.Dialogue("SK88")
    await gorusme.answer("Arabam fren yapınca gıcır gıcır ediyor.")
    durum = gorusme.servis_kabul
    soru = durum["sonuc"]["yanit"]["soru"]["metin"]
    assert await gorusme.answer("Tekrar eder misiniz?") == soru
    assert len(durum["sorulanlar"]) == 1
    assert len(durum["gecmis"]) == 1

    cevap = await gorusme.answer("Bilmiyorum.")
    assert "adınızı ve soyadınızı" in cevap
    assert "Bilmiyorum" not in durum["sonuc"]["is_emri_taslagi"]["musteri_ifadesi"]
    assert durum["sonuc"]["yanit"]["metin"] == cevap
    assert durum["sonuc"]["yanit"]["plan"]["turn_context"]["expected_slot"] == "customer_name"

    gorusme.reset_for_next_vehicle()
    assert gorusme.servis_kabul is None
