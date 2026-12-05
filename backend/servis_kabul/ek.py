# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Söylenişe göre ek uyumu ("Ek Motoru").

Türkçede özel ada, sayıya ve kısaltmaya gelen ek **yazılışa değil
okunuşa** uyar. Telefon asistanı için bu, duyulan bir hatadır:

=============  ==============  ==================  ====================
Yazılış        Okunuş          Doğru               Yazılışa göre (yanlış)
=============  ==============  ==================  ====================
Peugeot        Pejo            Peugeot'da          Peugeot'ta
Renault        Reno            Renault'nun         Renault'un
BMW            Be Me Ve        BMW'nin             BMW'ın
15.00          on beş          15.00'te            15.00'da
3008           üç bin sekiz    3008'iniz           3008'iniz (tesadüfen)
4              dört            4'e (dörde)         —
=============  ==============  ==================  ====================

Okunuşun tek sahibi F4 normalizasyonudur (``normalizer_rules``); bu modül
okunuşu oradan alır ve yalnız eki kurar. Böylece sözlükte yapılan bir
okunuş düzeltmesi (ör. "Be Em Ve") ek seçimine de kendiliğinden yansır.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from backend.servis_kabul.metin import KALIN_UNLULER, TONSUZ_UNSUZLER, UNLULER, son_unlu, tr_kucuk

# Ek türü → biçimbirim şablonları. (y)/(n): ünlüden sonra kaynaştırma;
# (I): ünsüzden sonra bağlantı ünlüsü; D: d/t; A: a/e; I: ı/i/u/ü.
EK_SABLONLARI: dict[str, tuple[str, ...]] = {
    "bulunma": ("DA",),
    "ayrilma": ("DAn",),
    "yonelme": ("(y)A",),
    "belirtme": ("(y)I",),
    "ilgi": ("(n)In",),
    "vasita": ("(y)lA",),
    "cogul": ("lAr",),
    "ek_fiil": ("DIr",),
    "iyelik_2c": ("(I)nIz",),
    "iyelik_2c_yonelme": ("(I)nIz", "A"),
    "iyelik_2c_belirtme": ("(I)nIz", "I"),
    "iyelik_2c_bulunma": ("(I)nIz", "DA"),
    "iyelik_2c_ayrilma": ("(I)nIz", "DAn"),
    "iyelik_2c_ilgi": ("(I)nIz", "In"),
}
EK_ADLARI = {
    "bulunma": "bulunma (-DA)",
    "ayrilma": "ayrılma (-DAn)",
    "yonelme": "yönelme (-(y)A)",
    "belirtme": "belirtme (-(y)I)",
    "ilgi": "ilgi (-(n)In)",
    "vasita": "vasıta (-(y)lA)",
    "cogul": "çoğul (-lAr)",
    "ek_fiil": "ek-fiil (-DIr)",
    "iyelik_2c": "2. çoğul iyelik (-(I)nIz)",
    "iyelik_2c_yonelme": "iyelik + yönelme (-(I)nIzA)",
    "iyelik_2c_belirtme": "iyelik + belirtme (-(I)nIzI)",
    "iyelik_2c_bulunma": "iyelik + bulunma (-(I)nIzDA)",
    "iyelik_2c_ayrilma": "iyelik + ayrılma (-(I)nIzDAn)",
    "iyelik_2c_ilgi": "iyelik + ilgi (-(I)nIzIn)",
}
# Yazıdaki bir ekin hangi türe ait olduğunu tanımak için (ek denetçisi).
_EK_TANI: tuple[tuple[str, str], ...] = (
    ("iyelik_2c_ayrilma", r"[ıiuü]?n[ıiuü]z[dt][ae]n"),
    ("iyelik_2c_bulunma", r"[ıiuü]?n[ıiuü]z[dt][ae]"),
    ("iyelik_2c_ilgi", r"[ıiuü]?n[ıiuü]z[ıiuü]n"),
    ("iyelik_2c_yonelme", r"[ıiuü]?n[ıiuü]z[ae]"),
    ("iyelik_2c_belirtme", r"[ıiuü]?n[ıiuü]z[ıiuü]"),
    ("iyelik_2c", r"[ıiuü]?n[ıiuü]z"),
    ("ayrilma", r"[dt][ae]n"),
    ("bulunma", r"[dt][ae]"),
    ("ilgi", r"n?[ıiuü]n"),
    ("vasita", r"y?l[ae]"),
    ("cogul", r"l[ae]r"),
    ("ek_fiil", r"[dt][ıiuü]r"),
    ("yonelme", r"y?[ae]"),
    ("belirtme", r"y?[ıiuü]"),
)
# Ünlü uyumuna uymayan alıntılar (ince l, saat …) → zorunlu ince son ünlü.
_INCE_SONLU = {"saat": "i", "kontrol": "ü", "rol": "ü", "gol": "ü", "alkol": "ü", "petrol": "ü", "kabul": "ü", "hal": "i", "dikkat": "i"}
_YUMUSAMA = {"p": "b", "ç": "c", "t": "d", "k": "ğ"}


@dataclass
class EkSonucu:
    yazilis: str
    okunus: str
    ek_turu: str
    ek: str
    yazili: str
    sesli: str
    yazilisa_gore: str
    fark: bool
    gerekce: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _durum(govde: str) -> tuple[str, bool, bool]:
    g = tr_kucuk(govde).strip()
    son_kelime = g.split()[-1] if g.split() else g
    v = _INCE_SONLU.get(son_kelime) or son_unlu(g)
    harf = g[-1] if g else "e"
    return v, harf in UNLULER, harf in TONSUZ_UNSUZLER


_IYELIKLI_SON = re.compile(r"\S+\s+\S*(?:s[ıiuü]|[ıiuü])$")


def iyelikli_mi(govde: str) -> bool:
    """'motor tarafı', 'ıslık sesi', 'aracın altı' gibi 3. kişi iyelikli ad tamlaması mı?"""
    g = tr_kucuk(govde).strip()
    return bool(_IYELIKLI_SON.search(g))


def _kur(govde: str, sablonlar: tuple[str, ...], iyelikli: bool = False) -> str:
    """Şablonları sırayla uygular; her biçimbirimden sonra uyum yeniden hesaplanır.

    ``iyelikli``: 3. kişi iyelik ekinden sonra durum eklerinden önce zamir n'si
    gelir (motor tarafı → motor tarafından, ıslık sesi → ıslık sesini).
    """
    ek = ""
    for n_sira, sablon in enumerate(sablonlar):
        if iyelikli and n_sira == 0 and sablon in ("DA", "DAn", "(y)A", "(y)I", "(n)In"):
            sablon = {"DA": "ndA", "DAn": "ndAn", "(y)A": "nA", "(y)I": "nI", "(n)In": "nIn"}[sablon]
        v, unlu_son, sert_son = _durum(govde + ek)
        kalin = v in KALIN_UNLULER
        a = "a" if kalin else "e"
        i = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}.get(v, "i")
        parca = ""
        j = 0
        while j < len(sablon):
            if sablon.startswith("(y)", j):
                parca += "y" if unlu_son and not parca else ""
                j += 3
            elif sablon.startswith("(n)", j):
                parca += "n" if unlu_son and not parca else ""
                j += 3
            elif sablon.startswith("(I)", j):
                parca += "" if unlu_son and not parca else i
                j += 3
            else:
                ch = sablon[j]
                if ch == "D":
                    parca += "t" if (sert_son and not parca) else "d"
                elif ch == "A":
                    parca += a
                elif ch == "I":
                    parca += i
                else:
                    parca += ch
                j += 1
        ek += parca
    return ek


def okunus_bul(yazilis: str) -> str:
    """Yazılışın Leyla'nın söyleyeceği okunuşu (F4 normalizasyonundan)."""
    s = (yazilis or "").strip()
    try:
        from backend.normalizer_rules import normalize_automotive_turkish, spell_tr_int
    except Exception:  # pragma: no cover
        return tr_kucuk(s)
    m = re.fullmatch(r"([01]?\d|2[0-3])[.:]([0-5]\d)", s)
    if m:
        h, dk = int(m.group(1)), int(m.group(2))
        return spell_tr_int(h) if dk == 0 else f"{spell_tr_int(h)} {spell_tr_int(dk)}"
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+|\d+", s):
        return spell_tr_int(int(s.replace(".", "")))
    try:
        out = normalize_automotive_turkish(s)
    except Exception:
        out = s
    return tr_kucuk(out).strip() or tr_kucuk(s)


def _kesme_gerekir(yazilis: str) -> bool:
    s = yazilis.strip()
    return bool(s) and (s[0].isupper() or s[0].isdigit() or s.isupper())


def ekle(
    yazilis: str,
    ek_turu: str,
    okunus: str | None = None,
    kesme: str = "'",
    yumusama: bool = False,
    iyelikli: bool | None = None,
) -> EkSonucu:
    if ek_turu not in EK_SABLONLARI:
        raise ValueError(f"Bilinmeyen ek türü: {ek_turu}")
    yazilis = (yazilis or "").strip()
    soz = tr_kucuk(okunus).strip() if okunus else okunus_bul(yazilis)
    if iyelikli is None:
        iyelikli = not _kesme_gerekir(yazilis) and iyelikli_mi(soz)
    ek = _kur(soz, EK_SABLONLARI[ek_turu], iyelikli=iyelikli)
    govde_sesli = soz
    if ek and ek[0] in UNLULER:
        if soz.endswith("dört"):
            govde_sesli = soz[:-1] + "d"
        elif yumusama and soz and soz[-1] in _YUMUSAMA and len(soz.split()[-1]) > 2:
            govde_sesli = soz[:-1] + _YUMUSAMA[soz[-1]]
    ayrac = kesme if _kesme_gerekir(yazilis) else ""
    yazili_govde = yazilis
    if not ayrac and yumusama and govde_sesli != soz:
        yazili_govde = yazilis[:-1] + govde_sesli[-1]
    yazili = f"{yazili_govde}{ayrac}{ek}"
    naif_ek = _kur(tr_kucuk(yazilis), EK_SABLONLARI[ek_turu], iyelikli=iyelikli)
    yazilisa_gore = f"{yazilis}{ayrac}{naif_ek}"
    v, unlu_son, sert_son = _durum(soz)
    son = "ünlüyle" if unlu_son else ("sert ünsüzle" if sert_son else "yumuşak ünsüzle")
    gerekce = f"Okunuş “{soz}”: son ünlü “{v}” ({'kalın' if v in KALIN_UNLULER else 'ince'}), {son} bitiyor → -{ek}."
    if iyelikli:
        gerekce += " İyelikli tamlama: durum ekinden önce zamir n'si."
    if naif_ek != ek:
        gerekce += f" Yazılışa bakılsaydı “{yazilisa_gore}” olurdu."
    return EkSonucu(
        yazilis=yazilis,
        okunus=soz,
        ek_turu=ek_turu,
        ek=ek,
        yazili=yazili,
        sesli=f"{govde_sesli}{ek}",
        yazilisa_gore=yazilisa_gore,
        fark=naif_ek != ek,
        gerekce=gerekce,
    )


def ek(yazilis: str, ek_turu: str, okunus: str | None = None, kesme: str = "'") -> str:
    """Şablonlarda kullanmak için kısa yol: yazılı biçimi döndürür."""
    return ekle(yazilis, ek_turu, okunus=okunus, kesme=kesme).yazili


_KESMELI = re.compile(r"(?P<govde>[0-9A-Za-zÇĞİÖŞÜçğıöşü.:]*[0-9A-Za-zÇĞİÖŞÜçğıöşü])(?P<kesme>['’])(?P<ek>[a-zçğıöşü]+)")


def ek_denetle(metin: str) -> list[dict[str, Any]]:
    """Cümlede kesmeyle ayrılmış eklerin okunuşa uyup uymadığını denetler.

    Örn. "yarın 15.00’da" → okunuş "on beş", doğrusu "15.00’te".
    Yalnız tanınan ek türleri denetlenir; emin olunamayan durumda sessiz kalır.
    """
    sorunlar: list[dict[str, Any]] = []
    for m in _KESMELI.finditer(metin or ""):
        govde, kesme_isareti, yazilan = m.group("govde"), m.group("kesme"), m.group("ek")
        tur = next((t for t, k in _EK_TANI if re.fullmatch(k, yazilan)), None)
        if tur is None:
            continue
        dogru = ekle(govde, tur, kesme=kesme_isareti)
        if dogru.ek != yazilan:
            sorunlar.append(
                {
                    "bas": m.start(),
                    "son": m.end(),
                    "yazilan": m.group(0),
                    "oneri": dogru.yazili,
                    "ek_turu": tur,
                    "okunus": dogru.okunus,
                    "gerekce": dogru.gerekce,
                }
            )
    return sorunlar


def ek_duzelt(metin: str) -> str:
    """``ek_denetle`` önerilerini metne uygular (sondan başa, ofsetler korunur)."""
    out = metin
    for s in sorted(ek_denetle(metin), key=lambda x: -x["bas"]):
        out = out[: s["bas"]] + s["oneri"] + out[s["son"]:]
    return out
