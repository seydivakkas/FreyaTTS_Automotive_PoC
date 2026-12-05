# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı dinleme ve regresyon cümle seti (telaffuz QA).

Teknokent araştırma brifindeki "Türkçe telaffuz problemleri", "doğal okunuş"
ve "örnek ses kayıtları" çıktıları için, Leyla'nın en sık hata yapabileceği
yerleri hedefleyen bir cümle seti üretir:

* brif örnek cümleleri,
* yazılışa göre yanlış çıkacak marka/model ekleri (Peugeot'da, Renault'nun …),
* noktalı saat + ek (15.00'te, 10.30'da),
* 81 il, ayrılma ekiyle ve beklenen Sezer vurgusuyla,
* Usta Kulağı yankı cümleleri (gıcırtıyı, tıkırtıyı …).

Sütunlar, FreyaTTS_Otomotiv_Turkce_Telaffuz_Sezer_ve_Test_Cumleleri.xlsx
çalışma kitabının DINLEME_QA sayfasıyla aynıdır; CSV doğrudan oraya
yapıştırılabilir. Hiçbir satır "dinlendi" olarak işaretlenmez.

    .venv\\Scripts\\python -m scripts.usta_kulagi_dinleme_seti
    .venv\\Scripts\\python -m scripts.usta_kulagi_dinleme_seti --sentezle --sunucu http://127.0.0.1:8000

``--sentezle`` yalnız **yerelde çalışan** Freya sunucusunun ``/api/synthesize``
uç noktasını kullanır (modeller orada yüklü olmalı; aktif görüşme varken 409
döner). İnternete çıkmaz, model indirmez; metin bir kez, sunucuda normalize
edilir. Parola ``ADMIN_PASSWORD`` ortam değişkeninden okunur.
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# backend içe aktarılmadan önce: işletim verisine dokunulmasın.
_gecici = tempfile.TemporaryDirectory(prefix="freya-uk-dinleme-", ignore_cleanup_errors=True)
os.environ.setdefault("DATABASE_URL", "sqlite:///" + (Path(_gecici.name) / "x.db").as_posix())
os.environ.setdefault("AUTO_LOAD_MODELS", "0")

from backend.servis_kabul.ek import ekle  # noqa: E402
from backend.servis_kabul.motor import KabulGirdisi, analiz_et  # noqa: E402
from backend.servis_kabul.sezer import IL_ADLARI, vurgu  # noqa: E402
from backend.text import normalize  # noqa: E402

SUTUNLAR = [
    "QA ID",
    "Test ID",
    "Senaryo",
    "Yazılı metin",
    "Beklenen TTS metni",
    "Beklenen (ek / vurgu)",
    "Gerekçe",
    "Ses / seed",
    "Gerçekte duyulan",
    "Hata türü",
    "Durum",
    "Önem",
    "Karar",
    "Test tarihi",
    "Ses dosyası",
    "Not",
]

BRIF_ORNEKLERI = [
    "Volkswagen Passat aracınız için sizi arıyorum.",
    "Aracınızın tahmini değeri 1.250.000 TL.",
    "Sizin için yarın saat 14.30'da ekspertiz randevusu oluşturabiliriz.",
]
MARKALAR = ["Peugeot", "Renault", "BMW", "Citroën", "Chevrolet", "Hyundai", "Volkswagen", "Ford", "Opel", "Fiat",
            "Toyota", "Togg", "Q3", "3008", "Clio", "Passat", "Corolla", "Egea", "Mégane"]
EK_SABLONU = {
    "ilgi": "{} modeli nedir?",
    "yonelme": "{} uygun bir ön kontrol saati bulalım.",
    "bulunma": "Kayıtlarımızda {} bir bakım görünüyor.",
    "iyelik_2c": "{} için yarın sabah yerimiz var.",
}
SAATLER = ["09.00", "09.30", "10.00", "10.30", "11.00", "11.30", "12.00", "13.00", "13.30", "14.00", "14.30", "15.00",
           "15.30", "16.00", "16.30", "17.00", "17.30", "18.00"]
YANKI_ORNEKLERI = [
    "Arabam fren yapınca gıcır gıcır ediyor.",
    "Tümsekten geçerken sağ önden takırtı geliyor.",
    "Otoyolda 90'ın üstünde uğultu başladı, hızlandıkça artıyor.",
    "Sabahları ilk çalıştırınca motordan tıkırtı geliyor.",
    "Marşa basıyorum tık tık yapıyor ama çalışmıyor.",
    "Gaz verince turbodan ıslık sesi geliyor.",
    "Aracın altından şıngır şıngır bir ses var rölantide.",
    "Vites değiştirirken kütür kütür ses geliyor.",
    "Yağ lambası yandı, motor da ısınıyor.",
]


def _satir(qa: int, test_id: str, senaryo: str, yazili: str, beklenen: str, gerekce: str, not_: str = "") -> dict:
    return {
        "QA ID": f"UK{qa:04d}",
        "Test ID": test_id,
        "Senaryo": senaryo,
        "Yazılı metin": yazili,
        "Beklenen TTS metni": normalize(yazili)["normalized"],
        "Beklenen (ek / vurgu)": beklenen,
        "Gerekçe": gerekce,
        "Ses / seed": "Leyla / 9",
        "Gerçekte duyulan": "",
        "Hata türü": "",
        "Durum": "Dinlenmedi",
        "Önem": "",
        "Karar": "",
        "Test tarihi": "",
        "Ses dosyası": "",
        "Not": not_,
    }


def satirlari_uret() -> list[dict]:
    satirlar: list[dict] = []
    n = 0

    def ekle_satir(*a, **k):
        nonlocal n
        n += 1
        satirlar.append(_satir(n, *a, **k))

    for i, c in enumerate(BRIF_ORNEKLERI, 1):
        ekle_satir(f"BRIF-{i}", "Teknokent brifi örnek cümlesi", c, "—", "Araştırma brifindeki örnek test ifadesi (yazılı biçim)")
    for marka in MARKALAR:
        for tur, sablon in EK_SABLONU.items():
            e = ekle(marka, tur)
            if not e.fark and tur != "iyelik_2c":
                continue  # yazılışa göre de doğru çıkan biçimleri tekrar dinletmeye gerek yok
            ekle_satir(f"EK-{marka}-{tur}", "Söylenişe göre ek", sablon.format(e.yazili), e.yazili, e.gerekce,
                       not_=f"yazılışa göre: {e.yazilisa_gore}" if e.fark else "")
    for saat in SAATLER:
        e = ekle(saat, "bulunma")
        ekle_satir(f"SAAT-{saat}", "Noktalı saat + ek", f"Yarın {e.yazili} sizi bekliyoruz.", e.yazili, e.gerekce)
    for il in IL_ADLARI:
        v = vurgu(il)
        e = ekle(il, "ayrilma")
        ekle_satir(f"SEZER-{il}", "Yer adı vurgusu (Sezer)", f"Aracınızı {e.yazili} getirebilirsiniz.",
                   v.gosterim, f"{v.kural}; {v.dinleme}", not_="FreyaTTS'e vurgu işareti gönderilmez; dinleyici vurgu hecesini kontrol eder")
    for i, cumle in enumerate(YANKI_ORNEKLERI, 1):
        y = analiz_et(KabulGirdisi(metin=cumle))["yanit"]
        ekle_satir(f"YANKI-{i}", "Usta Kulağı yanıtı", y["metin"], ", ".join(k["yazili"] for k in y["ek_kararlari"]) or "—",
                   f"Müşteri: {cumle}")
    return satirlar


def yaz_csv(satirlar: list[dict], yol: Path) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("w", encoding="utf-8-sig", newline="") as f:  # Excel için BOM
        w = csv.DictWriter(f, fieldnames=SUTUNLAR)
        w.writeheader()
        w.writerows(satirlar)


def sentezle(satirlar: list[dict], sunucu: str, parola: str, klasor: Path) -> tuple[int, int]:
    klasor.mkdir(parents=True, exist_ok=True)
    yetki = "Basic " + base64.b64encode(f"admin:{parola}".encode()).decode()
    basarili = hatali = 0
    for s in satirlar:
        istek = urllib.request.Request(
            sunucu.rstrip("/") + "/api/synthesize",
            data=json.dumps({"text": s["Yazılı metin"]}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": yetki},
            method="POST",
        )
        try:
            with urllib.request.urlopen(istek, timeout=120) as r:
                hedef = klasor / f"{s['QA ID']}.wav"
                hedef.write_bytes(r.read())
            s["Ses dosyası"] = hedef.relative_to(ROOT).as_posix() if hedef.is_relative_to(ROOT) else str(hedef)
            basarili += 1
        except (urllib.error.URLError, TimeoutError) as e:
            s["Not"] = (s["Not"] + f" | sentez hatası: {e}").strip(" |")
            hatali += 1
    return basarili, hatali


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cikti", default=str(ROOT / "data" / "usta_kulagi" / "dinleme_seti.csv"))
    ap.add_argument("--sentezle", action="store_true", help="Yerel sunucudan WAV üret (modeller yüklü olmalı)")
    ap.add_argument("--sunucu", default="http://127.0.0.1:8000")
    args = ap.parse_args()

    if args.sentezle and not args.sunucu.startswith(("http://127.0.0.1", "http://localhost")):
        print("Güvenlik: --sentezle yalnız yerel sunucuyla çalışır.", file=sys.stderr)
        return 2
    satirlar = satirlari_uret()
    cikti = Path(args.cikti)
    if args.sentezle:
        parola = os.environ.get("ADMIN_PASSWORD", "")
        if not parola:
            print("ADMIN_PASSWORD ortam değişkeni gerekli.", file=sys.stderr)
            return 2
        ok, hata = sentezle(satirlar, args.sunucu, parola, cikti.parent / "dinleme")
        print(f"Sentez: {ok} başarılı, {hata} hatalı")
    yaz_csv(satirlar, cikti)
    sayim: dict[str, int] = {}
    for s in satirlar:
        sayim[s["Senaryo"]] = sayim.get(s["Senaryo"], 0) + 1
    print(f"{len(satirlar)} satır → {cikti}")
    for k, v in sayim.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
