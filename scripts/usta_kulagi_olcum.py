# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Usta Kulağı kabul analizinin CPU süresi (p50/p95/p99, örnek sayısı, hata sayısı).

Ölçülen: ``analiz_et`` (yansıma + bağlam + güvenlik + ön sınıflama + ek + Sezer
+ yanıt planı), hafızasız. LLM, STT ve TTS **dahil değildir**; bu değer ilk ses
süresi (TTFA) değildir ve aşama değerleriyle toplanarak uçtan uca gecikme
üretilmez. Sonuç ortam bilgisiyle ``data/usta_kulagi/analiz-gecikme.json``
dosyasına yazılır; başka makinede tekrar ölçülmelidir.

    .venv\\Scripts\\python -m scripts.usta_kulagi_olcum --tekrar 200
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_gecici = tempfile.TemporaryDirectory(prefix="freya-uk-olcum-", ignore_cleanup_errors=True)
os.environ.setdefault("DATABASE_URL", "sqlite:///" + (Path(_gecici.name) / "x.db").as_posix())
os.environ.setdefault("AUTO_LOAD_MODELS", "0")

from backend.servis_kabul.motor import KabulGirdisi, analiz_et  # noqa: E402
from scripts.usta_kulagi_dinleme_seti import YANKI_ORNEKLERI  # noqa: E402


def yuzdelik(sirali: list[float], p: float) -> float:
    if not sirali:
        return float("nan")
    k = (len(sirali) - 1) * p
    a, b = int(k), min(int(k) + 1, len(sirali) - 1)
    return sirali[a] + (sirali[b] - sirali[a]) * (k - a)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tekrar", type=int, default=200)
    ap.add_argument("--isinma", type=int, default=20)
    ap.add_argument("--cikti", default=str(ROOT / "data" / "usta_kulagi" / "analiz-gecikme.json"))
    args = ap.parse_args()

    for c in YANKI_ORNEKLERI[: args.isinma]:
        analiz_et(KabulGirdisi(metin=c))
    sureler: list[float] = []
    hata = 0
    for _ in range(args.tekrar):
        for c in YANKI_ORNEKLERI:
            t0 = time.perf_counter_ns()
            try:
                analiz_et(KabulGirdisi(metin=c))
            except Exception:
                hata += 1
                continue
            sureler.append((time.perf_counter_ns() - t0) / 1e6)
    s = sorted(sureler)
    sonuc = {
        "olcum": "servis_kabul.analiz_et (CPU, hafızasız; LLM/STT/TTS dahil değil)",
        "birim": "ms",
        "ornek_sayisi": len(s),
        "hata_sayisi": hata,
        "p50": round(yuzdelik(s, 0.50), 3),
        "p95": round(yuzdelik(s, 0.95), 3),
        "p99": round(yuzdelik(s, 0.99), 3),
        "ortalama": round(statistics.fmean(s), 3) if s else None,
        "cumle_sayisi": len(YANKI_ORNEKLERI),
        "ortam": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "islemci": platform.processor() or platform.machine(),
            "cpu_sayisi": os.cpu_count(),
        },
        "zaman": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "not": "TTFA değildir; uçtan uca gecikmeye eklenerek raporlanmaz. Hedef makinede yeniden ölçülmelidir.",
    }
    yol = Path(args.cikti)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: sonuc[k] for k in ("ornek_sayisi", "hata_sayisi", "p50", "p95", "p99")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
