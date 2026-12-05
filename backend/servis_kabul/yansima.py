# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Türkçe yansıma sözcüklerinden ses imzası çıkarımı.

Müşteriler arızayı çoğu zaman sesle anlatır: "tıkır tıkır ediyor",
"gıcırdıyor", "vınlama var", "küt diye bir ses geldi". Türkçede bu
sözcükler düzenli bir biçimbilimle türer:

* ikileme:           tıkır tıkır, gıcır gıcır, tık tık
* -dA- fiil yapımı:  gıcır-da-, tıkır-da-, hırıl-da-  → gıcırdıyor, tıkırdadı
* -lA- fiil yapımı:  vın-la-, tık-la-                 → vınlıyor
* -tI ad yapımı:     gıcır-tı, takır-tı, uğul-tu      → gıcırtı, uğultu

Her yansıma bir akustik sınıfa bağlanır. Sözlükte olmayan bir ses
"X diye bir ses" kalıbıyla aktarılırsa ses sembolizmiyle düşük güvenli bir
sınıf tahmini yapılır (ince ünlü + tonsuz patlamalı → hafif tıkırtı,
kalın ünlü + tonlu patlamalı → tok vuruntu, uzatılmış r/z → titreşim).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from backend.servis_kabul.metin import Iz, IzKumesi, derle, katla, tr_kucuk


@dataclass(frozen=True)
class SesSinifi:
    kod: str
    ad: str
    isim: str  # Leyla'nın yankıda kullanacağı ad: "gıcırtı"
    tarif: str  # ustanın dilinde akustik tarif


SINIFLAR: dict[str, SesSinifi] = {
    s.kod: s
    for s in (
        SesSinifi("GICIRTI", "Gıcırtı", "gıcırtı", "Tiz, sürtünmeli ses — kuru yüzey, burç veya aşınma uyarı sacı"),
        SesSinifi("SURTUNME", "Metal sürtünmesi", "sürtünme sesi", "Kaba, kazıyan metal-metal teması"),
        SesSinifi("TIKIRTI", "Tıkırtı", "tıkırtı", "Hafif, ritmik, tiz vuruntu — mafsal, itici, marş rölesi"),
        SesSinifi("TAKIRTI", "Takırtı", "takırtı", "Kaba, boşluklu vuruntu — süspansiyon bağlantıları"),
        SesSinifi("KUTURTU", "Kütürtü", "kütürtü", "Tok, alçak darbe — takoz, rotil, aktarma organı"),
        SesSinifi("CITIRTI", "Çıtırtı", "çıtırtı", "İnce, kuru çıtlama — plastik trim, panel klipsi"),
        SesSinifi("CATIRTI", "Çatırtı", "çatırtı", "Kırılma/çatlama sesi"),
        SesSinifi("CIZIRTI", "Cızırtı", "cızırtı", "Kaynama/elektrik parazitine benzer cızırtı"),
        SesSinifi("UGULTU", "Uğultu / vınlama", "uğultu", "Hızla değişen, sürekli uğultu — rulman, lastik, diferansiyel"),
        SesSinifi("ISLIK", "Islık", "ıslık sesi", "Hava/vakum kaçağına benzer ıslık"),
        SesSinifi("HISIRTI", "Hışırtı", "hışırtı", "Geniş bantlı hışırtı — hava akışı, fan"),
        SesSinifi("HIRILTI", "Hırıltı", "hırıltı", "Kaba, pürüzlü egzoz/emme sesi"),
        SesSinifi("VIZILTI", "Vızıltı / titreşim", "vızıltı", "Yüksek frekanslı titreşim, gevşek parça veya elektrik fanı"),
        SesSinifi("TINGIRTI", "Şıngırtı / tangırtı", "tangırtı", "Gevşek metal parça çınlaması — ısı kalkanı, egzoz askısı"),
        SesSinifi("PATLAMA", "Patlama", "patlama sesi", "Ani patlama — ateşleme veya egzozda geri tepme"),
        SesSinifi("GUMBURTU", "Gümbürtü", "gümbürtü", "Ağır, alçak frekanslı darbe"),
        SesSinifi("KAYNAMA", "Kaynama / fokurtu", "fokurtu", "Soğutma sıvısında kaynama sesi"),
        SesSinifi("BELIRSIZ_SES", "Tarif edilmemiş ses", "ses", "Müşteri ses duyuyor ancak niteliğini söylemedi"),
    )
}

# (sınıf, gösterilecek kök, kalıp). Kalıplar tr_kucuk metne uygulanır; esnek() ASCII'ye
# düşmüş ASR çıktısını da kabul eder. Tek heceli, başka anlamı olan kökler (tak, küt,
# pat, fış …) yalnız ikileme veya "diye" kalıbında kabul edilir.
_KALIPLAR: tuple[tuple[str, str, str], ...] = (
    ("GICIRTI", "gıcır", r"\bgıcır\w*(?:\s+gıcır\w*)?"),
    ("GICIRTI", "gıc", r"\bgıc(?:\s+gıc)+\b"),
    ("SURTUNME", "sürt", r"\bmetal(?:in)?\s+(?:metale|sesi|sürt\w*)"),
    ("SURTUNME", "sürt", r"\bdemir\s+(?:sesi|sürt\w*)"),
    ("SURTUNME", "sürt", r"\bsürt(?:ünme|üyor|ünüyor|me)\w*(?:\s+sesi)?"),
    ("SURTUNME", "kazı", r"\bkazı(?:yor|ma)\w*"),
    ("TIKIRTI", "tıkır", r"\btıkır\w*(?:\s+tıkır\w*)?"),
    ("TIKIRTI", "tık", r"\btık(?:\s+tık)+\b"),
    ("TIKIRTI", "tıkla", r"\btıkl(?:ıyor|adı|ama)\w*"),
    ("TAKIRTI", "takır", r"\btakır\w*(?:\s+takır\w*)?"),
    ("TAKIRTI", "tak", r"\btak(?:\s+tak)+\b"),
    ("KUTURTU", "kütür", r"\bkütür\w*(?:\s+kütür\w*)?"),
    ("KUTURTU", "küt", r"\bküt(?:\s+küt)+\b"),
    ("CITIRTI", "çıtır", r"\bçıtır\w*(?:\s+çıtır\w*)?"),
    ("CITIRTI", "çıt", r"\bçıt(?:\s+çıt)+\b"),
    ("CATIRTI", "çatır", r"\bçatır\w*(?:\s+çatır\w*)?"),
    ("CIZIRTI", "cızır", r"\bcızır\w*(?:\s+cızır\w*)?"),
    ("CIZIRTI", "cız", r"\bcız(?:\s+cız)+\b"),
    ("UGULTU", "uğul", r"\buğul\w*"),
    ("UGULTU", "vın", r"\bvın(?:la|lı|ıl|ıyor)\w*"),
    ("UGULTU", "vın", r"\bvın+(?:\s+vın+)+\b"),
    ("ISLIK", "ıslık", r"\bıslık\w*"),
    ("ISLIK", "fısıl", r"\bfısıl\w*"),
    ("ISLIK", "fış", r"\bf[ıi][sş]+(?:\s+f[ıi][sş]+)+\b"),
    ("HISIRTI", "hışır", r"\bhışır\w*(?:\s+hışır\w*)?"),
    ("HIRILTI", "hırıl", r"\bhırıl\w*(?:\s+hırıl\w*)?"),
    ("HIRILTI", "hır", r"\bhır(?:\s+hır)+\b"),
    ("VIZILTI", "vızıl", r"\bvızıl\w*"),
    ("VIZILTI", "vız", r"\bvız(?:\s+vız)+\b"),
    ("VIZILTI", "zangır", r"\bz[ıa]ngır\w*(?:\s+z[ıa]ngır\w*)?(?=\s+titre)"),
    (
        "TINGIRTI",
        "tangır",
        r"\b(?:şıngır|şangır|zangır|tangır|tıngır|şıkır|şakır)\w*(?:\s+(?:şıngır|şangır|zangır|tangır|tıngır|şıkır|şakır)\w*)?",
    ),
    ("PATLAMA", "patla", r"\bpatl(?:ama|ıyor|adı|ar)\w*"),
    ("PATLAMA", "pıt", r"\bp[ıa]t(?:\s+p[ıa]t)+\b"),
    ("GUMBURTU", "gümbür", r"\bgümbür\w*"),
    ("GUMBURTU", "güm", r"\bgüm(?:\s+güm)+\b"),
    ("GUMBURTU", "gümle", r"\bgümle\w*"),
    ("KAYNAMA", "fokur", r"\bfokur\w*"),
    ("KAYNAMA", "kayna", r"\bkayn(?:ıyor|ama)\w*"),
)

_DIYE = r"\b([a-zçğıöşüâîû]+(?:\s+[a-zçğıöşüâîû]+)?)\s+diye\s+(?:bir\s+)?(?:ses|gürültü|vuruntu|darbe)"
_GENEL_SES = r"\b(?:ses(?:i|ler|ler[ıi]|ten)?|gürültü\w*|vuruntu\w*)\b"
_LASTIK_YAKINI = r"\blasti[ğk]\w*"


def cozumle(yuzey: str, kok: str) -> str:
    """Yansıma sözcüğünün biçimbilimsel dökümü (insan okur için)."""
    kelimeler = tr_kucuk(yuzey).split()
    k = katla(kok)
    if len(kelimeler) >= 2 and all(katla(w).startswith(k[: max(2, len(k) - 1)]) for w in kelimeler):
        return "ikileme: " + " + ".join(kelimeler)
    w = kelimeler[0] if kelimeler else ""
    wk = katla(w)
    if not wk.startswith(k):
        return f"kök: {kok}"
    rest = wk[len(k):]
    if not rest:
        return f"{kok} (yansıma kökü)"
    if re.match(r"t[iu]", rest):
        tail = "" if len(rest) <= 2 else " + çekim eki"
        return f"{kok} + -tI (yansımadan ad yapım){tail}"
    if re.match(r"[iu]lt[iu]", rest):
        return f"{kok} + -(I)ltI (yansımadan ad yapım)"
    yapim = None
    if rest.startswith("d"):
        yapim, govde = "-dA- (yansımadan fiil yapım)", rest[1:]
    elif rest.startswith("l"):
        yapim, govde = "-lA- (yansımadan fiil yapım)", rest[1:]
    if yapim is None:
        return f"{kok} + {rest} (çekim)"
    if re.match(r"[iu]yor", govde):
        return f"{kok} + {yapim} + -(I)yor (şimdiki zaman; ünlü daralması)"
    if re.match(r"[ae]d[iu]", govde):
        return f"{kok} + {yapim} + -DI (görülen geçmiş)"
    if re.match(r"[ae]m[ae]", govde):
        return f"{kok} + {yapim} + -mA (ad-eylem)"
    if re.match(r"[ae]y[ae]n", govde):
        return f"{kok} + {yapim} + -(y)An (sıfat-fiil)"
    if re.match(r"[ae]r", govde):
        return f"{kok} + {yapim} + -r (geniş zaman)"
    return f"{kok} + {yapim} + çekim"


def ses_sembolizmi(soz: str) -> tuple[str, str]:
    """Sözlükte olmayan yansıma için sınıf tahmini ve gerekçesi.

    Türkçede yansımaların ses yapısı anlamla ilişkilidir; bu bir istatistik
    değil, kural tabanlı ve düşük güvenli bir ipucudur.
    """
    s = tr_kucuk(soz).replace(" ", "")
    if re.search(r"r{2,}|z{2,}", s):
        return "VIZILTI", "uzatılmış r/z → titreşim, vızıltı"
    if re.search(r"(u{2,}|ü{2,}|ı{2,}|n{2,})", s):
        return "UGULTU", "uzatılmış ünlü/genizsil → sürekli uğultu"
    if re.search(r"[sşz]", s) and not re.search(r"[ptkbdgç]", s):
        return "ISLIK", "yalnız ıslıklı ünsüz (s/ş/z) → hava kaçağı, ıslık"
    if re.match(r"[bdg]", s) and re.search(r"[aıouöü]", s):
        return "GUMBURTU", "tonlu patlamalı + kalın/yuvarlak ünlü → ağır, tok darbe"
    if re.match(r"[tkçp]", s) and re.search(r"[ıi]", s):
        return "TIKIRTI", "tonsuz patlamalı + dar ünlü → hafif, tiz tıkırtı"
    if re.match(r"[tkçp]", s) and re.search(r"[aou]", s):
        return "TAKIRTI", "tonsuz patlamalı + geniş/kalın ünlü → kaba vuruntu"
    if re.search(r"[gc][ıi]r", s):
        return "GICIRTI", "g/c + dar ünlü + r → gıcırtı ailesi"
    return "BELIRSIZ_SES", "ses yapısından güvenilir sınıf çıkmadı"


def yansimalari_bul(metin: str, kume: IzKumesi, parca: int = 0) -> None:
    """Yansıma izlerini kümeye ekler; lastik bağlamındaki 'patladı' belirti sayılır."""
    low = tr_kucuk(metin)
    lastik_var = bool(derle(_LASTIK_YAKINI).search(low))
    for sinif, kok, kalip in _KALIPLAR:
        for m in derle(kalip).finditer(low):
            if sinif == "PATLAMA" and lastik_var:
                continue  # "lastiğim patladı" akustik değil, belirti katmanında ele alınır
            yuzey = metin[m.start():m.end()]
            kume.ekle(
                Iz(
                    tur="yansima",
                    etiket=sinif,
                    metin=yuzey,
                    bas=m.start(),
                    son=m.end(),
                    aciklama=SINIFLAR[sinif].tarif,
                    cozumleme=cozumle(yuzey, kok),
                    guven=0.9,
                    parca=parca,
                )
            )
    for m in derle(_DIYE).finditer(low):
        soz_bas, soz_son = m.span(1)
        if kume.cakisiyor(soz_bas, soz_son, parca, ("yansima",)):
            continue
        soz = metin[soz_bas:soz_son]
        sinif, gerekce = ses_sembolizmi(soz)
        kume.ekle(
            Iz(
                tur="yansima",
                etiket=sinif,
                metin=soz,
                bas=soz_bas,
                son=soz_son,
                aciklama=SINIFLAR[sinif].tarif,
                cozumleme=f"“{soz} diye” aktarımı; ses sembolizmi: {gerekce}",
                guven=0.35 if sinif != "BELIRSIZ_SES" else 0.2,
                parca=parca,
            )
        )
    if not kume.tur("yansima") or all(i.parca != parca for i in kume.tur("yansima")):
        for m in derle(_GENEL_SES).finditer(low):
            kume.ekle(
                Iz(
                    tur="yansima",
                    etiket="BELIRSIZ_SES",
                    metin=metin[m.start():m.end()],
                    bas=m.start(),
                    son=m.end(),
                    aciklama=SINIFLAR["BELIRSIZ_SES"].tarif,
                    guven=0.2,
                    parca=parca,
                )
            )
            break
