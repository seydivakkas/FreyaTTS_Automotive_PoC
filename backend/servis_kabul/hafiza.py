# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Araç Hafızası: kaynaklı, rızaya bağlı, unutulabilir.

İlkeler (``docs/cross-cutting/security-and-privacy.md`` ve ADR-F3-01 ile uyumlu):

1. **Kaynak etiketi zorunlu.** Her kayıt kimden geldiğini taşır:
   ``musteri_beyani``, ``servis_kaydi``, ``teknisyen``, ``danisman``.
   Çıkarım (tahmin) hafızaya yazılmaz; yalnız söylenen veya kayda geçen.
2. **Rıza olmadan yazma yok.** ``riza=True`` gelmeyen kayıt reddedilir.
3. **Kimlik doğrulanmadan arayana hatırlatma yok.** Personel panelde
   geçmişi görebilir; Leyla'nın arayana söyleyeceği cümleye geçmiş ancak
   kimlik doğrulandıktan sonra girer (arayan numarası + plakanın son
   haneleri).
4. **Unutma hakkı.** ``unut()`` bu tablodaki tüm kayıtları siler. CRM
   bakım kayıtları (``caller_profiles``) F3'e aittir; onların silinmesi
   mevcut KVKK silme talebi sürecinden geçer.
5. **LLM'e en az veri.** ``llm_baglami()`` ad, telefon ve plaka içermez.

Tekrar arıza (comeback): yeni şikâyetin olası sistemi son 90 gün (veya
5.000 km) içinde onarılmış bir sistemle örtüşüyorsa danışmana işçilik
garantisi incelemesi önerilir. Bu bir suçlama değil, bir yönlendirmedir.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any, Iterable

from sqlalchemy import Boolean, Integer, String, func, select
from sqlalchemy.orm import Mapped, mapped_column

from backend.db import Base, engine, now, uid
from backend.servis_kabul.ek import ek
from backend.servis_kabul.metin import katla, tr_kucuk

TURLER = ("sikayet", "onarim", "tercih", "not")
KAYNAKLAR = ("musteri_beyani", "servis_kaydi", "teknisyen", "danisman")
AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")


class ServisHafizaKaydi(Base):
    __tablename__ = "servis_kabul_hafiza"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    plaka_anahtar: Mapped[str] = mapped_column(String(32), index=True)
    tur: Mapped[str] = mapped_column(String(16))
    sistem: Mapped[str] = mapped_column(String(40), default="")
    ozet: Mapped[str] = mapped_column(String(500))
    kaynak: Mapped[str] = mapped_column(String(24))
    km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    olay_tarihi: Mapped[str] = mapped_column(String(40))
    olusturma: Mapped[str] = mapped_column(String(40), default=now)
    riza: Mapped[bool] = mapped_column(Boolean, default=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)


_TABLO_HAZIR = False


def tabloyu_hazirla() -> None:
    """Migration 025 çalışmamış ortamlarda (testler, demo) tabloyu oluşturur."""
    global _TABLO_HAZIR
    if not _TABLO_HAZIR:
        Base.metadata.create_all(bind=engine, tables=[ServisHafizaKaydi.__table__], checkfirst=True)
        _TABLO_HAZIR = True


class HafizaRizaYok(ValueError):
    pass


def plaka_anahtari(plaka: str | None) -> str:
    return re.sub(r"[^0-9A-Z]", "", (plaka or "").translate(str.maketrans({"i": "İ", "ı": "I"})).upper())


# Onarım metnini kanonik sisteme bağlayan anahtar sözcükler (katlanmış).
_SISTEM_SOZLUGU: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("debriyaj", ("debriyaj", "baski balata", "volant", "kavrama seti")),
    ("sanziman", ("sanziman", "dsg", "mekatronik", "vites kutusu", "sanziman yagi")),
    ("fren", ("balata", "fren disk", "disk degisim", "kaliper", "fren hidrol", "fren")),
    ("aktarma", ("aks", "korugu", "homokinetik")),
    ("rulman", ("rulman", "porya")),
    ("suspansiyon", ("amortisor", "rotil", "z-rot", "zrot", "salincak", "burc", "takoz", "on duzen", "helezon", "viraj demiri")),
    ("lastik", ("lastik", "balans", "rot ayar", "jant")),
    ("kayis", ("kayis", "gergi", "avara")),
    ("atesleme", ("buji", "bobin", "atesleme")),
    ("sogutma", ("termostat", "su pompasi", "radyator", "antifriz", "fan motoru")),
    ("elektrik", ("aku", "alternator", "mars motor", "sarj")),
    ("klima", ("klima", "kompresor")),
    ("egzoz", ("egzoz", "katalizor", "susturucu", "dpf")),
    ("turbo", ("turbo", "intercooler")),
    ("direksiyon", ("direksiyon", "servo", "kremayer")),
    ("bakim", ("periyodik bakim", "motor yagi", "yag filtre", "hava filtre")),
)


def onarim_sistemi(metin: str) -> str:
    k = katla(metin)
    for sistem, anahtarlar in _SISTEM_SOZLUGU:
        if any(a in k for a in anahtarlar):
            return sistem
    return ""


def _tarih(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s)[:19].replace("Z", "")).date()
    except ValueError:
        try:
            return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
        except ValueError:
            return None


def tarih_soyle(d: date, bugun: date | None = None, ek_turu: str | None = "bulunma") -> str:
    """12 Eylül'de / 12 Eylül 2025'te — ek okunuşa göre seçilir."""
    bugun = bugun or date.today()
    ay = AYLAR[d.month - 1]
    if d.year == bugun.year:
        return f"{d.day} {ek(ay, ek_turu) if ek_turu else ay}"
    return f"{d.day} {ay} {ek(str(d.year), ek_turu) if ek_turu else d.year}"


@dataclass
class HafizaOgesi:
    tur: str
    sistem: str
    ozet: str
    kaynak: str
    tarih: str | None
    km: int | None = None
    id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TekrarAriza:
    sistem: str
    onarim: str
    tarih: str | None
    gun_once: int | None
    km_fark: int | None
    danisman_notu: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class HafizaGorunumu:
    plaka_anahtar: str
    ogeler: list[HafizaOgesi] = field(default_factory=list)
    kimlik_dogrulandi: bool = False
    tekrar_ariza: list[TekrarAriza] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "plaka_anahtar": self.plaka_anahtar,
            "kimlik_dogrulandi": self.kimlik_dogrulandi,
            "ogeler": [o.to_dict() for o in self.ogeler],
            "tekrar_ariza": [t.to_dict() for t in self.tekrar_ariza],
            "llm_baglami": llm_baglami(self.ogeler),
        }


def kaydet(
    db,
    *,
    plaka: str,
    tur: str,
    ozet: str,
    kaynak: str,
    sistem: str = "",
    km: int | None = None,
    olay_tarihi: str | None = None,
    idempotency_key: str | None = None,
    riza: bool = False,
) -> tuple[ServisHafizaKaydi, bool]:
    """Hafızaya kayıt ekler. (kayıt, yeni_mi) döner; aynı idempotency anahtarı tekrar yazmaz."""
    tabloyu_hazirla()
    if not riza:
        raise HafizaRizaYok("Müşteri rızası olmadan hafızaya kayıt yazılmaz.")
    if tur not in TURLER:
        raise ValueError(f"Geçersiz kayıt türü: {tur}")
    if kaynak not in KAYNAKLAR:
        raise ValueError(f"Kaynak etiketi zorunlu: {', '.join(KAYNAKLAR)}")
    anahtar = plaka_anahtari(plaka)
    if len(anahtar) < 5:
        raise ValueError("Geçerli bir plaka gerekli.")
    ozet = (ozet or "").strip()
    if not ozet or len(ozet) > 500:
        raise ValueError("Özet 1–500 karakter olmalı.")
    if idempotency_key:
        mevcut = db.scalars(select(ServisHafizaKaydi).where(ServisHafizaKaydi.idempotency_key == idempotency_key)).first()
        if mevcut is not None:
            return mevcut, False
    kayit = ServisHafizaKaydi(
        id=uid(),
        plaka_anahtar=anahtar,
        tur=tur,
        sistem=sistem or onarim_sistemi(ozet),
        ozet=ozet,
        kaynak=kaynak,
        km=km,
        olay_tarihi=olay_tarihi or now(),
        olusturma=now(),
        riza=True,
        idempotency_key=idempotency_key,
    )
    db.add(kayit)
    db.commit()
    return kayit, True


def _crm_gecmisi(db, anahtar: str) -> list[HafizaOgesi]:
    """F3'e ait CRM bakım geçmişini salt okunur olarak getirir."""
    try:
        from backend.db import CallerProfile
    except Exception:  # pragma: no cover
        return []
    out: list[HafizaOgesi] = []
    sorgu = select(CallerProfile).where(
        func.replace(func.replace(func.upper(CallerProfile.plate), " ", ""), "-", "") == anahtar
    )
    for p in db.scalars(sorgu).all():
        if plaka_anahtari(p.plate) != anahtar:
            continue
        try:
            kayitlar = json.loads(p.maintenance_history_json or "[]")
        except (TypeError, ValueError):
            kayitlar = []
        for r in kayitlar:
            ozet = str(r.get("item") or "").strip()
            if not ozet:
                continue
            not_ = str(r.get("notes") or "").strip()
            out.append(
                HafizaOgesi(
                    tur="onarim",
                    sistem=onarim_sistemi(f"{ozet} {not_}"),
                    ozet=ozet,
                    kaynak="servis_kaydi",
                    tarih=str(r.get("date") or "") or None,
                    km=int(r["km"]) if str(r.get("km") or "").isdigit() else None,
                )
            )
    return out


def gecmis(db, plaka: str) -> list[HafizaOgesi]:
    tabloyu_hazirla()
    anahtar = plaka_anahtari(plaka)
    if not anahtar:
        return []
    ogeler = _crm_gecmisi(db, anahtar)
    for k in db.scalars(select(ServisHafizaKaydi).where(ServisHafizaKaydi.plaka_anahtar == anahtar)).all():
        ogeler.append(
            HafizaOgesi(tur=k.tur, sistem=k.sistem, ozet=k.ozet, kaynak=k.kaynak, tarih=k.olay_tarihi, km=k.km, id=k.id)
        )
    ogeler.sort(key=lambda o: (_tarih(o.tarih) or date.min), reverse=True)
    return ogeler


def tekrar_ariza_bul(
    sistemler: Iterable[str],
    ogeler: Iterable[HafizaOgesi],
    bugun: date | None = None,
    km_simdi: int | None = None,
    gun_esigi: int = 90,
    km_esigi: int = 5000,
) -> list[TekrarAriza]:
    bugun = bugun or date.today()
    aranan = {s for s in sistemler if s}
    out: list[TekrarAriza] = []
    for o in ogeler:
        if o.tur != "onarim" or o.sistem not in aranan:
            continue
        d = _tarih(o.tarih)
        gun = (bugun - d).days if d else None
        km_fark = (km_simdi - o.km) if (km_simdi is not None and o.km is not None) else None
        yakin_gun = gun is not None and 0 <= gun <= gun_esigi
        yakin_km = km_fark is not None and 0 <= km_fark <= km_esigi
        if not (yakin_gun or yakin_km):
            continue
        zaman = f"{gun} gün önce" if gun is not None else f"{km_fark} km önce"
        out.append(
            TekrarAriza(
                sistem=o.sistem,
                onarim=o.ozet,
                tarih=o.tarih,
                gun_once=gun,
                km_fark=km_fark,
                danisman_notu=(
                    f"Aynı sistemde {zaman} onarım yapılmış ({o.ozet}). "
                    "Tekrar arıza olabilir: işçilik garantisi incelemesi ve servis şefi onayı önerilir."
                ),
            )
        )
    return out


_BIRLER = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
_ONLAR = {"on": 1, "yirmi": 2, "otuz": 3, "kırk": 4, "elli": 5, "altmış": 6, "yetmiş": 7, "seksen": 8, "doksan": 9}


def soylenen_rakamlar(metin: str) -> str:
    """Söylenen rakamları dizgeye çevirir.

    'sıfır altmış bir' → '061'; 'on dokuz sıfır üç' → '1903';
    'bin dokuz yüz üç' → '1903'; 'bir iki üç' → '123'.
    """
    toks = re.findall(r"\d+|[a-zçğıöşü]+", tr_kucuk(metin or ""))
    out = ""
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.isdigit():
            out += t
            i += 1
            continue
        if t == "sıfır":
            out += "0"
            i += 1
            continue
        toplam = cur = 0
        j = i
        while j < len(toks):
            w = toks[j]
            if w in _BIRLER and cur % 10 == 0:
                cur += _BIRLER[w]
            elif w in _ONLAR and cur % 100 == 0:
                cur += _ONLAR[w] * 10
            elif w == "yüz" and cur < 10:
                cur = (cur or 1) * 100
            elif w == "bin" and toplam == 0:
                toplam, cur = (cur or 1) * 1000, 0
            else:
                break
            j += 1
        if j > i:
            out += str(toplam + cur)
            i = j
        else:
            i += 1
    return out


def plaka_son_haneleri_dogrula(kayitli_plaka: str, soylenen: str, en_az: int = 3) -> bool:
    """ADR-F3-01: arayan numarasına ek olarak plakanın son 3–4 hanesi."""
    rakamlar = re.sub(r"\D", "", plaka_anahtari(kayitli_plaka)[2:])  # il kodunu sayma
    sozlu = soylenen_rakamlar(soylenen)
    k = min(len(sozlu), len(rakamlar), 4)
    if k < en_az:
        return False
    return rakamlar[-k:] == sozlu[-k:]


def unut(db, plaka: str) -> int:
    tabloyu_hazirla()
    anahtar = plaka_anahtari(plaka)
    kayitlar = db.scalars(select(ServisHafizaKaydi).where(ServisHafizaKaydi.plaka_anahtar == anahtar)).all()
    for k in kayitlar:
        db.delete(k)
    db.commit()
    return len(kayitlar)


def llm_baglami(ogeler: Iterable[HafizaOgesi], en_fazla: int = 5) -> list[str]:
    """LLM'e gidebilecek en az bilgi: sistem + ay/yıl + tür. Ad, telefon, plaka yok."""
    out = []
    for o in list(ogeler)[:en_fazla]:
        d = _tarih(o.tarih)
        zaman = f"{d.year}-{d.month:02d}" if d else "tarih yok"
        out.append(f"{zaman} {o.tur}: {o.sistem or 'genel'}")
    return out
