# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı dilbilim katmanı: yansıma, bağlam, ek motoru, Sezer (SK01–SK45)."""

import pytest

from backend.servis_kabul.baglam import baglami_bul
from backend.servis_kabul.ek import ek_denetle, ek_duzelt, ekle
from backend.servis_kabul.metin import IzKumesi, esnek, tr_kucuk
from backend.servis_kabul.sezer import IL_ADLARI, vurgu, yer_adlarini_bul
from backend.servis_kabul.yansima import ses_sembolizmi, yansimalari_bul


def _kume(metin: str) -> IzKumesi:
    k = IzKumesi()
    yansimalari_bul(metin, k)
    baglami_bul(metin, k)
    return k


def test_sk01_tr_kucuk_ofset_korur():
    """SK01: Türkçe küçük harf (İ→i, I→ı) karakter ofsetini bozmaz."""
    s = "İSTANBUL'DA IŞIK"
    assert tr_kucuk(s) == "istanbul'da ışık"
    assert len(tr_kucuk(s)) == len(s)


def test_sk02_esnek_tek_yonlu():
    """SK02: Türkçe harf ASCII'yi kabul eder, tersi değil (c ≠ ç)."""
    assert esnek("gıcır") == "g[ıi]c[ıi]r"
    assert esnek("[aeıi]") == "[aeıii]"


def test_sk03_ikileme_ve_cozumleme():
    """SK03: 'gıcır gıcır' ikileme olarak çözümlenir."""
    k = _kume("Fren yapınca gıcır gıcır ediyor.")
    iz = k.tur("yansima")[0]
    assert iz.etiket == "GICIRTI"
    assert iz.cozumleme.startswith("ikileme")


@pytest.mark.parametrize(
    "metin,parca",
    [("gıcırdıyor", "-(I)yor"), ("tıkırdadı", "-DI"), ("gıcırtı", "-tI"), ("vınlıyor", "-lA-"), ("uğultu", "-tI")],
)
def test_sk04_yansima_turetimi(metin, parca):
    """SK04: -dA- / -lA- fiil ve -tI ad yapımı tanınır."""
    iz = _kume(metin).tur("yansima")[0]
    assert parca in iz.cozumleme


def test_sk05_ascii_asr_ve_yanlis_pozitif():
    """SK05: ASCII'ye düşmüş ASR yakalanır; 'çizik', 'lastik tak', 'vinç', 'tıkanık' yansıma sayılmaz."""
    assert _kume("arabam frene basinca gicirdiyor").etiketler("yansima") == ["GICIRTI"]
    for metin in ("kaputta çizik var", "lastik tak dedi usta", "vinç geldi", "filtre tıkanık"):
        assert not [i for i in _kume(metin).tur("yansima") if i.etiket != "BELIRSIZ_SES"], metin


def test_sk06_ses_sembolizmi():
    """SK06: Sözlükte olmayan 'X diye' sesi düşük güvenle sınıflanır."""
    k = _kume("Torpidodan zırrr diye bir ses geliyor")
    iz = k.tur("yansima")[0]
    assert iz.etiket == "VIZILTI" and iz.guven < 0.5
    assert ses_sembolizmi("güm")[0] == "GUMBURTU"
    assert ses_sembolizmi("pıt")[0] == "TIKIRTI"


def test_sk07_lastik_patladi_akustik_degil():
    """SK07: 'lastiğim patladı' patlama sesi değil, lastik belirtisidir."""
    k = _kume("Otoyolda lastiğim patladı")
    assert "PATLAMA" not in k.etiketler("yansima")
    assert "LASTIK_PATLAK" in k.etiketler("belirti")


@pytest.mark.parametrize(
    "metin,etiket",
    [
        ("fren yapınca", "FREN"),
        ("motor soğukken", "SOGUK"),
        ("hızlandıkça artıyor", "HIZLA_ARTAN"),
        ("marşa basınca", "MARS"),
        ("direksiyonu sola çevirince", "DIREKSIYON"),
        ("tümsekten geçerken", "TUMSEK"),
        ("klimayı açınca", "KLIMA"),
        ("frenlerde", "FREN"),
    ],
)
def test_sk10_zarf_fiil_kosullari(metin, etiket):
    """SK10: -(y)IncA, -ken, -DIkçA ile kurulan koşullar."""
    assert etiket in _kume(metin).etiketler("kosul")


def test_sk11_hiz_esigi_degeri():
    """SK11: '90'ın üstünde' hız eşiği değeriyle tutulur."""
    k = _kume("90'ın üstünde titriyor")
    hiz = [i for i in k.tur("kosul") if i.etiket == "HIZ_YUKSEK"]
    assert hiz and hiz[0].deger == "90"


@pytest.mark.parametrize(
    "metin,etiket",
    [("sağ önden", "SAG_ON"), ("motordan", "MOTOR_BOLMESI"), ("alttan", "ALT"), ("egzozdan", "EGZOZ"), ("torpidodan", "KABIN_ON")],
)
def test_sk12_ayrilma_hali_konum(metin, etiket):
    """SK12: Ayrılma hâli (-DAn) konumu taşır."""
    assert etiket in _kume(f"{metin} ses geliyor").etiketler("konum")


def test_sk13_baslangic_ve_servis_sonrasi():
    """SK13: 'üç gündür' süre; 'bakımdan sonra' tekrar arıza sinyali."""
    assert "SURE" in _kume("üç gündür böyle").etiketler("baslangic")
    assert "SERVIS_SONRASI" in _kume("bakımdan sonra başladı").etiketler("baslangic")
    assert "SERVIS_SONRASI" in _kume("o değişimden sonra başladı").etiketler("baslangic")


def test_sk14_yanip_sonen_lamba():
    """SK14: Yanıp sönen motor lambası ayrı işaretlenir."""
    iz = _kume("Motor arıza lambası yanıp sönüyor").tur("lamba")[0]
    assert iz.etiket == "LAMBA_MOTOR" and iz.deger == "yanıp sönüyor"


@pytest.mark.parametrize(
    "yazilis,tur,beklenen",
    [
        ("Peugeot", "bulunma", "Peugeot'da"),
        ("Peugeot", "ilgi", "Peugeot'nun"),
        ("Renault", "ilgi", "Renault'nun"),
        ("Renault", "yonelme", "Renault'ya"),
        ("BMW", "yonelme", "BMW'ye"),
        ("Ford", "ilgi", "Ford'un"),
        ("Opel", "ilgi", "Opel'in"),
        ("Toyota", "ilgi", "Toyota'nın"),
        ("Clio", "iyelik_2c", "Clio'nuz"),
        ("Passat", "iyelik_2c_yonelme", "Passat'ınıza"),
        ("3008", "iyelik_2c_belirtme", "3008'inizi"),
        ("15.00", "bulunma", "15.00'te"),
        ("10.00", "bulunma", "10.00'da"),
        ("13:00", "bulunma", "13:00'te"),
        ("40", "bulunma", "40'ta"),
        ("Q3", "iyelik_2c", "Q3'ünüz"),
        ("Chevrolet", "yonelme", "Chevrolet'ye"),
    ],
)
def test_sk20_soylenise_gore_ek(yazilis, tur, beklenen):
    """SK20: Ek yazılışa değil okunuşa (F4 normalizasyonu) uyar."""
    assert ekle(yazilis, tur).yazili == beklenen


def test_sk21_yazilisa_gore_farki_raporlanir():
    """SK21: Yazılışa göre seçilecek yanlış ek gerekçede gösterilir."""
    r = ekle("Peugeot", "bulunma")
    assert r.fark and r.yazilisa_gore == "Peugeot'ta" and "pejo" in r.okunus


def test_sk22_iyelikli_tamlama_ve_dort():
    """SK22: İyelikli tamlamada zamir n'si; 'dört' ünlüyle başlayan ekte yumuşar (sesli biçim)."""
    assert ekle("motor tarafı", "ayrilma").yazili == "motor tarafından"
    assert ekle("ıslık sesi", "belirtme").yazili == "ıslık sesini"
    assert ekle("sağ ön taraf", "ayrilma").yazili == "sağ ön taraftan"
    r = ekle("4", "belirtme")
    assert r.yazili == "4'ü" and r.sesli == "dördü"


def test_sk23_ek_denetcisi():
    """SK23: Kalıp metindeki sabit ek hataları bulunur ve düzeltilir."""
    metin = "Yarın 15.00’da gelin. Ford’nın modeli nedir? Toyota’nın modeli nedir?"
    sorunlar = {s["yazilan"]: s["oneri"] for s in ek_denetle(metin)}
    assert sorunlar == {"15.00’da": "15.00’te", "Ford’nın": "Ford’un"}
    assert ek_duzelt(metin) == "Yarın 15.00’te gelin. Ford’un modeli nedir? Toyota’nın modeli nedir?"


@pytest.mark.parametrize(
    "ad,gosterim",
    [
        ("Ankara", "AN-ka-ra"),
        ("Adana", "a-DA-na"),
        ("Antalya", "an-TAL-ya"),
        ("İstanbul", "is-TAN-bul"),
        ("Kayseri", "KAY-se-ri"),
        ("Marmaris", "MAR-ma-ris"),
        ("Torbalı", "TOR-ba-lı"),
        ("Sirkeci", "SİR-ke-ci"),
        ("İzmir", "İZ-mir"),
    ],
)
def test_sk40_sezer_literatur_ornekleri(ad, gosterim):
    """SK40: Literatürdeki Sezer örnekleri algoritmayla aynı sonucu verir."""
    r = vurgu(ad)
    assert r.gosterim == gosterim
    assert r.kaynak == "literatür" and r.dinleme == "literatür örneği"


def test_sk41_sezer_kurali_genellenir():
    """SK41: Ağır+hafif koşulu literatür dışı adlara da uygulanır, dinleme bekler."""
    assert vurgu("Erzurum").gosterim == "ER-zu-rum"
    assert vurgu("Sakarya").gosterim == "sa-KAR-ya"
    assert vurgu("Üsküdar").gosterim == "ÜS-kü-dar"
    assert vurgu("Erzurum").dinleme == "dinleme doğrulaması bekliyor"


def test_sk42_bilesik_ve_il_kapsami():
    """SK42: 81 il benzersiz; bileşik adlar ayrı işaretlenir."""
    assert len(set(IL_ADLARI)) == 81
    assert vurgu("Eskişehir").kaynak == "bileşik_aday"
    assert vurgu("Muş").kaynak == "tek_hece"


def test_sk43_ekli_yer_adi_tanima():
    """SK43: 'Kayseriden', 'Ankara’ya' kök + ek olarak ayrılır; vurgu kökte."""
    bulunan = {y["ad"]: y for y in yer_adlarini_bul("Kayseriden geldim, Ankara’ya gideceğim.")}
    assert bulunan["Kayseri"]["ek"] == "den" and bulunan["Kayseri"]["gosterim"] == "KAY-se-ri"
    assert bulunan["Ankara"]["ek"] == "ya"
