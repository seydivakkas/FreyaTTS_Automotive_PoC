// ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR · Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
// Usta Kulağı paneli: API sahte yanıtlarla; gerçek model, veritabanı veya ağ gerekmez.
import { expect, test } from "@playwright/test";

const analiz = {
  surum: "usta-kulagi/1.0",
  ariza_bildirimi: true,
  parcalar: ["Tümsekten geçerken sağ önden takırtı geliyor"],
  izler: [
    { tur: "kosul", etiket: "TUMSEK", metin: "Tümsekten", bas: 0, son: 9, aciklama: "tümsek ve bozuk yolda", cozumleme: null, guven: 0.8, parca: 0, deger: null },
    { tur: "konum", etiket: "SAG_ON", metin: "sağ önden", bas: 19, son: 28, aciklama: "sağ ön", cozumleme: null, guven: 0.8, parca: 0, deger: null },
    { tur: "yansima", etiket: "TAKIRTI", metin: "takırtı", bas: 29, son: 36, aciklama: "Kaba, boşluklu vuruntu", cozumleme: "takır + -tI (yansımadan ad yapım)", guven: 0.9, parca: 0, deger: null },
  ],
  guvenlik: { seviye: "PLANLI", nedenler: [], musteri_mesaji: "" },
  hipotezler: [
    { kod: "ON_DUZEN", sistem: "suspansiyon", baslik: "Ön düzen: rotil, z-rot, salıncak burcu, amortisör takozu", kural_puani: 0.74,
      uzmanlik: "Süspansiyon", tahmini_sure_dk: 60, kontroller: ["Ön düzen boşluk kontrolü (lift)"], ilgili_dtc: [], kanit: ["SAG_ON", "TAKIRTI", "TUMSEK"] },
  ],
  servis_sonrasi_basladi: false,
  hafiza: null,
  yanit: {
    metin: "Tümseklerden geçerken sağ ön taraftan gelen takırtıyı not aldım. Ses yalnız tümsek ve bozuk yolda mı, yoksa düz yolda da var mı?",
    soru: { amac: "onay", metin: "Ses yalnız tümsek ve bozuk yolda mı, yoksa düz yolda da var mı?" },
    parcalar: {},
    ek_kararlari: [
      { yazilis: "takırtı", okunus: "takırtı", ek_turu: "belirtme", ek: "yı", yazili: "takırtıyı", sesli: "takırtıyı", yazilisa_gore: "takırtıyı", fark: false, gerekce: "" },
    ],
  },
  yanit_ek_denetimi: [],
  yer_adlari: [],
  is_emri_taslagi: { durum: "TASLAK — servis danışmanı onayı gerekir", musteri_ifadesi: "Tümsekten geçerken sağ önden takırtı geliyor",
    on_kontrol_listesi: ["Ön düzen boşluk kontrolü (lift)"], tahmini_sure_dk: 60, uzmanlik: "Süspansiyon", tekrar_ariza_incelemesi: false },
  uyari: "Kural tabanlı ön sınıflama: usta muayenesinin yerini tutmaz.",
};

for (const width of [390, 1440]) {
  test(`Usta Kulağı kabul masası ve Türkçe laboratuvarı ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.route("**/api/**", async (route) => {
      const url = new URL(route.request().url());
      const p = url.pathname;
      if (p === "/api/servis-kabul/durum") {
        await route.fulfill({ json: { enabled: true, surum: "usta-kulagi/1.0", max_soru: 2, uyari: analiz.uyari,
          ek_turleri: [{ kod: "bulunma", ad: "bulunma (-DA)" }, { kod: "ilgi", ad: "ilgi (-(n)In)" }] } });
      } else if (p === "/api/servis-kabul/ornekler") {
        await route.fulfill({ json: { ornekler: [{ baslik: "Tümsekte takırtı", metin: analiz.parcalar[0] }] } });
      } else if (p === "/api/servis-kabul/analiz") {
        await route.fulfill({ json: analiz });
      } else if (p === "/api/synthesize") {
        expect(route.request().postDataJSON()).toEqual({ text: analiz.yanit.metin });
        await route.fulfill({ status: 503, json: { detail: "Ses motoru hazır değil" } });
      } else if (p === "/api/servis-kabul/ek") {
        await route.fulfill({ json: { yazilis: "Peugeot", okunus: "pejo", ek_turu: "bulunma", ek: "da", yazili: "Peugeot'da",
          sesli: "pejoda", yazilisa_gore: "Peugeot'ta", fark: true, gerekce: "Okunuş “pejo”" } });
      } else if (p === "/api/servis-kabul/ek-denetle") {
        await route.fulfill({ json: { sorunlar: [{ yazilan: "15.00’da", oneri: "15.00’te", gerekce: "" }], duzeltilmis: "Yarın 15.00’te" } });
      } else if (p === "/api/servis-kabul/sezer") {
        await route.fulfill({ json: { vurgu: { ad: "Kayseri", heceler: ["kay", "se", "ri"], agirliklar: ["ağır", "hafif", "hafif"], vurgu: 0,
          gosterim: "KAY-se-ri", kaynak: "literatür", kural: "Sondan üçüncü ağır + sondan ikinci hafif", dinleme: "literatür örneği" } } });
      } else if (p === "/api/servis-kabul/sezer/iller") {
        await route.fulfill({ json: { iller: [] } });
      } else {
        await route.fulfill({ json: p === "/api/readiness" ? {} : [] });
      }
    });
    await page.goto(process.env.SUPERVISOR_UI_URL ?? "http://127.0.0.1:8000");
    await page.getByLabel("Yönetici parolası").fill("isolated-test");
    await page.getByRole("button", { name: "Panele giriş" }).click();
    await page.getByRole("menuitem", { name: /Usta Kulağı/ }).first().click();
    await expect(page.getByRole("heading", { name: "Müşterinin anlattığı sesi ustanın diline çevirir" })).toBeVisible();

    await page.getByRole("button", { name: "Tümsekte takırtı" }).click();
    await page.getByRole("button", { name: "Dinle ve çözümle" }).click();
    await expect(page.locator(".uk-hl-yansima")).toContainText("takırtı");
    await expect(page.locator(".uk-reply").first()).toContainText("takırtıyı not aldım");
    await expect(page.getByText("Leyla’nın son sorusu")).toBeVisible();
    await page.getByRole("button", { name: "Leyla’nın sesini hazırla" }).click();
    await expect(page.getByRole("alert")).toContainText("Ses motoru hazır değil");
    await expect(page.getByText("Planlı servis")).toBeVisible();
    await expect(page.getByText("TASLAK — servis danışmanı onayı gerekir")).toBeVisible();
    await expect(page.getByRole("button", { name: "Hafızaya kaydet" })).toBeDisabled();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();

    await page.getByRole("tab", { name: "Türkçe Laboratuvarı" }).click();
    await expect(page.locator(".uk-ek-result")).toContainText("Peugeot'da");
    await expect(page.locator(".uk-ek-result .yanlis")).toContainText("Peugeot'ta");
    await expect(page.locator(".uk-issues")).toContainText("15.00’te");
    await expect(page.locator(".uk-hece.vurgulu")).toContainText("KAY");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  });
}
