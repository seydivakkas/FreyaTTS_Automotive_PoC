# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı: ön sınıflama, güvenlik, Araç Hafızası (SK50–SK69)."""

import uuid
from datetime import date

import pytest

from backend.db import CallerProfile, Session
from backend.servis_kabul import hafiza
from backend.servis_kabul.motor import KabulGirdisi, analiz_et

BUGUN = date(2026, 12, 5)


def _analiz(metin: str, **kw):
    return analiz_et(KabulGirdisi(metin=metin, bugun=BUGUN, **kw))


def _ust(sonuc) -> str:
    return sonuc["hipotezler"][0]["kod"] if sonuc["hipotezler"] else ""


@pytest.mark.parametrize(
    "metin,beklenen",
    [
        ("Arabam fren yapınca gıcır gıcır ediyor", "FREN_BALATA"),
        ("Tümsekten geçerken sağ önden takırtı geliyor", "ON_DUZEN"),
        ("Direksiyonu tam kırınca sol önden tıkır tıkır ses geliyor", "AKS_KAFASI"),
        ("Marşa basıyorum tık tık yapıyor ama çalışmıyor", "MARS_AKU"),
        ("Sabahları ilk çalıştırınca motordan tıkırtı geliyor", "SUPAP_ITICI"),
        ("Aracın altından şıngır şıngır bir ses var rölantide", "EGZOZ_KALKAN"),
        ("Vites değiştirirken kütür kütür ses geliyor", "SANZIMAN"),
        ("Rölantide araba tekliyor", "ATESLEME"),
    ],
)
def test_sk50_on_siniflama(metin, beklenen):
    """SK50: Ses imzası + koşul + konum doğru sistemi öne çıkarır (kural puanı, olasılık değil)."""
    assert _ust(_analiz(metin)) == beklenen


def test_sk51_rulman_lastik_ayirt_sorusu():
    """SK51: Yakın iki aday varsa onları ayıran soru sorulur."""
    s = _analiz("Otoyolda 90'ın üstünde uğultu başladı, hızlandıkça artıyor")
    kodlar = [h["kod"] for h in s["hipotezler"]]
    assert kodlar[:2] == ["TEKER_RULMANI", "LASTIK_ASINMA"]
    assert s["yanit"]["soru"]["amac"] == "ayirt_edici" and "Virajda" in s["yanit"]["soru"]["metin"]


def test_sk52_dtc_yalniz_kayittan():
    """SK52: İlgili DTC'ler yalnız DTC_REGISTRY'den gelir."""
    from backend.diagnostics import DTC_REGISTRY

    s = _analiz("Motor arıza lambası yanıp sönüyor, rölantide araba tekliyor")
    kodlar = {d["kod"] for h in s["hipotezler"] for d in h["ilgili_dtc"]}
    assert kodlar and kodlar <= set(DTC_REGISTRY)


def test_sk53_acil_bayrak_soru_sormaz():
    """SK53: Kırmızı yağ lambası ACIL; soru yok, 112 ve yol yardım önerisi var."""
    s = _analiz("Yağ lambası yandı, motor da ısınıyor")
    assert s["guvenlik"]["seviye"] == "ACIL"
    assert s["yanit"]["soru"] is None
    assert "112" in s["yanit"]["metin"] and "kullanmamanızı" in s["yanit"]["metin"]


def test_sk54_bugun_seviyesi():
    """SK54: Frende metal sürtünmesi ve yanıp sönen lamba BUGUN."""
    assert _analiz("Fren yapınca metal metale sürtünme sesi var")["guvenlik"]["seviye"] == "BUGUN"
    assert _analiz("Motor arıza lambası yanıp sönüyor")["guvenlik"]["seviye"] == "BUGUN"


def test_sk55_yanki_sozcuk_hizalama_ve_ek():
    """SK55: Leyla müşterinin sözcüğünü (gıcırtı) okunuşa uygun ekle geri söyler; ek denetimi temiz."""
    s = _analiz("Gaz verince turbodan ıslık sesi geliyor")
    assert s["yanit"]["metin"].startswith("Gaz verirken kaputun altından gelen ıslık sesini not aldım.")
    assert s["yanit_ek_denetimi"] == []


def test_sk56_soru_tekrarlanmaz():
    """SK56: Müşterinin zaten söylediği bilgi sorulmaz; sorulan amaç tekrar sorulmaz."""
    s = _analiz("Sabahları ilk çalıştırınca motordan tıkırtı geliyor, ısınınca geçiyor")
    assert "ısındıktan sonra" not in (s["yanit"]["soru"] or {}).get("metin", "")
    s2 = _analiz("Fren yapınca gıcırtı var", sorulanlar=["konum"])
    assert (s2["yanit"]["soru"] or {}).get("amac") != "konum"


def test_sk57_ariza_olmayan_cumle():
    """SK57: Randevu cümlesi arıza bildirimi sayılmaz."""
    assert _analiz("Merhaba, ekspertiz randevusu almak istiyorum")["ariza_bildirimi"] is False
    assert _analiz("Sesim geliyor mu?")["ariza_bildirimi"] is False


@pytest.fixture
def ahmet():
    plaka = f"61 TS {uuid.uuid4().int % 900 + 100}"
    with Session() as db:
        p = CallerProfile(
            phone="0532" + str(uuid.uuid4().int)[:7],
            plate=plaka,
            name="Test Müşteri",
            maintenance_history_json='[{"date": "2026-09-12", "km": 45000, "item": "Ön fren balatası ve disk değişimi"},'
            ' {"date": "2026-03-05", "km": 30000, "item": "30.000 km periyodik bakım"}]',
        )
        db.add(p)
        db.commit()
    yield plaka
    with Session() as db:
        hafiza.unut(db, plaka)


def test_sk60_riza_ve_kaynak_zorunlu(ahmet):
    """SK60: Rıza yoksa yazılmaz; kaynak etiketi zorunlu; idempotency anahtarı tekrar yazmaz."""
    with Session() as db:
        with pytest.raises(hafiza.HafizaRizaYok):
            hafiza.kaydet(db, plaka=ahmet, tur="sikayet", ozet="gıcırtı", kaynak="musteri_beyani")
        with pytest.raises(ValueError):
            hafiza.kaydet(db, plaka=ahmet, tur="sikayet", ozet="gıcırtı", kaynak="tahmin", riza=True)
        a, yeni = hafiza.kaydet(
            db, plaka=ahmet, tur="sikayet", ozet="Fren gıcırtısı", kaynak="musteri_beyani", riza=True, idempotency_key="sk60-key-1"
        )
        b, yeni2 = hafiza.kaydet(
            db, plaka=ahmet, tur="sikayet", ozet="Fren gıcırtısı", kaynak="musteri_beyani", riza=True, idempotency_key="sk60-key-1"
        )
        assert yeni and not yeni2 and a.id == b.id


def test_sk61_crm_ve_hafiza_birlesik_gecmis(ahmet):
    """SK61: CRM bakım geçmişi salt okunur eklenir, sistemlere eşlenir, tarihe göre sıralanır."""
    with Session() as db:
        ogeler = hafiza.gecmis(db, ahmet.replace(" ", ""))
    assert [o.sistem for o in ogeler][:2] == ["fren", "bakim"]
    assert all(o.kaynak == "servis_kaydi" for o in ogeler)


def test_sk62_tekrar_ariza_esigi():
    """SK62: Aynı sistem 90 gün içinde onarıldıysa tekrar arıza; dışındaysa değil."""
    o = hafiza.HafizaOgesi(tur="onarim", sistem="fren", ozet="Balata", kaynak="servis_kaydi", tarih="2026-09-12")
    assert hafiza.tekrar_ariza_bul(["fren"], [o], bugun=BUGUN)
    assert not hafiza.tekrar_ariza_bul(["fren"], [o], bugun=date(2027, 3, 1))
    assert not hafiza.tekrar_ariza_bul(["rulman"], [o], bugun=BUGUN)


def test_sk63_plaka_son_hane_dogrulama():
    """SK63: ADR-F3-01 — plakanın son haneleri sözlü söylenebilir."""
    assert hafiza.plaka_son_haneleri_dogrula("61 TS 061", "sıfır altmış bir")
    assert hafiza.plaka_son_haneleri_dogrula("34 BJK 1903", "on dokuz sıfır üç")
    assert not hafiza.plaka_son_haneleri_dogrula("61 TS 061", "altmış iki")


def test_sk64_kimliksiz_hatirlatma_yok(ahmet):
    """SK64: Kimlik doğrulanmadan Leyla kayıt ayrıntısı söylemez; doğrulama sorar."""
    with Session() as db:
        s = analiz_et(KabulGirdisi(metin="Fren yapınca gıcırtı var", plaka=ahmet, bugun=BUGUN), db)
    assert s["yanit"]["soru"]["amac"] == "dogrulama"
    assert "Eylül" not in s["yanit"]["metin"] and "balata" not in s["yanit"]["metin"].lower()
    assert s["hafiza"]["tekrar_ariza"], "personel görünümünde tekrar arıza işareti olmalı"


def test_sk65_dogrulanmis_hafiza_cumlesi(ahmet):
    """SK65: Doğrulamadan sonra tarih okunuşa uygun ekle söylenir ve iş emri incelemeye işaretlenir."""
    son_uc = ahmet.split()[-1]
    with Session() as db:
        s = analiz_et(
            KabulGirdisi(metin="Fren yapınca gıcırtı var", plaka=ahmet, dogrulama_yaniti=son_uc, sorulanlar=["dogrulama"], bugun=BUGUN),
            db,
        )
    assert "Kayıtlarımızda 12 Eylül'de ön fren balatası ve disk değişimi işlemi görünüyor." in s["yanit"]["metin"]
    assert s["is_emri_taslagi"]["tekrar_ariza_incelemesi"] is True


def test_sk66_llm_baglami_kisisel_veri_icermez(ahmet):
    """SK66: LLM bağlamında ad, telefon, plaka yok."""
    with Session() as db:
        ogeler = hafiza.gecmis(db, ahmet)
    satirlar = " ".join(hafiza.llm_baglami(ogeler))
    assert "Test" not in satirlar and "TS" not in satirlar and "0532" not in satirlar


def test_sk67_unut(ahmet):
    """SK67: Unut, Usta Kulağı kayıtlarını siler; CRM'e dokunmaz."""
    with Session() as db:
        hafiza.kaydet(db, plaka=ahmet, tur="tercih", ozet="Sabah saatlerini tercih ediyor", kaynak="musteri_beyani", riza=True)
        assert hafiza.unut(db, ahmet) >= 1
        assert all(o.kaynak == "servis_kaydi" for o in hafiza.gecmis(db, ahmet))


def test_sk90_yanit_plani_c7_c6():
    """SK90: Yanıt C7 ResponsePlan + C6 TurnContext biçiminde; LLM çağrısı 0."""
    p = _analiz("Arabam fren yapınca gıcır gıcır ediyor")["yanit"]["plan"]
    assert [s["kind"] for s in p["segments"]] == ["info", "question"]
    assert p["turn_context"]["freya_utterance_kind"] == "question"
    assert p["turn_context"]["expected_slot"] == "free_text"
    assert p["source_path"] == "fast" and p["llm_cagrisi"] == 0
    assert "gıcırtıyı" in p["segments"][0]["focus"]


def test_sk91_sakin_ses_ciddi_uyari():
    """SK91: PLANLI arızada alarm tonu yok; ACIL güvenlik parçası kesilemez ve emniyet profilinde."""
    planli = _analiz("Arabam fren yapınca gıcır gıcır ediyor")["yanit"]["plan"]["segments"]
    assert all(s["prozodi"]["niyet"] == "servis_randevu" for s in planli)
    acil = _analiz("Yağ lambası yandı, motor da ısınıyor")["yanit"]["plan"]["segments"]
    guv = [s for s in acil if s["parca"] == "guvenlik"][0]
    assert guv["kind"] == "safety" and guv["interruptible"] is False
    assert guv["prozodi"]["niyet"] == "emniyet_uyarisi" and guv["prozodi"]["hiz"] < 1.0
    bugun = _analiz("Motor arıza lambası yanıp sönüyor, rölantide tekliyor")["yanit"]["plan"]["segments"]
    assert [s for s in bugun if s["parca"] == "guvenlik"][0]["prozodi"]["niyet"] == "uyari"


@pytest.mark.parametrize(
    "metin,slot",
    [
        ("Marşa basıyorum tık tık yapıyor ama çalışmıyor", "yes_no"),
        ("Arabam fren yapınca gıcır gıcır ediyor", "free_text"),
        ("Yağ lambası yandı, motor da ısınıyor", "none"),
    ],
)
def test_sk92_beklenen_slot(metin, slot):
    """SK92: Sorunun biçimine göre F1/F2'ye beklenen yanıt türü bildirilir."""
    assert _analiz(metin)["yanit"]["plan"]["turn_context"]["expected_slot"] == slot


def test_sk93_dogrulama_sorusu_plaka_slotu(ahmet):
    """SK93: Kimlik doğrulama sorusunda beklenen yanıt 'plate' (rakam odaklı tanıma)."""
    with Session() as db:
        s = analiz_et(KabulGirdisi(metin="Fren yapınca gıcırtı var", plaka=ahmet, bugun=BUGUN), db)
    assert s["yanit"]["plan"]["turn_context"]["expected_slot"] == "plate"
