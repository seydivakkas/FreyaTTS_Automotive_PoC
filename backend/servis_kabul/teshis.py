# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Kural tabanlı ön sınıflama: ses imzası + koşul + konum → olası sistem.

Bu bir tanı değildir. Her hipotez, servis danışmanına "aracı lifte
aldığınızda önce buraya bakın" diyen bir kontrol listesidir. Puan bir
olasılık değil, kuralın kanıtla ne kadar örtüştüğünü gösteren **kural
puanıdır** (0–1). Kalibrasyon ve doğruluk ölçümü pilotta, usta
bulgularıyla karşılaştırılarak yapılmalıdır.

İlgili DTC kodları yalnızca ``backend.diagnostics.DTC_REGISTRY`` içinde
bulunanlardan seçilir; kayıtta olmayan kod uydurulmaz.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from backend.servis_kabul.metin import IzKumesi


@dataclass(frozen=True)
class Kural:
    kod: str
    sistem: str  # hafıza eşleşmesi için kanonik sistem anahtarı
    baslik: str
    uzmanlik: str
    sure_dk: int
    kontroller: tuple[str, ...]
    sesler: frozenset[str] = frozenset()
    belirtiler: frozenset[str] = frozenset()
    kosullar: frozenset[str] = frozenset()
    konumlar: frozenset[str] = frozenset()
    kosul_sart: bool = False  # sesi doğrulamak için koşul gerekir; yoksa zayıf aday
    zorunlu: tuple[str, ...] = ()  # ("konum",) gibi: listedekilerden en az biri eşleşmezse kural hiç çalışmaz
    dtc: tuple[str, ...] = ()
    ayirt_soru: str | None = None
    soru_gereksiz: frozenset[str] = frozenset()  # bu etiketlerden biri zaten söylendiyse soru sorulmaz
    agirlik: float = 1.0


def _fs(*xs: str) -> frozenset[str]:
    return frozenset(xs)


_TEKER = _fs("SAG_ON", "SOL_ON", "SAG_ARKA", "SOL_ARKA", "ON", "ARKA", "TEKERLEK")
_ON = _fs("SAG_ON", "SOL_ON", "ON", "TEKERLEK")

KURALLAR: tuple[Kural, ...] = (
    Kural("FREN_BALATA", "fren", "Fren balatası aşınma uyarısı / disk yüzeyi", "Fren", 45,
          ("Balata kalınlığı ölçümü (mm)", "Disk yüzeyi ve minimum kalınlık", "Aşınma uyarı sacı/sensörü"),
          sesler=_fs("GICIRTI", "SURTUNME"), kosullar=_fs("FREN"), konumlar=_TEKER, kosul_sart=True,
          ayirt_soru="Gıcırtı fren pedalını bıraktığınızda da sürüyor mu?"),
    Kural("FREN_DISK", "fren", "Fren diski yüzey bozukluğu (eğrilme)", "Fren", 45,
          ("Disk salgı ölçümü (komparatör)", "Disk kalınlık farkı"),
          belirtiler=_fs("TITREME", "SARSINTI"), kosullar=_fs("FREN"), kosul_sart=True,
          ayirt_soru="Titreşimi direksiyonda mı, yoksa fren pedalında mı hissediyorsunuz?"),
    Kural("AKS_KAFASI", "aktarma", "Aks kafası (homokinetik mafsal) / körük", "Süspansiyon & Aktarma", 60,
          ("Aks körüğü yırtık ve gres kaçağı", "Tam kilit manevrada ses testi"),
          sesler=_fs("TIKIRTI", "TAKIRTI", "KUTURTU"), kosullar=_fs("DIREKSIYON", "VIRAJ"), konumlar=_ON, kosul_sart=True,
          ayirt_soru="Ses direksiyonu sonuna kadar çevirip manevra yaparken mi artıyor?"),
    Kural("ON_DUZEN", "suspansiyon", "Ön düzen: rotil, z-rot, salıncak burcu, amortisör takozu", "Süspansiyon", 60,
          ("Ön düzen boşluk kontrolü (lift)", "Z-rot ve rotil boşluk testi", "Amortisör üst takozu"),
          sesler=_fs("TAKIRTI", "KUTURTU", "TIKIRTI", "GUMBURTU"), kosullar=_fs("TUMSEK"), konumlar=_TEKER, kosul_sart=True,
          ayirt_soru="Ses yalnız tümsek ve bozuk yolda mı, yoksa düz yolda da var mı?"),
    Kural("BURC_GICIRTI", "suspansiyon", "Salıncak / viraj demiri burçları (kuru burç gıcırtısı)", "Süspansiyon", 45,
          ("Burç ve takoz görsel kontrolü", "Yük altında esneme sesi testi"),
          sesler=_fs("GICIRTI"), kosullar=_fs("TUMSEK", "DIREKSIYON", "RAMPA"), konumlar=_TEKER, zorunlu=("kosul",), agirlik=0.8),
    Kural("TEKER_RULMANI", "rulman", "Teker rulmanı", "Süspansiyon & Aktarma", 60,
          ("Lift üzerinde teker boşluğu ve dönüş sesi", "Yol testinde viraj yüküyle ses değişimi"),
          sesler=_fs("UGULTU"), kosullar=_fs("HIZLA_ARTAN", "HIZ_YUKSEK", "VIRAJ"), konumlar=_TEKER,
          ayirt_soru="Virajda sağa ya da sola dönerken uğultu artıyor veya azalıyor mu?", soru_gereksiz=_fs("VIRAJ")),
    Kural("LASTIK_ASINMA", "lastik", "Lastik düzensiz aşınması / diş yapısı", "Lastik & Rot", 30,
          ("Diş derinliği ve düzensiz aşınma", "Lastik basınçları"),
          sesler=_fs("UGULTU"), kosullar=_fs("HIZLA_ARTAN", "HIZ_YUKSEK"), agirlik=0.8,
          ayirt_soru="Virajda sağa ya da sola dönerken uğultu artıyor veya azalıyor mu?"),
    Kural("BALANS_ROT", "lastik", "Jant balansı / rot ayarı", "Lastik & Rot", 30,
          ("Balans ayarı", "Jant eğriliği", "Rot ölçümü"),
          belirtiler=_fs("TITREME"), kosullar=_fs("HIZ_YUKSEK"), kosul_sart=True,
          ayirt_soru="Titreme belirli bir hız aralığında başlayıp sonra geçiyor mu?"),
    Kural("KAYIS", "kayis", "V kayışı / alternatör kayışı ve gergi rulmanı", "Motor Mekanik", 30,
          ("Kayış gerginliği ve çatlak", "Gergi ve avara rulmanı sesi"),
          sesler=_fs("GICIRTI", "UGULTU"), kosullar=_fs("SOGUK", "KLIMA", "GAZ", "ROLANTI"), konumlar=_fs("MOTOR_BOLMESI"),
          kosul_sart=True,
          ayirt_soru="Ses sabah ilk çalıştırmada ya da klimayı açınca mı belirginleşiyor?", soru_gereksiz=_fs("SOGUK", "KLIMA")),
    Kural("SUPAP_ITICI", "motor", "Hidrolik itici / supap boşluğu (önce yağ seviyesi)", "Motor Mekanik", 60,
          ("Motor yağ seviyesi ve viskozitesi", "İtici sesi (stetoskop)"),
          sesler=_fs("TIKIRTI"), kosullar=_fs("ROLANTI", "SOGUK", "SICAK"), konumlar=_fs("MOTOR_BOLMESI"), kosul_sart=True,
          ayirt_soru="Motor ısındıktan sonra tıkırtı azalıyor mu?", soru_gereksiz=_fs("SICAK")),
    Kural("MARS_AKU", "elektrik", "Akü zayıf veya marş motoru (marş tık tık edip çalışmıyor)", "Elektrik", 30,
          ("Akü voltaj ve CCA testi", "Marş motoru akım çekişi", "Kutup başı oksitlenmesi"),
          sesler=_fs("TIKIRTI", "TAKIRTI"), belirtiler=_fs("CALISMAMA", "AKU_ZAYIF"), kosullar=_fs("MARS", "SOGUK"),
          zorunlu=("belirti", "kosul_MARS"),
          ayirt_soru="Marşa bastığınızda gösterge ışıkları sönükleşiyor mu?", agirlik=1.2),
    Kural("SARJ", "elektrik", "Şarj sistemi / akü", "Elektrik", 30,
          ("Şarj voltajı (alternatör)", "Akü sağlık testi"),
          belirtiler=_fs("CALISMAMA", "AKU_ZAYIF", "LAMBA_AKU"), agirlik=0.9),
    Kural("VAKUM", "motor_yonetimi", "Vakum / emme hattı kaçağı", "Motor Yönetimi", 45,
          ("Duman testiyle kaçak arama", "Emme manifoldu contası"),
          sesler=_fs("ISLIK", "HISIRTI"), kosullar=_fs("ROLANTI"), konumlar=_fs("MOTOR_BOLMESI"), dtc=("P0171",)),
    Kural("TURBO_HORTUM", "turbo", "Turbo / intercooler hortum kaçağı", "Motor Yönetimi", 45,
          ("Turbo hortum ve kelepçeleri", "Emme hattı basınç testi"),
          sesler=_fs("ISLIK", "HISIRTI"), belirtiler=_fs("CEKIS_DUSUK"), kosullar=_fs("GAZ", "RAMPA"),
          ayirt_soru="Gaz verdiğinizde çekişte düşüş hissediyor musunuz?", soru_gereksiz=_fs("CEKIS_DUSUK")),
    Kural("ATESLEME", "atesleme", "Ateşleme: buji / bobin (tekleme)", "Motor Yönetimi", 45,
          ("OBD arıza kodu okuma", "Buji ve bobin kontrolü"),
          belirtiler=_fs("TEKLEME", "SARSINTI", "LAMBA_MOTOR", "CEKIS_DUSUK"), kosullar=_fs("ROLANTI", "GAZ", "SOGUK"),
          dtc=("P0300", "P0301", "P0302", "P0303", "P0304"),
          ayirt_soru="Motor arıza lambası yanıyor mu; yanıyorsa sabit mi, yanıp sönüyor mu?",
          soru_gereksiz=_fs("LAMBA_MOTOR")),
    Kural("SOGUTMA", "sogutma", "Soğutma sistemi: termostat, su pompası, radyatör, fan", "Motor Mekanik", 60,
          ("Antifriz seviyesi", "Basınç testi", "Fan devreye girme", "Termostat açılma"),
          sesler=_fs("KAYNAMA"), belirtiler=_fs("HARARET", "KOKU_TATLI", "SIZINTI_SU", "LAMBA_HARARET"), dtc=("P0128",),
          agirlik=1.2),
    Kural("EGZOZ_KALKAN", "egzoz", "Egzoz ısı kalkanı veya gevşek egzoz askısı", "Egzoz", 30,
          ("Isı kalkanı kelepçeleri", "Egzoz askı lastikleri"),
          sesler=_fs("TINGIRTI", "TAKIRTI", "VIZILTI"), konumlar=_fs("ALT", "EGZOZ"), kosullar=_fs("ROLANTI", "TUMSEK"),
          zorunlu=("konum",),
          ayirt_soru="Ses aracın altından, özellikle rölantide ya da belirli bir devirde mi geliyor?",
          soru_gereksiz=_fs("ALT", "EGZOZ")),
    Kural("EGZOZ_KACAK", "egzoz", "Egzoz kaçağı / delik veya katalizör", "Egzoz", 45,
          ("Egzoz hattı kaçak kontrolü", "Katalizör verimi (OBD)"),
          sesler=_fs("HIRILTI", "PATLAMA"), belirtiler=_fs("KOKU_KUKURT"), konumlar=_fs("EGZOZ", "ALT"), dtc=("P0420",)),
    Kural("SANZIMAN", "sanziman", "Şanzıman / debriyaj seti / şanzıman takozu", "Şanzıman", 90,
          ("Şanzıman yağı seviye ve durumu", "Şanzıman ve motor takozları", "OBD şanzıman kodları"),
          sesler=_fs("KUTURTU", "TAKIRTI", "GUMBURTU"), belirtiler=_fs("VITES_ZOR"), kosullar=_fs("VITES", "GERI_VITES", "GAZ"),
          zorunlu=("kosul", "belirti"),
          dtc=("P0700",), ayirt_soru="Aracınızın şanzımanı manuel mi, otomatik mi?"),
    Kural("DEBRIYAJ", "debriyaj", "Debriyaj balatası kayması", "Şanzıman", 120,
          ("Debriyaj kaçırma testi", "Pedal serbest boşluğu"),
          belirtiler=_fs("DEBRIYAJ_KAYMA", "KOKU_YANIK"), kosullar=_fs("RAMPA", "GAZ", "YUKLU")),
    Kural("KLIMA", "klima", "Klima: gaz, kompresör, kavrama", "Klima", 45,
          ("Klima gaz basıncı", "Kompresör kavraması", "Kabin filtresi"),
          sesler=_fs("CIZIRTI", "UGULTU", "TIKIRTI"), belirtiler=_fs("KLIMA_SOGUTMUYOR"), kosullar=_fs("KLIMA"),
          zorunlu=("kosul", "belirti")),
    Kural("ELEKTRIK_PARAZIT", "elektrik", "Elektrik / ses sistemi paraziti, gevşek konnektör", "Elektrik", 30,
          ("Konnektör ve şase bağlantıları", "Ses sistemi parazit testi"),
          sesler=_fs("CIZIRTI", "VIZILTI"), konumlar=_fs("KABIN_ON", "KAPI", "BAGAJ"), zorunlu=("konum",), agirlik=0.8),
    Kural("IC_TRIM", "trim", "İç trim / panel klipsleri", "Kaporta & Trim", 30,
          ("Panel klips ve keçe kontrolü",),
          sesler=_fs("CITIRTI", "TINGIRTI", "TIKIRTI", "VIZILTI"), konumlar=_fs("KABIN_ON", "KAPI", "TAVAN", "BAGAJ"),
          kosullar=_fs("TUMSEK"), zorunlu=("konum",)),
    Kural("ROT_CEKME", "lastik", "Rot ayarı, lastik basıncı veya kaliper takılması", "Lastik & Rot", 30,
          ("Rot ölçümü", "Lastik basınçları", "Kaliper serbest dönüş"),
          belirtiler=_fs("CEKME"), kosullar=_fs("FREN", "HIZ_YUKSEK"),
          ayirt_soru="Araç yalnız fren yaparken mi çekiyor, düz giderken de mi?"),
    Kural("DIREKSIYON_SERVO", "direksiyon", "Direksiyon yardımı (hidrolik pompa / elektrikli servo)", "Süspansiyon & Aktarma", 45,
          ("Hidrolik seviyesi ve pompa sesi", "EPS arıza kayıtları"),
          sesler=_fs("GICIRTI", "UGULTU"), belirtiler=_fs("DIREKSIYON_SERT"), kosullar=_fs("DIREKSIYON"),
          zorunlu=("kosul", "belirti")),
    Kural("YAG_KACAGI", "motor", "Motor / şanzıman yağ kaçağı (conta, keçe)", "Motor Mekanik", 45,
          ("Kaçak noktası tespiti", "Yağ seviyesi"),
          belirtiler=_fs("SIZINTI_YAG", "LAMBA_YAG")),
    Kural("YAKIT_KACAGI", "yakit", "Yakıt hattı kaçağı", "Motor Yönetimi", 45,
          ("Yakıt hattı ve enjektör bağlantıları",), belirtiler=_fs("KOKU_YAKIT"), agirlik=1.3),
    Kural("ABS_SENSOR", "fren", "ABS / teker hız sensörü", "Fren", 30,
          ("ABS arıza kodu okuma", "Sensör ve kablo kontrolü"), belirtiler=_fs("LAMBA_ABS", "LAMBA_ESP"), dtc=("C0035",)),
    Kural("AIRBAG", "airbag", "Hava yastığı sistemi", "Elektrik", 45,
          ("SRS arıza kodu okuma", "Koltuk altı konnektörleri"), belirtiler=_fs("LAMBA_AIRBAG"), dtc=("B0001",)),
    Kural("LASTIK_HASAR", "lastik", "Lastik hasarı / basınç kaybı", "Lastik & Rot", 20,
          ("Lastik ve jant hasar kontrolü", "Basınç sensörü"), belirtiler=_fs("LASTIK_PATLAK", "LAMBA_LASTIK"), agirlik=1.3),
    Kural("FREN_HIDROLIK", "fren", "Fren hidroliği / ana merkez", "Fren", 60,
          ("Hidrolik seviyesi ve kaçak", "Ana merkez testi"),
          belirtiler=_fs("FREN_PEDAL_BOS", "SIZINTI_FREN", "LAMBA_FREN"), agirlik=1.4),
)

KURAL_INDEKSI = {k.kod: k for k in KURALLAR}


@dataclass
class Hipotez:
    kod: str
    sistem: str
    baslik: str
    kural_puani: float
    uzmanlik: str
    tahmini_sure_dk: int
    kontroller: list[str]
    ilgili_dtc: list[dict[str, str]] = field(default_factory=list)
    kanit: list[str] = field(default_factory=list)
    ayirt_soru: str | None = None
    konum_onemli: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _dtc_bilgisi(kodlar: tuple[str, ...]) -> list[dict[str, str]]:
    try:
        from backend.diagnostics import DTC_REGISTRY
    except Exception:  # pragma: no cover - teşhis modülü yoksa kod göstermeyiz
        return []
    out = []
    for kod in kodlar:
        info = DTC_REGISTRY.get(kod)
        if info:
            out.append({"kod": kod, "aciklama": info.get("desc", "")})
    return out


def siniflandir(kume: IzKumesi, en_fazla: int = 3) -> list[Hipotez]:
    sesler = set(kume.etiketler("yansima"))
    belirtiler = set(kume.etiketler("belirti")) | set(kume.etiketler("lamba"))
    kosullar = set(kume.etiketler("kosul"))
    konumlar = set(kume.etiketler("konum"))
    soylenen = sesler | belirtiler | kosullar | konumlar

    adaylar: list[tuple[float, Hipotez]] = []
    for k in KURALLAR:
        ses_es = sesler & k.sesler
        bel_es = belirtiler & k.belirtiler
        if not ses_es and not bel_es:
            continue
        kos_es = kosullar & k.kosullar
        kon_es = konumlar & k.konumlar
        if k.zorunlu:
            karsilanan = {
                "kosul": bool(kos_es),
                "konum": bool(kon_es),
                "belirti": bool(bel_es),
                **{f"kosul_{c}": c in kosullar for c in k.kosullar},
            }
            if not any(karsilanan.get(z, False) for z in k.zorunlu):
                continue
        if k.kosul_sart and not kos_es and not bel_es:
            # Ses var ama ayırt edici koşul yok: kural zayıf aday olarak kalır.
            ham = 0.25
        else:
            ham = 0.45 if (ses_es or bel_es) else 0.0
            if ses_es and bel_es:
                ham += 0.15
            ham += min(len(kos_es), 2) * 0.17
            ham += 0.12 if kon_es else 0.0
        ham = min(1.0, ham * k.agirlik)
        kanit = sorted(ses_es | bel_es | kos_es | kon_es)
        adaylar.append(
            (
                ham,
                Hipotez(
                    kod=k.kod,
                    sistem=k.sistem,
                    baslik=k.baslik,
                    kural_puani=round(ham, 2),
                    uzmanlik=k.uzmanlik,
                    tahmini_sure_dk=k.sure_dk,
                    kontroller=list(k.kontroller),
                    ilgili_dtc=_dtc_bilgisi(k.dtc),
                    kanit=kanit,
                    ayirt_soru=None if (k.soru_gereksiz & soylenen) else k.ayirt_soru,
                    konum_onemli=bool(k.konumlar),
                ),
            )
        )
    adaylar.sort(key=lambda x: (-x[0], x[1].kod))
    guclu = [h for puan, h in adaylar if puan >= 0.3]
    secilen = guclu if guclu else [h for _, h in adaylar[:1]]
    return secilen[:en_fazla]
