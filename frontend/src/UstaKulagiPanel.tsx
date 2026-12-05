/*
 * ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
 * Telif Hakkı (c) 2026 Seydi Eryılmaz (@seydivakkas)
 *
 * Usta Kulağı — Türkçe sesli servis kabul masası.
 * Müşterinin kendi kelimeleriyle anlattığı arızayı (yansıma, koşul, konum)
 * servis danışmanının okuyacağı iş emri taslağına çevirir. Tanı koymaz.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import "./usta-kulagi.css";
import { errorMessage } from "./ui";
import type { Props } from "./api";

type Iz = {
  tur: string;
  etiket: string;
  metin: string;
  bas: number;
  son: number;
  aciklama: string;
  cozumleme: string | null;
  guven: number;
  parca: number;
  deger: string | null;
};
type Hipotez = {
  kod: string;
  sistem: string;
  baslik: string;
  kural_puani: number;
  uzmanlik: string;
  tahmini_sure_dk: number;
  kontroller: string[];
  ilgili_dtc: { kod: string; aciklama: string }[];
  kanit: string[];
};
type EkKarari = {
  yazilis: string;
  okunus: string;
  ek_turu: string;
  ek: string;
  yazili: string;
  sesli: string;
  yazilisa_gore: string;
  fark: boolean;
  gerekce: string;
};
type HafizaOgesi = { tur: string; sistem: string; ozet: string; kaynak: string; tarih: string | null; km: number | null };
type Analiz = {
  surum: string;
  ariza_bildirimi: boolean;
  parcalar: string[];
  izler: Iz[];
  guvenlik: { seviye: "PLANLI" | "BUGUN" | "ACIL"; nedenler: string[]; musteri_mesaji: string };
  hipotezler: Hipotez[];
  servis_sonrasi_basladi: boolean;
  hafiza: null | {
    plaka_anahtar: string;
    kimlik_dogrulandi: boolean;
    ogeler: HafizaOgesi[];
    tekrar_ariza: { sistem: string; onarim: string; tarih: string | null; gun_once: number | null; danisman_notu: string }[];
    llm_baglami: string[];
  };
  yanit: {
    metin: string;
    soru: { amac: string; metin: string } | null;
    parcalar: Record<string, string>;
    ek_kararlari: EkKarari[];
    plan?: {
      segments: { parca: string; text: string; kind: string; interruptible: boolean; focus: string[]; prozodi: { niyet: string; stil?: string; hiz?: number; f0?: number } }[];
      turn_context: { expected_slot: string; freya_utterance_kind: string };
      llm_cagrisi: number;
    };
  };
  yanit_ek_denetimi: unknown[];
  yer_adlari: { ad: string; yuzey: string; gosterim: string; kural: string; dinleme: string }[];
  is_emri_taslagi: Record<string, unknown> & {
    on_kontrol_listesi: string[];
    tahmini_sure_dk: number | null;
    uzmanlik: string | null;
    tekrar_ariza_incelemesi: boolean;
  };
  uyari: string;
};
type Durum = { enabled: boolean; surum: string; max_soru: number; uyari: string; ek_turleri: { kod: string; ad: string }[] };
type Ornek = { baslik: string; metin: string; plaka?: string };
type Vurgu = { ad: string; heceler: string[]; agirliklar: string[]; vurgu: number; gosterim: string; kaynak: string; kural: string; dinleme: string };
type Tur = { kim: "musteri" | "leyla"; metin: string; not?: string };

const TUR_ADI: Record<string, string> = {
  yansima: "ses imzası",
  belirti: "belirti",
  lamba: "ikaz lambası",
  kosul: "koşul",
  konum: "konum",
  baslangic: "başlangıç",
  siklik: "sıklık",
  yer: "yer adı",
};
const SES_ADI: Record<string, string> = {
  GICIRTI: "gıcırtı",
  SURTUNME: "metal sürtünmesi",
  TIKIRTI: "tıkırtı",
  TAKIRTI: "takırtı",
  KUTURTU: "kütürtü",
  CITIRTI: "çıtırtı",
  CATIRTI: "çatırtı",
  CIZIRTI: "cızırtı",
  UGULTU: "uğultu",
  ISLIK: "ıslık",
  HISIRTI: "hışırtı",
  HIRILTI: "hırıltı",
  VIZILTI: "vızıltı",
  TINGIRTI: "tangırtı",
  PATLAMA: "patlama",
  GUMBURTU: "gümbürtü",
  KAYNAMA: "kaynama",
  BELIRSIZ_SES: "tarif edilmemiş ses",
};
const KAYNAK_ADI: Record<string, string> = {
  literatür: "literatür örneği",
  sezer_kurali: "Sezer kuralı (dinleme doğrulaması bekliyor)",
  bileşik_aday: "bileşik ad — aday (dinleme gerekir)",
  istisna: "sözlük istisnası",
  tek_hece: "tek hece",
};
const SEVIYE: Record<string, { ad: string; sinif: string }> = {
  PLANLI: { ad: "Planlı servis", sinif: "green" },
  BUGUN: { ad: "Bugün / en kısa sürede", sinif: "yellow" },
  ACIL: { ad: "ACİL — aracı kullanmayın", sinif: "red" },
};
const SLOT_ADI: Record<string, string> = {
  yes_no: "evet / hayır",
  free_text: "serbest anlatım",
  plate: "plaka rakamları",
  customer_name: "ad soyad",
  vehicle_make_model: "marka model",
  none: "yanıt beklenmiyor",
};
const TUR_ROZET: Record<string, string> = { info: "bilgi", question: "soru", safety: "güvenlik", confirmation: "teyit" };
const AMAC_ADI: Record<string, string> = {
  ses_niteligi: "sesin niteliği",
  ayirt_edici: "iki adayı ayırma",
  kosul: "koşul",
  konum: "konum",
  onay: "önde gelen adayı doğrulama",
  baslangic: "başlangıç",
  hafiza: "kayda dayalı soru",
  dogrulama: "kimlik doğrulama (ADR-F3-01)",
};

function Vurgulu({ metin, izler }: { metin: string; izler: Iz[] }) {
  const sirali = [...izler].sort((a, b) => a.bas - b.bas || b.son - b.bas - (a.son - a.bas));
  const parcalar: ReactNode[] = [];
  let i = 0;
  for (const iz of sirali) {
    if (iz.bas < i) continue;
    if (iz.bas > i) parcalar.push(<span key={`t${i}`}>{metin.slice(i, iz.bas)}</span>);
    parcalar.push(
      <mark
        key={`m${iz.bas}`}
        className={`uk-hl uk-hl-${iz.tur}`}
        title={[TUR_ADI[iz.tur] ?? iz.tur, iz.aciklama, iz.cozumleme].filter(Boolean).join(" · ")}
      >
        {metin.slice(iz.bas, iz.son)}
        <sup>{iz.tur === "yansima" ? "ses" : TUR_ADI[iz.tur] ?? iz.tur}</sup>
      </mark>,
    );
    i = iz.son;
  }
  if (i < metin.length) parcalar.push(<span key="son">{metin.slice(i)}</span>);
  return <p className="uk-transcript">{parcalar}</p>;
}

function Hece({ v }: { v: Vurgu }) {
  return (
    <div className="uk-heceler" aria-label={`Vurgu: ${v.gosterim}`}>
      {v.heceler.map((h, i) => (
        <div key={i} className={`uk-hece ${i === v.vurgu ? "vurgulu" : ""} ${v.agirliklar[i] === "ağır" ? "agir" : "hafif"}`}>
          <b>{i === v.vurgu ? h.toLocaleUpperCase("tr-TR") : h}</b>
          <small>{v.agirliklar[i]}</small>
        </div>
      ))}
    </div>
  );
}

export function UstaKulagiPanel({ api, rawApi }: Props) {
  const [durum, setDurum] = useState<Durum | null>(null);
  const [ornekler, setOrnekler] = useState<Ornek[]>([]);
  const [gorunum, setGorunum] = useState<"kabul" | "lab">("kabul");
  const [hata, setHata] = useState("");
  const [bilgi, setBilgi] = useState("");
  const [yukleniyor, setYukleniyor] = useState(false);
  const istekSuruyor = useRef(false);
  const sesSurumu = useRef(0);
  const [ses, setSes] = useState<{ durum: "bos" | "hazirlaniyor" | "hazir" | "hata"; url?: string; hata?: string }>({ durum: "bos" });

  useEffect(() => {
    const url = ses.url;
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [ses.url]);

  useEffect(() => () => { sesSurumu.current += 1; }, []);

  function sesiTemizle() {
    sesSurumu.current += 1;
    setSes({ durum: "bos" });
  }

  async function leylaSesiHazirla(metin: string) {
    const surum = ++sesSurumu.current;
    setSes({ durum: "hazirlaniyor" });
    try {
      const r = await rawApi("synthesize", "POST", { text: metin });
      const wav = await r.blob();
      if (surum !== sesSurumu.current) return;
      if (wav.size === 0 || !wav.type.startsWith("audio/")) throw Error("Oynatılabilir ses alınamadı.");
      setSes({ durum: "hazir", url: URL.createObjectURL(wav) });
    } catch (e) {
      if (surum === sesSurumu.current) setSes({ durum: "hata", hata: errorMessage(e) });
    }
  }

  // Kabul masası
  const [metin, setMetin] = useState("");
  const [plaka, setPlaka] = useState("");
  const [km, setKm] = useState("");
  const [gecmis, setGecmis] = useState<string[]>([]);
  const [sorulanlar, setSorulanlar] = useState<string[]>([]);
  const [dogrulamaYaniti, setDogrulamaYaniti] = useState<string | null>(null);
  const [akis, setAkis] = useState<Tur[]>([]);
  const [sonuc, setSonuc] = useState<Analiz | null>(null);
  const [riza, setRiza] = useState(false);

  // Türkçe laboratuvarı
  const [ekYazilis, setEkYazilis] = useState("Peugeot");
  const [ekTuru, setEkTuru] = useState("bulunma");
  const [ekSonuc, setEkSonuc] = useState<EkKarari | null>(null);
  const [denetimMetni, setDenetimMetni] = useState("Yarın 15.00’da Ford’nın bakımı var; BMW’a da bakalım.");
  const [denetim, setDenetim] = useState<{ sorunlar: { yazilan: string; oneri: string; gerekce: string }[]; duzeltilmis: string } | null>(null);
  const [yer, setYer] = useState("Kayseri'den");
  const [vurgu, setVurgu] = useState<Vurgu | null>(null);
  const [iller, setIller] = useState<Vurgu[]>([]);
  const [ilFiltre, setIlFiltre] = useState("");

  async function calis(fn: () => Promise<void>) {
    if (istekSuruyor.current) return;
    istekSuruyor.current = true;
    setHata("");
    setBilgi("");
    setYukleniyor(true);
    try {
      await fn();
    } catch (e) {
      setHata(errorMessage(e));
    } finally {
      istekSuruyor.current = false;
      setYukleniyor(false);
    }
  }

  useEffect(() => {
    calis(async () => {
      const [d, o] = await Promise.all([api("servis-kabul/durum"), api("servis-kabul/ornekler")]);
      setDurum(d);
      setOrnekler(o.ornekler ?? []);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const bekleyenSoru = sonuc?.yanit.soru?.amac ?? null;

  function sifirla() {
    if (istekSuruyor.current) return;
    sesiTemizle();
    setHata("");
    setBilgi("");
    setPlaka("");
    setKm("");
    setGecmis([]);
    setSorulanlar([]);
    setDogrulamaYaniti(null);
    setAkis([]);
    setSonuc(null);
    setRiza(false);
    setMetin("");
  }

  async function dinle(girdi?: string, yeniPlaka?: string) {
    const soz = (girdi ?? metin).trim();
    if (!soz || !durum?.enabled || istekSuruyor.current) return;
    const dogrulamaTuru = bekleyenSoru === "dogrulama" && girdi === undefined;
    const yeniGecmis = dogrulamaTuru ? gecmis : [...gecmis, soz];
    const yeniDogrulama = dogrulamaTuru ? soz : dogrulamaYaniti;
    const p = (yeniPlaka ?? plaka).trim();
    await calis(async () => {
      const r: Analiz = await api("servis-kabul/analiz", "POST", {
        metin: yeniGecmis[yeniGecmis.length - 1],
        gecmis: yeniGecmis.slice(0, -1),
        plaka: p || null,
        dogrulama_yaniti: yeniDogrulama,
        km: km ? Number(km) : null,
        sorulanlar,
      });
      sesiTemizle();
      setRiza(false);
      setSonuc(r);
      setGecmis(yeniGecmis);
      setDogrulamaYaniti(yeniDogrulama);
      if (r.yanit.soru) setSorulanlar((s) => (s.includes(r.yanit.soru!.amac) ? s : [...s, r.yanit.soru!.amac]));
      setAkis((a) => [
        ...a,
        { kim: "musteri", metin: dogrulamaTuru ? "Doğrulama yanıtı alındı." : soz, not: undefined },
        { kim: "leyla", metin: r.yanit.metin, not: r.yanit.soru ? `soru: ${AMAC_ADI[r.yanit.soru.amac] ?? r.yanit.soru.amac}` : "kapanış" },
      ]);
      setMetin("");
    });
  }

  async function ornekSec(o: Ornek) {
    if (istekSuruyor.current) return;
    sifirla();
    setPlaka(o.plaka ?? "");
    setMetin(o.metin);
  }

  async function hafizayaKaydet() {
    if (!sonuc || !plaka.trim()) return;
    const ozet = (sonuc.is_emri_taslagi.musteri_ifadesi as string).slice(0, 500);
    const anahtar = `uk-${plaka.replace(/\W/g, "")}-${Array.from(ozet).reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7)}`;
    await calis(async () => {
      const r = await api("servis-kabul/hafiza", "POST", {
        plaka,
        tur: "sikayet",
        ozet,
        kaynak: "musteri_beyani",
        sistem: sonuc.hipotezler[0]?.sistem ?? "",
        km: km ? Number(km) : null,
        idempotency_key: anahtar,
        riza,
      });
      setBilgi(r.yeni ? "Şikâyet Araç Hafızasına kaydedildi (kaynak: müşteri beyanı)." : "Bu kayıt zaten vardı; tekrar yazılmadı.");
      await dinle(gecmis[gecmis.length - 1] ?? metin, plaka);
    });
  }

  async function unut() {
    if (!plaka.trim()) return;
    if (!window.confirm(`${plaka} için Usta Kulağı hafızası silinsin mi? (CRM kayıtları etkilenmez)`)) return;
    await calis(async () => {
      const r = await api(`servis-kabul/hafiza/${encodeURIComponent(plaka)}`, "DELETE");
      setBilgi(`${r.silinen} kayıt silindi. ${r.not}`);
    });
  }

  async function ekHesapla(y = ekYazilis, t = ekTuru) {
    await calis(async () => setEkSonuc(await api("servis-kabul/ek", "POST", { yazilis: y, ek_turu: t })));
  }
  async function denetle() {
    await calis(async () => setDenetim(await api("servis-kabul/ek-denetle", "POST", { metin: denetimMetni })));
  }
  async function sezerBul(ad = yer) {
    await calis(async () => setVurgu((await api(`servis-kabul/sezer?ad=${encodeURIComponent(ad)}`)).vurgu));
  }
  useEffect(() => {
    if (gorunum !== "lab" || iller.length) return;
    ekHesapla();
    denetle();
    sezerBul();
    calis(async () => setIller((await api("servis-kabul/sezer/iller")).iller));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gorunum]);

  const sonParcaIzleri = useMemo(() => {
    if (!sonuc) return [];
    const son = sonuc.parcalar.length - 1;
    return sonuc.izler.filter((i) => i.parca === son);
  }, [sonuc]);
  const izGruplari = useMemo(() => {
    const g: Record<string, Iz[]> = {};
    for (const iz of sonuc?.izler ?? []) {
      if (iz.tur === "yansima") continue;
      const liste = (g[iz.tur] ??= []);
      if (!liste.some((x) => x.etiket === iz.etiket)) liste.push(iz);
    }
    return g;
  }, [sonuc]);

  const filtreliIller = iller.filter((v) => v.ad.toLocaleLowerCase("tr-TR").includes(ilFiltre.toLocaleLowerCase("tr-TR")));

  return (
    <div className="uk">
      <header className="uk-hero">
        <div>
          <span className="uk-badge">👂 Usta Kulağı</span>
          <h2>Müşterinin anlattığı sesi ustanın diline çevirir</h2>
          <p className="muted">
            “Fren yapınca gıcır gıcır ediyor” → ses imzası, koşul, konum, güvenlik seviyesi ve lift öncesi kontrol listesi. Leyla
            müşterinin kelimesini kullanır, tek soru sorar, kayıtları ancak kimlik doğrulandıktan sonra hatırlatır.
          </p>
        </div>
        <div className="uk-hero-pills">
          <span className={`pill ${durum?.enabled ? "green" : "yellow"}`}>{durum?.enabled ? "Bayrak açık" : "Bayrak kapalı"}</span>
          <span className="pill">{durum?.surum ?? "—"}</span>
          <span className="pill yellow" title="Sınıflandırma doğruluğu henüz usta bulgularıyla ölçülmedi">
            Doğruluk: ölçüm bekleniyor
          </span>
        </div>
      </header>

      {durum && !durum.enabled && (
        <div className="alert-box">
          Kabul masası kapalı: <code>.env</code> içinde <code>SERVIS_KABUL_ENABLED=true</code> yapıp sunucuyu yeniden başlatın (önce{" "}
          <code>alembic upgrade head</code>). Türkçe Laboratuvarı bayraktan bağımsız çalışır.
        </div>
      )}
      {hata && <div className="alert-box error" role="alert">{hata}</div>}
      {bilgi && <div className="alert-box success" role="status">{bilgi}</div>}

      <div className="pill-switcher uk-switch" role="tablist">
        <button role="tab" aria-selected={gorunum === "kabul"} className={`pill-btn ${gorunum === "kabul" ? "active" : ""}`} onClick={() => setGorunum("kabul")}>
          Kabul Masası
        </button>
        <button role="tab" aria-selected={gorunum === "lab"} className={`pill-btn ${gorunum === "lab" ? "active" : ""}`} onClick={() => setGorunum("lab")}>
          Türkçe Laboratuvarı
        </button>
      </div>

      {gorunum === "kabul" && (
        <div className="uk-grid">
          <section className="card uk-col" aria-busy={yukleniyor}>
            <h3>Görüşme provası</h3>
            {sonuc?.yanit.soru && <div className="uk-next" role="status">
              <strong>Leyla’nın son sorusu</strong>
              <span>{sonuc.yanit.soru.metin}</span>
            </div>}
            <div className="uk-chips" aria-label="Örnek cümleler (sentetik)">
              {ornekler.map((o) => (
                <button key={o.baslik} className="secondary uk-chip" disabled={yukleniyor} onClick={() => ornekSec(o)} title={o.metin}>
                  {o.baslik}
                </button>
              ))}
            </div>
            <div className="uk-thread" aria-live="polite">
              {akis.length === 0 && <p className="muted">Bir örnek seçin veya müşterinin cümlesini yazın. Örnekler sentetiktir.</p>}
              {akis.map((t, i) => (
                <div key={i} className={`uk-bubble ${t.kim}`}>
                  <span className="uk-who">{t.kim === "musteri" ? "Müşteri" : "Leyla"}</span>
                  <p>{t.metin}</p>
                  {t.not && <small>{t.not}</small>}
                </div>
              ))}
            </div>
            <label className="uk-label">
              {bekleyenSoru === "dogrulama" ? "Plakanın son haneleri (sözlü yazılabilir: “sıfır altmış bir”)" : "Müşterinin cümlesi"}
              <textarea
                rows={3}
                maxLength={bekleyenSoru === "dogrulama" ? 120 : 2000}
                disabled={yukleniyor}
                value={metin}
                onChange={(e) => setMetin(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) dinle();
                }}
                placeholder="Örn. Tümsekten geçerken sağ önden takırtı geliyor"
              />
            </label>
            <div className="uk-row">
              <label className="uk-label">
                Plaka
                <input value={plaka} disabled={yukleniyor || akis.length > 0} onChange={(e) => setPlaka(e.target.value)} placeholder="61 TS 061" />
              </label>
              <label className="uk-label">
                Km
                <input value={km} disabled={yukleniyor || akis.length > 0} inputMode="numeric" onChange={(e) => setKm(e.target.value.replace(/\D/g, ""))} placeholder="—" />
              </label>
            </div>
            <div className="uk-row">
              <button className="primary" disabled={yukleniyor || !durum?.enabled || !metin.trim()} onClick={() => dinle()}>
                {yukleniyor ? "İşleniyor…" : akis.length ? "Yanıtı çözümle" : "Dinle ve çözümle"}
              </button>
              <button className="secondary" disabled={yukleniyor} onClick={sifirla}>
                Yeni kabul
              </button>
            </div>
            <p className="muted uk-small">{durum?.uyari}</p>
          </section>

          <section className="card uk-col">
            <h3>Ustanın dili</h3>
            {!sonuc && <p className="muted">Çözümleme burada görünecek.</p>}
            {sonuc && (
              <>
                <Vurgulu metin={sonuc.parcalar[sonuc.parcalar.length - 1] ?? ""} izler={sonParcaIzleri} />
                <div className={`uk-safety ${SEVIYE[sonuc.guvenlik.seviye].sinif}`}>
                  <b>{SEVIYE[sonuc.guvenlik.seviye].ad}</b>
                  {sonuc.guvenlik.nedenler.map((n) => (
                    <span key={n}>{n}</span>
                  ))}
                </div>
                {sonuc.izler.filter((i) => i.tur === "yansima").length > 0 && (
                  <div className="uk-block">
                    <h4>Ses imzası</h4>
                    {sonuc.izler
                      .filter((i) => i.tur === "yansima")
                      .map((i) => (
                        <div key={`${i.parca}-${i.bas}`} className="uk-sig">
                          <div className="uk-sig-head">
                            <b>“{i.metin}”</b>
                            <span className="pill blue">{SES_ADI[i.etiket] ?? i.etiket}</span>
                            <span className="uk-conf" title="Kural güveni">
                              {Math.round(i.guven * 100)}%
                            </span>
                          </div>
                          <small>{i.aciklama}</small>
                          {i.cozumleme && <code className="uk-morph">{i.cozumleme}</code>}
                        </div>
                      ))}
                  </div>
                )}
                <div className="uk-block uk-tags">
                  {Object.entries(izGruplari).map(([tur, liste]) => (
                    <div key={tur}>
                      <h4>{TUR_ADI[tur] ?? tur}</h4>
                      {liste.map((i) => (
                        <span key={`${tur}-${i.parca}-${i.bas}`} className={`uk-tag uk-hl-${tur}`} title={i.aciklama}>
                          {i.aciklama || i.etiket}
                          {i.deger ? ` · ${i.deger}` : ""}
                        </span>
                      ))}
                    </div>
                  ))}
                </div>
                <div className="uk-block">
                  <h4>Lift öncesi adaylar</h4>
                  {sonuc.hipotezler.length === 0 && <p className="muted">Yeterli belirti yok; Leyla netleştirme sorusu soracak.</p>}
                  {sonuc.hipotezler.map((h, idx) => (
                    <div key={h.kod} className={`uk-hyp ${idx === 0 ? "lead" : ""}`}>
                      <div className="uk-hyp-head">
                        <b>{h.baslik}</b>
                        <span className="muted">
                          {h.uzmanlik} · ~{h.tahmini_sure_dk} dk
                        </span>
                      </div>
                      <div className="uk-bar" title="Kural puanı — olasılık değildir">
                        <i style={{ width: `${Math.round(h.kural_puani * 100)}%` }} />
                        <span>{h.kural_puani.toFixed(2)}</span>
                      </div>
                      <ul>
                        {h.kontroller.map((k) => (
                          <li key={k}>{k}</li>
                        ))}
                      </ul>
                      {h.ilgili_dtc.length > 0 && (
                        <div className="uk-dtc">
                          {h.ilgili_dtc.map((d) => (
                            <span key={d.kod} className="pill" title={d.aciklama}>
                              {d.kod}
                            </span>
                          ))}
                        </div>
                      )}
                      <small className="muted">kanıt: {h.kanit.map((k) => SES_ADI[k] ?? k.toLocaleLowerCase("tr-TR").replace(/_/g, " ")).join(", ")}</small>
                    </div>
                  ))}
                </div>
              </>
            )}
          </section>

          <section className="card uk-col">
            <h3>Leyla ne diyecek?</h3>
            {!sonuc && <p className="muted">Yanıt ve ek kararları burada.</p>}
            {sonuc && (
              <>
                <blockquote className="uk-reply">{sonuc.yanit.metin}</blockquote>
                {sonuc.yanit.metin && <div className="uk-block uk-listen">
                  <button type="button" className="secondary" disabled={yukleniyor || ses.durum === "hazirlaniyor"}
                    onClick={() => void leylaSesiHazirla(sonuc.yanit.metin)}>
                    {ses.durum === "hazirlaniyor" ? "Leyla’nın sesi hazırlanıyor…" : "Leyla’nın sesini hazırla"}
                  </button>
                  {ses.url && <audio controls src={ses.url} aria-label="Leyla ses önizlemesi" />}
                  {ses.hata && <p role="alert">{ses.hata}</p>}
                  <small className="muted">Yerel FreyaTTS önizlemesi. Konuşma planındaki bölüm ayarları bu önizlemeye uygulanmaz.</small>
                </div>}
                {sonuc.yanit.soru && (
                  <span className="pill blue">Soru amacı: {AMAC_ADI[sonuc.yanit.soru.amac] ?? sonuc.yanit.soru.amac}</span>
                )}
                {sonuc.yanit.plan && (
                  <div className="uk-block">
                    <h4>Konuşma planı (F4'e öneri)</h4>
                    <ol className="uk-plan">
                      {sonuc.yanit.plan.segments.map((sg, i) => (
                        <li key={i} className={`uk-seg ${sg.kind}`}>
                          <span className={`pill ${sg.kind === "safety" ? "red" : sg.kind === "question" ? "blue" : ""}`}>{TUR_ROZET[sg.kind] ?? sg.kind}</span>
                          <span className="uk-seg-text">{sg.text}</span>
                          <small title="F4-C intent_prosody tablosundan; uygulayan F4-C">
                            {sg.prozodi.stil ?? sg.prozodi.niyet}
                            {sg.prozodi.hiz && sg.prozodi.hiz !== 1 ? ` · hız ×${sg.prozodi.hiz}` : ""}
                            {sg.interruptible ? "" : " · 🔒 kesilemez"}
                          </small>
                        </li>
                      ))}
                    </ol>
                    <small className="muted">
                      Beklenen yanıt: <b>{SLOT_ADI[sonuc.yanit.plan.turn_context.expected_slot] ?? sonuc.yanit.plan.turn_context.expected_slot}</b> · LLM
                      çağrısı: {sonuc.yanit.plan.llm_cagrisi}
                    </small>
                  </div>
                )}
                {sonuc.yanit.ek_kararlari.length > 0 && (
                  <table className="uk-ek-table">
                    <thead>
                      <tr>
                        <th>Yazılış</th>
                        <th>Okunuş</th>
                        <th>Seçilen</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sonuc.yanit.ek_kararlari.map((e, i) => (
                        <tr key={i} title={e.gerekce}>
                          <td>{e.yazilis}</td>
                          <td>{e.okunus}</td>
                          <td>
                            <b>{e.yazili}</b>
                            {e.fark && <s className="uk-naif">{e.yazilisa_gore}</s>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                {sonuc.yer_adlari.length > 0 && (
                  <div className="uk-block">
                    <h4>Yer adları (Sezer vurgusu — dinleme QA'sı)</h4>
                    {sonuc.yer_adlari.map((y, i) => (
                      <span key={i} className="pill" title={`${y.kural} · ${y.dinleme}`}>
                        {y.yuzey} → {y.gosterim}
                      </span>
                    ))}
                  </div>
                )}

                <h3 className="uk-sep">Araç Hafızası</h3>
                {!sonuc.hafiza && <p className="muted">Plaka girilirse CRM bakım geçmişi ve Usta Kulağı kayıtları burada görünür.</p>}
                {sonuc.hafiza && (
                  <>
                    <span className={`pill ${sonuc.hafiza.kimlik_dogrulandi ? "green" : "yellow"}`}>
                      {sonuc.hafiza.kimlik_dogrulandi ? "Kimlik doğrulandı — Leyla kayda değinebilir" : "Kimlik doğrulanmadı — Leyla kayıt ayrıntısı söylemez"}
                    </span>
                    {sonuc.hafiza.tekrar_ariza.map((t, i) => (
                      <div key={i} className="uk-comeback">
                        <b>Tekrar arıza şüphesi</b>
                        <span>{t.danisman_notu}</span>
                      </div>
                    ))}
                    <ol className="uk-timeline">
                      {sonuc.hafiza.ogeler.length === 0 && <li className="muted">Kayıt yok.</li>}
                      {sonuc.hafiza.ogeler.map((o, i) => (
                        <li key={i}>
                          <time>{o.tarih?.slice(0, 10) ?? "—"}</time>
                          <span>{o.ozet}</span>
                          <small>
                            {o.tur} · {o.sistem || "genel"} · kaynak: {o.kaynak.replace("_", " ")}
                            {o.km ? ` · ${o.km.toLocaleString("tr-TR")} km` : ""}
                          </small>
                        </li>
                      ))}
                    </ol>
                    <details>
                      <summary>LLM'e gidebilecek en az bağlam</summary>
                      <code className="uk-morph">{sonuc.hafiza.llm_baglami.join(" | ") || "—"}</code>
                    </details>
                  </>
                )}

                <h3 className="uk-sep">İş emri taslağı</h3>
                <p className="muted uk-small">{String(sonuc.is_emri_taslagi.durum)}</p>
                <ul className="uk-checklist">
                  {sonuc.is_emri_taslagi.on_kontrol_listesi.map((k) => (
                    <li key={k}>{k}</li>
                  ))}
                </ul>
                <div className="uk-row">
                  <span className="pill">{sonuc.is_emri_taslagi.uzmanlik ?? "—"}</span>
                  <span className="pill">~{sonuc.is_emri_taslagi.tahmini_sure_dk ?? "—"} dk</span>
                  {sonuc.is_emri_taslagi.tekrar_ariza_incelemesi && <span className="pill red">Servis şefi incelemesi</span>}
                </div>
                <div className="uk-row">
                  <button
                    className="secondary"
                    onClick={() => navigator.clipboard?.writeText(JSON.stringify(sonuc.is_emri_taslagi, null, 2)).then(() => setBilgi("İş emri taslağı panoya kopyalandı."))}
                  >
                    JSON kopyala
                  </button>
                </div>
                <label className="uk-consent">
                  <input type="checkbox" checked={riza} onChange={(e) => setRiza(e.target.checked)} /> Müşteri, şikâyetinin araç kaydına
                  eklenmesine sözlü onay verdi.
                </label>
                <div className="uk-row">
                  <button className="primary" disabled={!riza || !plaka.trim() || yukleniyor} onClick={hafizayaKaydet}>
                    Hafızaya kaydet
                  </button>
                  <button className="secondary danger" disabled={!plaka.trim() || yukleniyor} onClick={unut}>
                    Beni unut (KVKK)
                  </button>
                </div>
              </>
            )}
          </section>
        </div>
      )}

      {gorunum === "lab" && (
        <div className="uk-lab">
          <section className="card">
            <h3>Ek Motoru — söylenişe göre ek</h3>
            <p className="muted uk-small">Türkçede ek yazılışa değil okunuşa uyar: “Peugeot” “Pejo” okunur, bu yüzden “Peugeot'da” — “Peugeot'ta” değil.</p>
            <div className="uk-row">
              <input value={ekYazilis} onChange={(e) => setEkYazilis(e.target.value)} aria-label="Yazılış" />
              <select value={ekTuru} onChange={(e) => setEkTuru(e.target.value)} aria-label="Ek türü">
                {(durum?.ek_turleri ?? []).map((t) => (
                  <option key={t.kod} value={t.kod}>
                    {t.ad}
                  </option>
                ))}
              </select>
              <button className="primary" onClick={() => ekHesapla()}>
                Uygula
              </button>
            </div>
            <div className="uk-chips">
              {["Peugeot", "Renault", "BMW", "Ford", "15.00", "13:00", "Q3", "Clio", "3008", "Chevrolet"].map((y) => (
                <button
                  key={y}
                  className="secondary uk-chip"
                  onClick={() => {
                    setEkYazilis(y);
                    ekHesapla(y);
                  }}
                >
                  {y}
                </button>
              ))}
            </div>
            {ekSonuc && (
              <div className="uk-ek-result">
                <div>
                  <small>yazı</small>
                  <b>{ekSonuc.yazili}</b>
                </div>
                <div>
                  <small>Leyla söyler</small>
                  <b>{ekSonuc.sesli}</b>
                </div>
                <div className={ekSonuc.fark ? "yanlis" : ""}>
                  <small>yazılışa göre</small>
                  <b>{ekSonuc.yazilisa_gore}</b>
                </div>
                <p className="muted uk-small">{ekSonuc.gerekce}</p>
              </div>
            )}
          </section>

          <section className="card">
            <h3>Ek Denetçisi</h3>
            <p className="muted uk-small">Şablon ve yanıt metinlerindeki kesmeli ekleri okunuşa göre denetler.</p>
            <textarea rows={3} value={denetimMetni} onChange={(e) => setDenetimMetni(e.target.value)} aria-label="Denetlenecek metin" />
            <div className="uk-row">
              <button className="primary" onClick={denetle}>
                Denetle
              </button>
            </div>
            {denetim && (
              <>
                {denetim.sorunlar.length === 0 && <p className="muted">Sorun bulunmadı.</p>}
                <ul className="uk-issues">
                  {denetim.sorunlar.map((s, i) => (
                    <li key={i} title={s.gerekce}>
                      <s>{s.yazilan}</s> → <b>{s.oneri}</b>
                    </li>
                  ))}
                </ul>
                <blockquote className="uk-reply">{denetim.duzeltilmis}</blockquote>
              </>
            )}
          </section>

          <section className="card">
            <h3>Sezer vurgusu</h3>
            <p className="muted uk-small">
              Yer adlarında vurgu: sondan üçüncü hece ağır ve sondan ikinci hafifse oraya, değilse sondan ikinciye. FreyaTTS'e işaret
              gönderilmez; dinleme QA'sı için meta veridir.
            </p>
            <div className="uk-row">
              <input value={yer} onChange={(e) => setYer(e.target.value)} aria-label="Yer adı" />
              <button className="primary" onClick={() => sezerBul()}>
                Hecele
              </button>
            </div>
            {vurgu && (
              <>
                <Hece v={vurgu} />
                <p className="muted uk-small">
                  {vurgu.kural} · {KAYNAK_ADI[vurgu.kaynak] ?? vurgu.kaynak}
                </p>
              </>
            )}
            <input className="uk-filter" value={ilFiltre} onChange={(e) => setIlFiltre(e.target.value)} placeholder="81 il içinde ara…" aria-label="İl ara" />
            <div className="uk-il-grid">
              {filtreliIller.map((v) => (
                <button key={v.ad} className={`uk-il ${v.kaynak}`} onClick={() => setVurgu(v)} title={`${v.kural} · ${v.dinleme}`}>
                  {v.gosterim}
                </button>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
