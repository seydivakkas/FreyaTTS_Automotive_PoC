# =====================================================================
# ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
# Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
# =====================================================================
"""Freya Usta Kulağı — Türkçe sesli servis kabul katmanı.

Müşterinin telefonda kendi kelimeleriyle anlattığı arızayı ("fren yapınca
gıcır gıcır ediyor", "tümsekte sağ önden takırtı geliyor") servis
danışmanının okuyabileceği yapılandırılmış bir iş emri taslağına çevirir.

Katmanlar:

* ``yansima``  — Türkçe yansıma sözcükleri (tıkırtı, gıcırtı, uğultu…) ve
  ikilemeler için biçimbilimsel çözümleme; bilinmeyen sesler için ses
  sembolizmi tahmini.
* ``baglam``   — ``-ken``, ``-(y)IncA``, ``-DIğIndA`` gibi zarf-fiil ekleriyle
  kurulan koşullar, konum (ayrılma hâli), başlangıç ve sıklık.
* ``guvenlik`` — "aracı kullanmayın" düzeyindeki kırmızı bayraklar.
* ``teshis``   — kural tabanlı ön sınıflama (olasılık değil, kural puanı).
* ``ek``       — yazılışa değil söylenişe göre Türkçe ek uyumu
  (Peugeot'da, Renault'nun, BMW'ye, 3008'iniz).
* ``sezer``    — yer adları için algoritmik Sezer vurgusu (dinleme QA
  meta verisi; FreyaTTS'e vurgu işareti gönderilmez).
* ``hafiza``   — kaynaklı, rızaya bağlı, unutulabilir Araç Hafızası ve
  tekrar arıza (comeback) tespiti.
* ``yanit``    — Leyla'nın kısa, tek soruluk yanıtı.
* ``motor``    — hepsini birleştiren giriş noktası.

Bu katman tanı koymaz; usta muayenesinin yerini tutmaz. Çıktılar
"taslak" olarak etiketlenir ve iş etkisi (kayıt, randevu) yalnızca açık
operatör onayıyla oluşur.
"""

SURUM = "usta-kulagi/1.0"
