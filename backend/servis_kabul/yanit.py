# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Leyla'nın servis kabul yanıtı: yankı + (güvenlik) + (hafıza) + tek soru.

İlkeler:

* **Sözcük hizalama.** Müşteri "gıcırtı" dediyse Leyla da "gıcırtı" der;
  "fren balatası aşınma göstergesi" demez. Teknik dil iş emrinde kalır.
* **Tur başına tek soru.** En ayırt edici soru seçilir; iki aday sistem
  birbirine yakınsa onları ayıran soru sorulur (rulman mı lastik mi →
  "virajda uğultu değişiyor mu?").
* **Tanı yok.** Leyla "balatanız bitmiş" demez; "ön kontrolde bakacağız" der.
* **Ekler okunuşa göre** (``ek.py``); sayı/tarih okunuşu F4'e bırakılır.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from backend.servis_kabul.baglam import KONUM_ADLARI, LAMBA_ADLARI
from backend.servis_kabul.ek import ekle
from backend.servis_kabul.guvenlik import GuvenlikSonucu
from backend.servis_kabul.metin import IzKumesi, tr_kucuk
from backend.servis_kabul.teshis import Hipotez
from backend.servis_kabul.yansima import SINIFLAR

_KOSUL_YANKI = {
    "FREN": "fren yaparken",
    "MARS": "marşa bastığınızda",
    "DIREKSIYON": "direksiyonu çevirirken",
    "VIRAJ": "virajlarda",
    "TUMSEK": "tümseklerden geçerken",
    "RAMPA": "rampa çıkarken",
    "HIZ_YUKSEK": "yüksek hızda",
    "HIZLA_ARTAN": "hız arttıkça",
    "ROLANTI": "dururken",
    "SOGUK": "motor soğukken",
    "SICAK": "motor ısındıktan sonra",
    "VITES": "vites değiştirirken",
    "GERI_VITES": "geri viteste",
    "KLIMA": "klima açıkken",
    "GAZ": "gaz verirken",
    "ISLAK": "ıslak zeminde",
    "YUKLU": "araç yüklüyken",
}
_KONUM_KOK = {
    "SAG_ON": "sağ ön taraf",
    "SOL_ON": "sol ön taraf",
    "SAG_ARKA": "sağ arka taraf",
    "SOL_ARKA": "sol arka taraf",
    "ON": "ön taraf",
    "ARKA": "arka taraf",
    "MOTOR_BOLMESI": "kaputun altı",
    "ALT": "aracın altı",
    "KABIN_ON": "torpido tarafı",
    "DIREKSIYON_KOLONU": "direksiyon",
    "PEDAL": "pedal",
    "EGZOZ": "egzoz",
    "TEKERLEK": "tekerlek",
    "BAGAJ": "bagaj",
    "TAVAN": "tavan",
    "KAPI": "kapı",
}
# Ses dışı belirtilerin belirtme hâlinde yankısı.
_BELIRTI_YANKI = {
    "TITREME": "titremeyi",
    "SARSINTI": "sarsıntıyı",
    "TEKLEME": "teklemeyi",
    "CEKIS_DUSUK": "çekiş kaybını",
    "STOP": "aracın stop etmesini",
    "CALISMAMA": "aracın çalışmamasını",
    "HARARET": "hararet sorununu",
    "DUMAN": "duman geldiğini",
    "KOKU_YANIK": "yanık kokusunu",
    "KOKU_YAKIT": "yakıt kokusunu",
    "KOKU_TATLI": "tatlı, antifriz benzeri kokuyu",
    "KOKU_KUKURT": "çürük yumurta kokusunu",
    "SIZINTI_YAG": "yağ sızıntısını",
    "SIZINTI_SU": "su sızıntısını",
    "SIZINTI_FREN": "fren hidroliği sızıntısını",
    "CEKME": "aracın bir yana çekmesini",
    "DIREKSIYON_SERT": "direksiyonun sertleşmesini",
    "DIREKSIYON_KILIT": "direksiyonun kilitlenmesini",
    "FREN_PEDAL_BOS": "fren pedalının boşa gitmesini",
    "VITES_ZOR": "vites geçişindeki zorluğu",
    "DEBRIYAJ_KAYMA": "debriyajın kaymasını",
    "LASTIK_PATLAK": "lastikteki sorunu",
    "KLIMA_SOGUTMUYOR": "klimanın soğutmamasını",
    "AKU_ZAYIF": "akü sorununu",
}
_GENEL_SORULAR = {
    "ses_niteligi": "Sesi nasıl tarif edersiniz; tıkırtı mı, gıcırtı mı, yoksa uğultu mu?",
    "kosul": "Bu ne zaman oluyor; fren yaparken mi, direksiyonu çevirirken mi, yoksa tümseklerden geçerken mi?",
    "konum": "Ses daha çok önden mi, arkadan mı geliyor?",
    "baslangic": "Bu ne zamandan beri var?",
}


def _bas_harf(s: str) -> str:
    if not s:
        return s
    ilk = {"i": "İ", "ı": "I"}.get(s[0], s[0].upper())
    return ilk + s[1:]


@dataclass
class Soru:
    amac: str  # ses_niteligi | kosul | konum | baslangic | ayirt_edici | hafiza | dogrulama
    metin: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class YanitSonucu:
    metin: str
    soru: Soru | None
    parcalar: dict[str, str] = field(default_factory=dict)
    ek_kararlari: list[dict[str, Any]] = field(default_factory=list)
    plan: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metin": self.metin,
            "soru": self.soru.to_dict() if self.soru else None,
            "parcalar": self.parcalar,
            "ek_kararlari": self.ek_kararlari,
            "plan": self.plan,
        }


# ---------------------------------------------------------------------------
# C7 ResponsePlan / C6 TurnContext biçiminde yanıt planı (interfaces.md).
#
# "Sakin ses, ciddi uyarı": Leyla sistem adına göre alarm tonu kullanmaz. Fren
# gıcırtısı PLANLI ise yankı sakin (servis_randevu) kalır; yalnız güvenlik
# parçası emniyet_uyarisi/uyari profilini alır. Profiller F4'ün
# intent_prosody tablosundan okunur ve **öneri** niteliğindedir; prozodiyi
# uygulayan tek sahip F4-C'dir (kural 8).
# ---------------------------------------------------------------------------
_PARCA_TURU = {
    "yanki": ("info", "servis_randevu"),
    "guvenlik": ("safety", None),  # seviyeye göre aşağıda
    "servis_sonrasi": ("info", "servis_sonucu"),
    "hafiza": ("info", "servis_sonucu"),
    "soru": ("question", "servis_randevu"),
    "sonraki_adim": ("info", "servis_randevu"),
    "kapanis": ("question", "servis_randevu"),
}
_SIRA = ("yanki", "guvenlik", "servis_sonrasi", "hafiza", "soru", "sonraki_adim", "kapanis")
_EVET_HAYIR = re.compile(r"\bm[ıiuü](?:sunuz|sınız|siniz|yım|yim|dır|dir)?\s*\?\s*$")


def beklenen_slot(soru: "Soru | None", kapanis: str | None = None) -> str:
    """C6 expected_slot: F1 tur sonu profili ve F2 karar kapısı buna göre seçilir."""
    if soru is None:
        k = tr_kucuk(kapanis or "")
        if "adınızı" in k:
            return "customer_name"
        if "marka" in k:
            return "vehicle_make_model"
        return "yes_no" if k.endswith("?") else "none"
    if soru.amac == "dogrulama":
        return "plate"
    metin = tr_kucuk(soru.metin)
    if "yoksa" not in metin and metin.count(" m") <= 3 and _EVET_HAYIR.search(metin):
        return "yes_no"
    return "free_text"


def _prozodi(niyet: str) -> dict[str, Any]:
    try:
        from backend.linguistic_frontend.intent_prosody import resolve_intent_prosody
    except Exception:  # pragma: no cover
        return {"niyet": niyet}
    p = resolve_intent_prosody(niyet)
    return {
        "niyet": p.intent,
        "stil": p.style_label,
        "f0": p.f0_factor,
        "hiz": p.rate_factor,
        "enerji": p.energy_factor,
        "duraklama": p.pause_factor,
        "oncelik": p.priority,
        "uygulayan": "F4-C (öneri; bu katman uygulamaz)",
    }


def yanit_plani(parcalar: dict[str, str], seviye: str, soru: "Soru | None", odak: list[str], kapanis: str | None) -> dict[str, Any]:
    segmentler = []
    sira = ("guvenlik", "yanki") if seviye == "ACIL" else _SIRA
    for anahtar in sira:
        metin = parcalar.get(anahtar)
        if not metin:
            continue
        tur, niyet = _PARCA_TURU[anahtar]
        if anahtar == "guvenlik":
            niyet = "emniyet_uyarisi" if seviye == "ACIL" else "uyari"
        segmentler.append(
            {
                "parca": anahtar,
                "text": metin,
                "kind": tur,
                "interruptible": not (anahtar == "guvenlik" and seviye == "ACIL"),
                "cacheable": anahtar in ("guvenlik", "servis_sonrasi"),
                "focus": [o for o in odak if o and tr_kucuk(o) in tr_kucuk(metin)],
                "prozodi": _prozodi(niyet),
            }
        )
    son_tur = segmentler[-1]["kind"] if segmentler else "info"
    return {
        "segments": segmentler,
        "turn_context": {
            "expected_slot": beklenen_slot(soru, kapanis if son_tur == "question" else None),
            "freya_utterance_kind": "question" if son_tur == "question" else "info",
            "awaiting_confirmation": False,
        },
        "source_path": "fast",
        "llm_cagrisi": 0,
    }


def _son_parca_once(kume: IzKumesi, tur: str) -> list:
    izler = kume.tur(tur)
    return sorted(izler, key=lambda i: (-i.parca, i.bas))


def yanki(kume: IzKumesi, ek_kararlari: list[dict[str, Any]], acil_lamba: str | None = None) -> str:
    if acil_lamba:
        e = ekle(LAMBA_ADLARI[acil_lamba], "ilgi")
        ek_kararlari.append(e.to_dict())
        return _bas_harf(f"{e.yazili} yandığını not aldım.")
    kosul = next((i.etiket for i in _son_parca_once(kume, "kosul")), None)
    konum = next((i.etiket for i in _son_parca_once(kume, "konum")), None)
    ses = next((i for i in _son_parca_once(kume, "yansima") if i.etiket != "BELIRSIZ_SES"), None)
    belirti = next((i.etiket for i in _son_parca_once(kume, "belirti") if i.etiket in _BELIRTI_YANKI), None)
    lamba = next((i for i in _son_parca_once(kume, "lamba")), None)

    on = _KOSUL_YANKI.get(kosul, "") if kosul else ""
    if ses is not None:
        isim = SINIFLAR[ses.etiket].isim
        e = ekle(isim, "belirtme")
        ek_kararlari.append(e.to_dict())
        yer = ""
        if konum:
            k = ekle(_KONUM_KOK[konum], "ayrilma")
            ek_kararlari.append(k.to_dict())
            yer = k.yazili + " "
        cumle = f"{on} {yer}gelen {e.yazili} not aldım."
    elif belirti is not None:
        cumle = f"{on} yaşadığınız {_BELIRTI_YANKI[belirti]} not aldım." if on else f"Anlattığınız {_BELIRTI_YANKI[belirti]} not aldım."
    elif lamba is not None:
        e = ekle(LAMBA_ADLARI[lamba.etiket], "ilgi")
        ek_kararlari.append(e.to_dict())
        cumle = f"{e.yazili} yandığını not aldım."
    elif kume.tur("yansima"):
        cumle = "Araçtan bir ses geldiğini not aldım."
    else:
        return ""
    return _bas_harf(" ".join(cumle.split()))


def soru_sec(kume: IzKumesi, hipotezler: list[Hipotez], sorulanlar: list[str] | None = None) -> Soru | None:
    sorulanlar = list(sorulanlar or [])
    sesler = [i for i in kume.tur("yansima") if i.etiket != "BELIRSIZ_SES"]
    belirsiz = any(i.etiket == "BELIRSIZ_SES" for i in kume.tur("yansima"))
    if belirsiz and not sesler and not kume.tur("belirti") and "ses_niteligi" not in sorulanlar:
        return Soru("ses_niteligi", _GENEL_SORULAR["ses_niteligi"])
    if len(hipotezler) >= 2 and "ayirt_edici" not in sorulanlar:
        a, b = hipotezler[0], hipotezler[1]
        yakin = a.kural_puani - b.kural_puani <= 0.2 and a.sistem != b.sistem
        if yakin and (a.ayirt_soru or b.ayirt_soru):
            return Soru("ayirt_edici", a.ayirt_soru or b.ayirt_soru)
    if sesler and not kume.tur("kosul") and not kume.tur("belirti") and "kosul" not in sorulanlar:
        return Soru("kosul", _GENEL_SORULAR["kosul"])
    ust = hipotezler[0] if hipotezler else None
    if sesler and ust and ust.konum_onemli and not kume.tur("konum") and "konum" not in sorulanlar:
        return Soru("konum", _GENEL_SORULAR["konum"])
    if ust and ust.ayirt_soru and "ayirt_edici" not in sorulanlar and "onay" not in sorulanlar:
        return Soru("onay", ust.ayirt_soru)
    if (sesler or kume.tur("belirti")) and not kume.tur("baslangic") and "baslangic" not in sorulanlar:
        return Soru("baslangic", _GENEL_SORULAR["baslangic"])
    return None


def olustur(
    kume: IzKumesi,
    guvenlik: GuvenlikSonucu,
    hipotezler: list[Hipotez],
    *,
    hafiza_cumlesi: str | None = None,
    hafiza_sorusu: Soru | None = None,
    dogrulama_sorusu: Soru | None = None,
    sorulanlar: list[str] | None = None,
    kapanis: str | None = None,
) -> YanitSonucu:
    ek_kararlari: list[dict[str, Any]] = []
    parcalar: dict[str, str] = {}
    acil_lamba = None
    if guvenlik.seviye == "ACIL":
        acil_lamba = next(
            (i.etiket for i in kume.tur("lamba") if i.etiket in ("LAMBA_YAG", "LAMBA_HARARET", "LAMBA_FREN")), None
        )
    y = yanki(kume, ek_kararlari, acil_lamba=acil_lamba)
    if y:
        parcalar["yanki"] = y
    odak = [e["yazili"] for e in ek_kararlari]
    if guvenlik.seviye == "ACIL":
        parcalar["guvenlik"] = guvenlik.musteri_mesaji
        plan = yanit_plani(parcalar, guvenlik.seviye, None, odak, None)
        metin = " ".join(segment["text"] for segment in plan["segments"])
        return YanitSonucu(metin=metin, soru=None, parcalar=parcalar, ek_kararlari=ek_kararlari, plan=plan)
    if guvenlik.seviye == "BUGUN":
        parcalar["guvenlik"] = guvenlik.musteri_mesaji
    if any(i.etiket == "SERVIS_SONRASI" for i in kume.tur("baslangic")):
        parcalar["servis_sonrasi"] = "Servis işleminden sonra başladığını da not aldım; servis şefimiz ayrıca inceleyecek."
    if hafiza_cumlesi:
        parcalar["hafiza"] = hafiza_cumlesi
    soru = dogrulama_sorusu or hafiza_sorusu or soru_sec(kume, hipotezler, sorulanlar)
    if soru is not None:
        parcalar["soru"] = soru.metin
    elif hipotezler:
        h = hipotezler[0]
        ekip = tr_kucuk(h.uzmanlik).replace(" & ", " ve ")
        parcalar["sonraki_adim"] = (
            f"Ön kontrol için yaklaşık {h.tahmini_sure_dk} dakika ayıralım; {ekip} ekibimiz aracınıza bakacak."
        )
        if kapanis:
            parcalar["kapanis"] = kapanis
    metin = " ".join(parcalar[k] for k in _SIRA if parcalar.get(k))
    if hafiza_cumlesi:
        m = re.search(r"\d{1,2} \w+(?: \d{4})?['’]\w+", hafiza_cumlesi)
        if m:
            odak.append(m.group(0))
    plan = yanit_plani(parcalar, guvenlik.seviye, soru, odak, kapanis)
    return YanitSonucu(metin=metin, soru=soru, parcalar=parcalar, ek_kararlari=ek_kararlari, plan=plan)
