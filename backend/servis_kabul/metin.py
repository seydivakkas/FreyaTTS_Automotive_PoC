# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı için Türkçe metin yardımcıları.

Tüm eşleştirme küçük harfe çevrilmiş metin üzerinde yapılır ve karakter
ofsetleri özgün metinle birebir korunur; böylece arayüz, müşterinin
cümlesinde hangi sözcüğün hangi bulguyu tetiklediğini işaretleyebilir.

ASR bazen Türkçe karakterleri düşürür ("gicirdiyor"). ``esnek()`` bir
düzenli ifadedeki Türkçe harfleri hem Türkçe hem ASCII karşılığını kabul
eden sınıflara genişletir. Genişletme tek yönlüdür: kalıptaki ``c`` yalnız
``c`` ile eşleşir; böylece "çizik" ASCII'ye düşse bile "cızırtı" sanılmaz.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import Any

UNLULER = "aeıioöuüâîû"
KALIN_UNLULER = "aıouâû"
TONSUZ_UNSUZLER = "fstkçşhp"

_TR_BUYUK = str.maketrans({"I": "ı", "İ": "i"})
_ESNEK = {"ı": "ıi", "ş": "şs", "ç": "çc", "ğ": "ğg", "ö": "öo", "ü": "üu", "â": "âa", "î": "îi", "û": "ûu"}
_KATLA = str.maketrans({"ı": "i", "ş": "s", "ç": "c", "ğ": "g", "ö": "o", "ü": "u", "â": "a", "î": "i", "û": "u"})


def tr_kucuk(metin: str) -> str:
    """Türkçe kurallarıyla küçük harf; uzunluk (ofset) korunur."""
    out = (metin or "").translate(_TR_BUYUK)
    lowered = out.lower()
    if len(lowered) == len(out):
        return lowered
    # Nadir Unicode durumları: karakter karakter düşür, uzunluğu koru.
    return "".join(ch.lower() if len(ch.lower()) == 1 else ch for ch in out)


def katla(metin: str) -> str:
    """Türkçe harfleri ASCII karşılığına indirger (karşılaştırma anahtarı)."""
    return tr_kucuk(metin).translate(_KATLA)


def esnek(kalip: str) -> str:
    """Kalıptaki Türkçe harfleri ASCII'ye düşmüş ASR çıktısını da kabul edecek biçimde genişletir."""
    out: list[str] = []
    in_class = False
    escaped = False
    for ch in kalip:
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\":
            out.append(ch)
            escaped = True
            continue
        if ch == "[" and not in_class:
            in_class = True
            out.append(ch)
            continue
        if ch == "]" and in_class:
            in_class = False
            out.append(ch)
            continue
        alt = _ESNEK.get(ch)
        if alt is None:
            out.append(ch)
        elif in_class:
            out.append(alt)
        else:
            out.append(f"[{alt}]")
    return "".join(out)


@lru_cache(maxsize=1024)
def derle(kalip: str) -> re.Pattern[str]:
    return re.compile(esnek(kalip))


def son_unlu(metin: str, varsayilan: str = "e") -> str:
    for ch in reversed(tr_kucuk(metin)):
        if ch in UNLULER:
            return {"â": "a", "î": "i", "û": "u"}.get(ch, ch)
    return varsayilan


@dataclass(frozen=True)
class Iz:
    """Müşteri cümlesinde bir bulguyu tetikleyen metin aralığı (kanıt izi)."""

    tur: str  # yansima | belirti | kosul | konum | baslangic | siklik | yer | lamba
    etiket: str  # makine kodu: GICIRTI, FREN, SAG_ON …
    metin: str  # cümlede geçtiği hâli
    bas: int
    son: int
    aciklama: str = ""
    cozumleme: str | None = None
    guven: float = 1.0
    parca: int = 0  # çok turlu kabulde kaçıncı müşteri cümlesi
    deger: str | None = None  # ör. hız eşiği "90", süre "3 gün"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class IzKumesi:
    """Çakışan aralıkları engelleyen basit kanıt toplayıcı."""

    izler: list[Iz] = field(default_factory=list)

    def cakisiyor(self, bas: int, son: int, parca: int, turler: tuple[str, ...] | None = None) -> bool:
        for iz in self.izler:
            if iz.parca != parca:
                continue
            if turler is not None and iz.tur not in turler:
                continue
            if bas < iz.son and iz.bas < son:
                return True
        return False

    def ekle(self, iz: Iz) -> bool:
        if self.cakisiyor(iz.bas, iz.son, iz.parca, (iz.tur,)):
            return False
        self.izler.append(iz)
        return True

    def etiketler(self, tur: str) -> list[str]:
        seen: list[str] = []
        for iz in self.izler:
            if iz.tur == tur and iz.etiket not in seen:
                seen.append(iz.etiket)
        return seen

    def tur(self, tur: str) -> list[Iz]:
        return [iz for iz in self.izler if iz.tur == tur]
