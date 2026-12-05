# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Arıza anlatımındaki bağlam: belirti, ikaz lambası, koşul, konum, başlangıç, sıklık.

Türkçe arıza tarifinin asıl bilgisi eklerdedir:

* Zarf-fiiller koşulu taşır: fren yap-ınca, soğuk-ken, rampaya çık-tığında,
  hız art-tıkça.
* Ayrılma hâli konumu taşır: sağ ön-den, motor-dan, alt-tan, egzoz-dan.
* Süre eki başlangıcı taşır: üç gün-dür, dün-den beri; "bakımdan sonra"
  ise tekrar arıza (comeback) sinyalidir.

Kalıplar tr_kucuk metne uygulanır ve ``esnek()`` ile ASCII'ye düşmüş ASR
çıktısını da kabul eder.
"""

from __future__ import annotations

from backend.servis_kabul.metin import Iz, IzKumesi, derle, tr_kucuk

# --------------------------------------------------------------------------- belirtiler
BELIRTI_ADLARI = {
    "TITREME": "titreme",
    "SARSINTI": "sarsıntı",
    "TEKLEME": "tekleme",
    "CEKIS_DUSUK": "çekiş kaybı",
    "STOP": "stop etme",
    "CALISMAMA": "çalışmama",
    "HARARET": "hararet",
    "DUMAN": "duman",
    "KOKU_YANIK": "yanık kokusu",
    "KOKU_YAKIT": "yakıt kokusu",
    "KOKU_TATLI": "antifriz kokusu",
    "KOKU_KUKURT": "çürük yumurta kokusu",
    "SIZINTI_YAG": "yağ sızıntısı",
    "SIZINTI_SU": "su / antifriz sızıntısı",
    "SIZINTI_FREN": "fren hidroliği sızıntısı",
    "CEKME": "araç bir yana çekiyor",
    "DIREKSIYON_SERT": "direksiyon sertliği",
    "DIREKSIYON_KILIT": "direksiyon kilitlenmesi",
    "FREN_PEDAL_BOS": "fren pedalı boşa gidiyor",
    "VITES_ZOR": "vites geçişinde sorun",
    "DEBRIYAJ_KAYMA": "debriyaj kayması",
    "LASTIK_PATLAK": "lastik patlak / basınç kaybı",
    "KLIMA_SOGUTMUYOR": "klima soğutmuyor",
    "AKU_ZAYIF": "akü zayıf",
}

_BELIRTI_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("FREN_PEDAL_BOS", r"\bfren\w*\s+(?:pedal\w*\s+)?(?:boşa\s+gid\w*|yere\s+kadar\w*|tutmuyor|tutmadı|boşaldı|zayıf\w*)"),
    ("FREN_PEDAL_BOS", r"\bpedal\w*\s+(?:boşa\s+gid\w*|yere\s+kadar\w*|dibe\s+gid\w*)"),
    ("DIREKSIYON_KILIT", r"\bdireksiyon\w*\s+kilitlen\w*"),
    ("DIREKSIYON_SERT", r"\bdireksiyon\w*\s+(?:çok\s+)?(?:sert\w*|ağır\w*|zor\s+dön\w*)"),
    ("LASTIK_PATLAK", r"\blasti[ğk]\w*\s+(?:\w+\s+)?(?:patla\w*|patlak\w*|indi|inik|bas[ıi]nç\s+kayb\w*|havas[ıi]\s+ini\w*)"),
    ("TITREME", r"\btitre(?:me|şim|şiyor)\w*|\btitriyor\w*|\btitredi\w*"),
    ("SARSINTI", r"\bsars(?:ıntı|ıyor|ıldı)\w*|\bsilkel\w*"),
    ("TEKLEME", r"\btekl(?:e|i)\w*"),
    ("CEKIS_DUSUK", r"\bçekmiyor\w*|\bgaz\s+yemiyor\w*|\bgüç\s+kayb\w*|\bçeki[şs]\w*\s+(?:de\s+|da\s+)?(?:düş|yok|azal)\w*|\bhızlanmıyor\w*"),
    ("STOP", r"\bstop\s+(?:ed|etti|ediyor)\w*|\bkendi\s+kendine\s+(?:duruyor|stop)\w*|\bboğuluyor\w*"),
    ("CALISMAMA", r"\b(?:çalışmıyor|çalışmadı|çalışmaz)\w*|\bmarş\s+(?:basmıyor|almıyor|basmadı)\w*"),
    ("HARARET", r"\bhararet\w*|\bsu\s+kaynat\w*|\bmotor\w*\s+(?:aşırı\s+)?ısın(?:ıyor|dı)\w*|\bsıcaklık\s+göstergesi\w*\s+(?:kırmızı|yüksel)\w*"),
    ("DUMAN", r"\b(?:beyaz|mavi|siyah|kara|gri|yoğun)?\s*duman\w*"),
    ("KOKU_YANIK", r"\byanık\s+(?:\w+\s+)?koku\w*|\blastik\s+yanığı\s+koku\w*"),
    ("KOKU_YAKIT", r"\b(?:benzin|mazot|yakıt|dizel)\s+koku\w*"),
    ("KOKU_TATLI", r"\b(?:tatlı|antifriz)\s+(?:bir\s+)?koku\w*"),
    ("KOKU_KUKURT", r"\b(?:çürük\s+yumurta|kükürt)\s+koku\w*"),
    ("SIZINTI_FREN", r"\bfren\s+(?:hidroli[ğk]\w*|yağ\w*)\s+(?:\w+\s+)?(?:damlat|akıt|sız|eksil|azal)\w*"),
    ("SIZINTI_YAG", r"\byağ\w*\s+(?:\w+\s+)?(?:damlat|akıt|sız|kaçır|eksil)\w*|\baltına\s+yağ\b|\byağ\s+lekesi\w*"),
    ("SIZINTI_SU", r"\b(?:su|antifriz)\w*\s+(?:\w+\s+)?(?:damlat|akıt|sız|kaçır|eksil|azal)\w*|\baltına\s+su\b"),
    ("CEKME", r"\b(?:sağa|sola)\s+(?:doğru\s+)?çek(?:iyor|me|ti)\w*"),
    ("VITES_ZOR", r"\bvites\w*\s+(?:\w+\s+)?(?:geçmiyor|zor\s+geç\w*|takıl\w*|atıyor|boşa\s+düş\w*|vuruyor)"),
    ("DEBRIYAJ_KAYMA", r"\bdebriyaj\w*\s+(?:kay\w*|yüksel\w*|sert\w*)|\bdevir\s+yüksel\w*\s+ama\s+(?:hızlanm|gitm)\w*"),
    ("KLIMA_SOGUTMUYOR", r"\bklima\w*\s+(?:\w+\s+)?(?:soğutmuyor|soğutmadı|sıcak\s+üfl\w*|çalışmıyor)"),
    ("AKU_ZAYIF", r"\bakü\w*\s+(?:\w+\s+)?(?:bit\w*|zayıf\w*|boşal\w*|şarj\s+tutmuyor)"),
)

# --------------------------------------------------------------------------- ikaz lambaları
LAMBA_ADLARI = {
    "LAMBA_MOTOR": "motor arıza lambası",
    "LAMBA_YAG": "yağ basıncı lambası",
    "LAMBA_HARARET": "hararet lambası",
    "LAMBA_AKU": "akü/şarj lambası",
    "LAMBA_ABS": "ABS lambası",
    "LAMBA_AIRBAG": "hava yastığı lambası",
    "LAMBA_FREN": "fren uyarı lambası",
    "LAMBA_LASTIK": "lastik basınç lambası",
    "LAMBA_ESP": "ESP lambası",
}
_LAMBA_SONU = r"\s+(?:\w+\s+)?(?:lamba\w*|ışığı\w*|ikaz\w*|uyarı\w*|sembol\w*)"
_LAMBA_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("LAMBA_MOTOR", r"\b(?:motor\s+arıza|arıza|motor|check\s+engine|kontrol)" + _LAMBA_SONU),
    ("LAMBA_YAG", r"\byağ(?:\s+basınç\w*)?" + _LAMBA_SONU),
    ("LAMBA_HARARET", r"\b(?:hararet|sıcaklık)" + _LAMBA_SONU),
    ("LAMBA_AKU", r"\b(?:akü|şarj|batarya)" + _LAMBA_SONU),
    ("LAMBA_ABS", r"\babs" + _LAMBA_SONU),
    ("LAMBA_AIRBAG", r"\b(?:airbag|hava\s+yastığı)" + _LAMBA_SONU),
    ("LAMBA_FREN", r"\bfren" + _LAMBA_SONU),
    ("LAMBA_LASTIK", r"\blastik\s+basınç\w*" + _LAMBA_SONU),
    ("LAMBA_ESP", r"\besp" + _LAMBA_SONU),
)
_YANIP_SONUYOR = r"\byanıp\s+sön\w*|\bflaş\s+yap\w*"

# --------------------------------------------------------------------------- koşullar
KOSUL_ADLARI = {
    "FREN": "fren yaparken",
    "MARS": "marşa basınca",
    "DIREKSIYON": "direksiyonu çevirirken",
    "VIRAJ": "virajlarda",
    "TUMSEK": "tümsek ve bozuk yolda",
    "RAMPA": "rampada",
    "HIZ_YUKSEK": "yüksek hızda",
    "HIZLA_ARTAN": "hız arttıkça",
    "ROLANTI": "dururken / rölantide",
    "SOGUK": "motor soğukken",
    "SICAK": "motor ısındıktan sonra",
    "VITES": "vites değiştirirken",
    "GERI_VITES": "geri viteste",
    "KLIMA": "klima açıkken",
    "GAZ": "gaz verirken",
    "ISLAK": "yağmurda / ıslak zeminde",
    "YUKLU": "araç yüklüyken",
}
_SAYI_SOZ = r"\b(?:\d{2,3}|altmış|yetmiş|seksen|doksan|yüz(?:\s+(?:on|yirmi|otuz|kırk|elli))?)"
_KOSUL_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("FREN", r"\bfren\w*\s+(?:\w+\s+)?(?:yap|bas|tut)(?:ınca|ıyorken|arken|ken|tığımda|tığında|tıkça|ıldığında)\w*"),
    ("FREN", r"\bfrenle(?:rken|yince|diğimde|me\w*)|\bfren(?:ler)?(?:e|de|den)\b|\byavaşla(?:rken|yınca|dığımda)\w*"),
    ("MARS", r"\bmarş(?:a|ı)?\s+(?:bas|çevir)\w*|\bkontağ[ıi]\s+çevir\w*|\bçalıştırmaya\s+çalış\w*"),
    ("DIREKSIYON", r"\bdireksiyon\w*\s+(?:\w+\s+)?(?:çevir|kır|döndür)\w*"),
    ("DIREKSIYON", r"\bmanevra\w*|\bpark\s+(?:ed|yap)\w*|\bdöner(?:ken)?\b|\bdönüş(?:lerde|te)\w*"),
    ("VIRAJ", r"\bviraj\w*"),
    ("TUMSEK", r"\btümsek\w*|\bkasis\w*|\bçukur\w*|\bbozuk\s+yol\w*|\bparke\w*|\bengebe\w*|\btoprak\s+yol\w*"),
    ("RAMPA", r"\brampa\w*|\byokuş\w*"),
    ("HIZ_YUKSEK", _SAYI_SOZ + r"(?:\s*(?:km|kilometre))?(?:['’]?\w*)?\s+(?:\w+\s+)?(?:üstü\w*|üzeri\w*|geçince|geçtikten|sonra|civarında)"),
    ("HIZ_YUKSEK", r"\byüksek\s+hız\w*|\botoyol\w*|\bhızlı\s+giderken"),
    ("HIZLA_ARTAN", r"\bhız\w*\s+art\w*|\bhızlandıkça|\bhızlanınca|\bhızlandığımda"),
    ("ROLANTI", r"\brölanti\w*|\bdururken|\bbeklerken|\btrafikte|\bışıkta|\bpark\s+halinde"),
    ("SOGUK", r"\bsoğukken|\bsoğuk\s+(?:havada|motorda)|\bsabahları|\bsabah\s+ilk|\bilk\s+çalıştır\w*|\bilk\s+marş\w*"),
    ("SICAK", r"\bısın(?:dıktan|ınca|dığında)\w*|\bmotor\s+ısın\w*|\buzun\s+yol(?:da|dan\s+sonra)\w*"),
    ("GERI_VITES", r"\bgeri\s+vites\w*|\bgeri\s+giderken"),
    ("VITES", r"\bvites\w*\s+(?:\w+\s+)?(?:değiştir|geç|at|geçir)(?:irken|ince|erken|ken|tiğimde|tiğinde)\w*|\bdebriyaj\w*\s+(?:bas|bırak)\w*"),
    ("KLIMA", r"\bklima\w*\s+(?:\w+\s+)?(?:aç(?:ınca|ıkken|tığımda|arken)|çalışırken)\w*"),
    ("GAZ", r"\bgaz\w*\s+(?:\w+\s+)?(?:ver|bas|kökle)(?:ince|ınca|dikçe|dıkça|irken|arken|tiğimde|diğimde|tığımda)?\w*|\bkalk(?:ışta|arken|ış\s+yaparken)\w*|\bhızlanırken"),
    ("ISLAK", r"\byağmur\w*|\bıslak\w*|\byıkat\w*"),
    ("YUKLU", r"\byüklü(?:yken)?\b|\bbagaj\w*\s+dolu\w*"),
)

# --------------------------------------------------------------------------- konum
KONUM_ADLARI = {
    "SAG_ON": "sağ ön",
    "SOL_ON": "sol ön",
    "SAG_ARKA": "sağ arka",
    "SOL_ARKA": "sol arka",
    "ON": "ön taraf",
    "ARKA": "arka taraf",
    "MOTOR_BOLMESI": "motor bölmesi",
    "ALT": "aracın altı",
    "KABIN_ON": "torpido / gösterge paneli",
    "DIREKSIYON_KOLONU": "direksiyon",
    "PEDAL": "pedallar",
    "EGZOZ": "egzoz",
    "TEKERLEK": "tekerlek",
    "BAGAJ": "bagaj",
    "TAVAN": "tavan",
    "KAPI": "kapılar",
}
_KONUM_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("SAG_ON", r"\bsağ\s+ön\w*"),
    ("SOL_ON", r"\bsol\s+ön\w*"),
    ("SAG_ARKA", r"\bsağ\s+arka\w*"),
    ("SOL_ARKA", r"\bsol\s+arka\w*"),
    ("ON", r"\bön\s+(?:taraf|tekerlek|teker|kısım|düzen|takım)\w*|\bönden\b|\bönde\b"),
    ("ARKA", r"\barka\s+(?:taraf|tekerlek|teker|kısım)\w*|\barkadan\b|\barkada\b"),
    ("MOTOR_BOLMESI", r"\bmotor(?:dan|un\s+(?:oradan|tarafından|içinden|altından)|\s+taraf\w*|\s+bölme\w*|\s+kısm\w*)\b|\bkaput\w*|\bturbo(?:dan|nun\s+oradan)\b"),
    ("ALT", r"\balttan\b|\baltından\b|\baracın\s+alt\w*|\balt\s+taraf\w*"),
    ("KABIN_ON", r"\btorpido\w*|\bgösterge\s+panel\w*|\bkonsol\w*|\bkokpit\w*"),
    ("DIREKSIYON_KOLONU", r"\bdireksiyon(?:dan|un\s+içinden|\s+kolon\w*)\b"),
    ("PEDAL", r"\bpedal(?:dan|lardan|da)\b"),
    ("EGZOZ", r"\begzoz\w*"),
    ("TEKERLEK", r"\btekerlek\w*|\bteker(?:den|lerden|in)\b|\bjant\w*"),
    ("BAGAJ", r"\bbagaj\w*"),
    ("TAVAN", r"\btavan\w*|\bsunroof\w*"),
    ("KAPI", r"\bkapı(?:dan|lardan|nın)\w*"),
)

# --------------------------------------------------------------------------- başlangıç ve sıklık
_SAYI_KELIME = r"\b(?:\d+|bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|birkaç|bir\s+kaç|kaç)"
_BASLANGIC_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("SURE", _SAYI_KELIME + r"\s+(?:gün|hafta|ay|yıl)(?:dır|dir|dur|dür|tır|tir|tur|tür)\w*"),
    ("SURE", r"\b(?:dün|geçen\s+(?:hafta|ay)|bu\s+sabah|bugün|sabah)(?:den|dan|ten|tan)?\s+beri"),
    ("SERVIS_SONRASI", r"\b(?:bakım|servis|tamir|onarım|lastik\s+değişim|balata\s+değişim|yağ\s+değişim)\w*\s+(?:\w+\s+)?sonra"),
    ("SERVIS_SONRASI", r"\bservisten\s+(?:aldıktan|çıktıktan|geldikten)\s+sonra"),
    ("SERVIS_SONRASI", r"\b(?:o\s+)?(?:değişim|işlem|tamir|onarım)(?:den|dan)\s+sonra"),
    ("YENI", r"\byeni\s+başladı|\bilk\s+(?:defa|kez)"),
)
_SIKLIK_KALIPLARI: tuple[tuple[str, str], ...] = (
    ("SUREKLI", r"\bsürekli\b|\bher\s+zaman\b|\bdevamlı\b|\bhep\b"),
    ("ARALIKLI", r"\barada\s+bir\b|\bara\s+(?:ara|sıra)\b|\bbazen\b|\bzaman\s+zaman\b|\bnadiren\b"),
    ("ARTAN", r"\bgiderek\s+art\w*|\bgün\s+geçtikçe|\bartıyor\b|\bçoğaldı\b|\bşiddetlendi\b"),
)
SIKLIK_ADLARI = {"SUREKLI": "sürekli", "ARALIKLI": "ara sıra", "ARTAN": "giderek artıyor"}


def _tara(metin: str, low: str, kume: IzKumesi, tur: str, kaliplar, adlar, parca: int, guven: float) -> None:
    for etiket, kalip in kaliplar:
        for m in derle(kalip).finditer(low):
            yuzey = metin[m.start():m.end()].strip()
            if not yuzey:
                continue
            bas = m.start() + (len(metin[m.start():m.end()]) - len(metin[m.start():m.end()].lstrip()))
            kume.ekle(
                Iz(
                    tur=tur,
                    etiket=etiket,
                    metin=yuzey,
                    bas=bas,
                    son=bas + len(yuzey),
                    aciklama=adlar.get(etiket, etiket) if adlar else "",
                    guven=guven,
                    parca=parca,
                )
            )


def baglami_bul(metin: str, kume: IzKumesi, parca: int = 0) -> None:
    low = tr_kucuk(metin)
    _tara(metin, low, kume, "belirti", _BELIRTI_KALIPLARI, BELIRTI_ADLARI, parca, 0.85)
    _tara(metin, low, kume, "lamba", _LAMBA_KALIPLARI, LAMBA_ADLARI, parca, 0.9)
    yanip = derle(_YANIP_SONUYOR).search(low)
    if yanip:
        for iz in list(kume.tur("lamba")):
            if iz.parca == parca and iz.etiket == "LAMBA_MOTOR":
                kume.izler.remove(iz)
                kume.izler.append(
                    Iz(**{**iz.to_dict(), "deger": "yanıp sönüyor", "aciklama": iz.aciklama + " (yanıp sönüyor)"})
                )
    _tara(metin, low, kume, "kosul", _KOSUL_KALIPLARI, KOSUL_ADLARI, parca, 0.8)
    for iz in list(kume.tur("kosul")):
        if iz.etiket == "HIZ_YUKSEK" and iz.parca == parca and iz.deger is None:
            m = derle(_SAYI_SOZ).search(tr_kucuk(iz.metin))
            if m:
                kume.izler.remove(iz)
                kume.izler.append(Iz(**{**iz.to_dict(), "deger": iz.metin[m.start():m.end()]}))
    _tara(metin, low, kume, "konum", _KONUM_KALIPLARI, KONUM_ADLARI, parca, 0.8)
    _tara(metin, low, kume, "baslangic", _BASLANGIC_KALIPLARI, {
        "SURE": "başlangıç süresi",
        "SERVIS_SONRASI": "servis/bakım sonrası başladı — tekrar arıza sinyali",
        "YENI": "yeni başladı",
    }, parca, 0.85)
    _tara(metin, low, kume, "siklik", _SIKLIK_KALIPLARI, SIKLIK_ADLARI, parca, 0.8)
