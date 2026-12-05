import { useEffect, useState, useRef } from "react";
import "./ekspertiz-masasi.css";
import { useEscape, errorMessage } from "./ui";

export type InspectionReportItem = {
  id: string;
  vehicle_id: string;
  appointment_id?: string | null;
  technician_name: string;
  summary: string;
  mileage_km: number;
  score: number;
  findings_json: string;
  photos_json: string;
  pdf_path?: string | null;
  delivered_at?: string | null;
  inspected_at: string;
  vehicle_plate?: string;
  vehicle_description?: string;
};

type PhotoItem = {
  url: string;
  filename: string;
  caption: string;
  category: string;
};

import type { ApiProps as Props, Appointment, Vehicle } from "./api";

const EMPTY_FINDINGS = {
  paint_body: {
    kaput: "",
    tavan: "",
    bagaj: "",
    sag_on_camurluk: "",
    sol_on_camurluk: "",
    sag_on_kapi: "",
    sol_on_kapi: "",
    sag_arka_kapi: "",
    sol_arka_kapi: "",
    sag_arka_camurluk: "",
    sol_arka_camurluk: "",
    notlar: "",
  },
  engine_mechanical: {
    motor_performansi_yuzde: "",
    turbo_durumu: "",
    enjektor_yakit: "",
    sanziman_vites: "",
    yag_sivi_kacaklari: "",
    egzoz_emisyon: "",
  },
  chassis_frame: {
    on_podyeler: "",
    arka_podyeler: "",
    on_arka_travers: "",
    marspiyeller: "",
    fren_disk_balata: "",
    suspansiyon: "",
  },
  tires_wheels: {
    on_sol_dis_mm: "",
    on_sag_dis_mm: "",
    arka_sol_dis_mm: "",
    arka_sag_dis_mm: "",
    dot_yili: "",
    jant_durumu: "",
    stepne: "",
  },
  interior_electronics: {
    airbag_guvenlik: "",
    obd_ariza_taramasi: "",
    klima_isitma: "",
    koltuk_doseme: "",
  },
};

function safeJson(raw: string): string {
  try {
    return JSON.stringify(JSON.parse(raw || "{}"), null, 2);
  } catch {
    return raw || "{}";
  }
}

const blankFindings = () => structuredClone(EMPTY_FINDINGS);

export function InspectionPanel({ api }: Props) {
  const [reports, setReports] = useState<InspectionReportItem[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Modal states
  const [showForm, setShowForm] = useState(false);
  const [viewReport, setViewReport] = useState<InspectionReportItem | null>(null);

  // Form states
  const [vehicleId, setVehicleId] = useState("");
  const [appointmentId, setAppointmentId] = useState("");
  const [technicianName, setTechnicianName] = useState("");
  const [mileage, setMileage] = useState<number | "">("");
  const [score, setScore] = useState<number | "">("");
  const [summary, setSummary] = useState("");
  const [formCategory, setFormCategory] = useState<
    "paint" | "engine" | "chassis" | "tires" | "interior"
  >("paint");
  const [findings, setFindings] = useState(blankFindings);
  const [photos, setPhotos] = useState<PhotoItem[]>([]);
  const [uploadCaption, setUploadCaption] = useState("");
  const [uploadCategory, setUploadCategory] = useState("Kaporta");
  const [uploading, setUploading] = useState(false);

  useEscape(() => setViewReport(null), !!viewReport);

  async function openPdf(id: string) {
    setError("");
    try {
      const { url } = await api("inspections/" + id + "/signed-link");
      window.open(url, "_blank", "noopener");
    } catch (e) {
      setError("PDF bağlantısı alınamadı: " + errorMessage(e));
    }
  }

  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"all" | "pdf" | "send" | "sent">("all");
  const [hasSnapshot, setHasSnapshot] = useState(false);
  const requestInFlight = useRef(false);
  const formRef = useRef<HTMLElement>(null);
  const [sendReport, setSendReport] = useState<InspectionReportItem | null>(null);
  const sendDialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (!sendReport) return;
    const dialog = sendDialog.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, [sendReport]);

  useEffect(() => {
    if (showForm) formRef.current?.focus();
  }, [showForm]);

  function openForm(appointment?: Appointment) {
    setVehicleId(appointment?.vehicle_id ?? "");
    setAppointmentId(appointment?.id ?? "");
    setTechnicianName("");
    setMileage("");
    setScore("");
    setSummary("");
    setFormCategory("paint");
    setFindings(blankFindings());
    setPhotos([]);
    setUploadCaption("");
    setUploadCategory("Kaporta");
    setShowForm(true);
  }

  async function act(fn: () => Promise<void>) {
    if (requestInFlight.current) return;
    requestInFlight.current = true;
    setError("");
    setSuccess("");
    setLoading(true);
    try {
      await fn();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      requestInFlight.current = false;
      setLoading(false);
    }
  }

  async function listAll<T>(resource: string): Promise<T[]> {
    const pageSize = 200;
    const rows: T[] = [];
    for (let offset = 0; ; offset += pageSize) {
      const page: T[] = await api(`${resource}?limit=${pageSize}&offset=${offset}`);
      rows.push(...page);
      if (page.length < pageSize) return rows;
    }
  }

  async function refresh() {
    const [reps, vehs, apps] = await Promise.all([
      api("inspections"),
      listAll<Vehicle>("vehicles"),
      listAll<Appointment>("appointments"),
    ]);
    setReports(reps);
    setVehicles(vehs);
    setAppointments(apps);
    setHasSnapshot(true);
  }

  useEffect(() => {
    act(refresh);
  }, []);

  const vehiclesById = new Map(vehicles.map((vehicle) => [vehicle.id, vehicle]));
  const reportedAppointments = new Set(reports.map((report) => report.appointment_id));
  const pendingAppointments = appointments.filter((appointment) =>
    appointment.confirmed &&
    !["cancelled", "no_show"].includes(appointment.status) &&
    vehiclesById.has(appointment.vehicle_id) &&
    !reportedAppointments.has(appointment.id)
  ).sort((a, b) => a.created_at.localeCompare(b.created_at));
  const statusOf = (report: InspectionReportItem) =>
    report.delivered_at ? "sent" : report.pdf_path ? "send" : "pdf";
  const normalize = (value: string) => value.toLocaleLowerCase("tr-TR").replace(/\s+/g, "");
  const query = normalize(search);
  const filteredReports = reports.filter((report) =>
    (filter === "all" || statusOf(report) === filter) &&
    [report.vehicle_plate, report.vehicle_description, report.technician_name, report.summary]
      .some((value) => normalize(value ?? "").includes(query))
  );
  const metrics = [
    { id: "pdf", label: "PDF eksik", count: reports.filter((r) => statusOf(r) === "pdf").length },
    { id: "send", label: "Gönderim bekliyor", count: reports.filter((r) => statusOf(r) === "send").length },
    { id: "sent", label: "Gönderildi", count: reports.filter((r) => statusOf(r) === "sent").length },
  ] as const;

  // Photo upload handler
  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || uploading || loading) return;

    setUploading(true);
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("caption", uploadCaption || file.name);
      formData.append("category", uploadCategory);

      const res = await api("inspections/photos", "POST", formData);
      setPhotos((prev) => [...prev, res]);
      setUploadCaption("");
      setSuccess("Fotoğraf başarıyla yüklendi.");
    } catch (err: any) {
      setError("Fotoğraf yükleme hatası: " + (err.message || String(err)));
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  // Create report
  async function handleCreateReport(e: React.FormEvent) {
    e.preventDefault();
    if (uploading) return;
    if (!vehicleId) {
      setError("Lütfen bir araç seçin.");
      return;
    }

    if (score === "" || mileage === "" || summary.trim().length < 5 || !technicianName.trim()) {
      setError("Kilometre, ekspertiz puanı, teknisyen adı ve değerlendirme (en az 5 karakter) açıkça girilmelidir.");
      return;
    }

    await act(async () => {
      // Boş bırakılan bulgular gönderilmez; "Orijinal" gibi varsayılan değerler uydurulmaz.
      const filledFindings = Object.fromEntries(
        Object.entries(findings)
          .map(([cat, obj]) => [
            cat,
            Object.fromEntries(Object.entries(obj).filter(([, v]) => String(v).trim() !== "")),
          ])
          .filter(([, o]) => Object.keys(o as object).length > 0)
      );
      const payload = {
        summary: summary.trim(),
        mileage_km: Number(mileage),
        score: Number(score),
        appointment_id: appointmentId || null,
        technician_name: technicianName.trim(),
        findings: filledFindings,
        photos,
      };

      const report: InspectionReportItem = await api(`vehicles/${vehicleId}/inspections`, "POST", payload);
      setReports((current) => [{ ...report,
        vehicle_plate: vehiclesById.get(vehicleId)?.plate,
        vehicle_description: vehiclesById.get(vehicleId)?.description,
      }, ...current]);
      setSuccess(report.pdf_path ? "Rapor kaydedildi. PDF hazır." : "Rapor kaydedildi. PDF üretilemedi.");
      setShowForm(false);
      // Formu temizle
      setSummary("");
      setScore("");
      setMileage("");
      setTechnicianName("");
      setFindings(blankFindings());
      setPhotos([]);
      await refresh();
    });
  }

  // Send digital link via SMS/WhatsApp
  async function handleSendLink(reportId: string) {
    setSendReport(null);
    await act(async () => {
      const res = await api(`inspections/${reportId}/send-link`, "POST");
      if (res.delivered_at) {
        setReports((current) => current.map((report) =>
          report.id === reportId ? { ...report, delivered_at: res.delivered_at } : report
        ));
      }
      setSuccess(
        res.status === "delivered"
          ? "En az bir bildirim sağlayıcı tarafından gönderildi."
          : res.status === "simulated"
            ? "Simülasyon: müşteriye mesaj gönderilmedi."
            : "Gönderim doğrulanmadı. Bildirimler ekranından durumu kontrol edin."
      );
      await refresh();
    });
  }

  function getScoreBadge(s: number | "") {
    if (s === "") return <span className="pill">Puan girilmedi</span>;
    if (s >= 90) return <span className="pill green">{s}/100</span>;
    if (s >= 75) return <span className="pill blue">{s}/100</span>;
    if (s >= 50) return <span className="pill yellow">{s}/100</span>;
    return <span className="pill red">{s}/100</span>;
  }

  return (
    <div className="section-container inspection-desk" aria-busy={loading}>
      <header className="inspection-hero">
        <div>
          <p>İkinci el araç operasyonu</p>
          <h2>Ekspertiz Masası</h2>
          <p>Randevuları rapora dönüştürün, PDF ve müşteri gönderimini takip edin.</p>
        </div>
        <div className="inspection-actions">
          <button type="button" onClick={() => act(refresh)} disabled={loading || uploading}>Yenile</button>
          {!showForm && <button type="button" className="selected" onClick={() => openForm()}
            disabled={loading || !vehicles.length}>Yeni rapor</button>}
        </div>
      </header>
      {error && <div className="alert-box error" role="alert">{error}</div>}
      {success && <div className="alert-box success" role="status">{success}</div>}
      <div className="inspection-metrics">
        <div><span>Rapor bekleyen randevu</span><strong>{hasSnapshot ? pendingAppointments.length : "—"}</strong></div>
        {metrics.map(({ id, label, count }) => (
          <button key={id} type="button" aria-pressed={filter === id} disabled={!hasSnapshot}
            onClick={() => setFilter(filter === id ? "all" : id)}>
            <span>{label}</span><strong>{hasSnapshot ? count : "—"}</strong>
          </button>
        ))}
      </div>
      {hasSnapshot && <section className="inspection-queue" aria-labelledby="inspection-queue-title">
        <h3 id="inspection-queue-title">Rapor bekleyen ekspertiz randevuları</h3>
        {pendingAppointments.length ? <ul>
          {pendingAppointments.map((appointment) => {
            const vehicle = vehiclesById.get(appointment.vehicle_id);
            return <li key={appointment.id}>
              <div><strong>{vehicle?.plate || vehicle?.description}</strong>
                <small>{vehicle?.plate && `${vehicle.description} · `}Ref. {appointment.id.slice(0, 8)}</small></div>
              <button type="button" disabled={showForm || loading} onClick={() => openForm(appointment)}>Rapor hazırla</button>
            </li>;
          })}
        </ul> : <p>Onaylanmış ve rapor bekleyen ekspertiz randevusu yok.</p>}
      </section>}

      {/* NEW REPORT FORM */}
      {showForm && (
        <section ref={formRef} tabIndex={-1}
          style={{
            background: "#1e293b",
            padding: "1.4rem",
            borderRadius: "8px",
            marginBottom: "1.5rem",
            border: "1px solid #334155",
          }}
        >
          <h3>Yeni ekspertiz raporu</h3>
          <p className="muted">Yalnızca doğruladığınız bulguları girin.</p>
          <form onSubmit={handleCreateReport}>
            <div className="grid-3"
              style={{
                display: "grid",
                
                gap: "1rem",
                marginBottom: "1rem",
              }}
            >
              <div>
                <label htmlFor="insp-vehicle">
                  <b>Ekspertiz Yapılan Araç *</b>
                </label>
                <select
                  id="insp-vehicle"
                  value={vehicleId}
                  onChange={(e) => { setVehicleId(e.target.value); setAppointmentId(""); }}
                  required
                  style={{ width: "100%", padding: "0.5rem", marginTop: "0.3rem" }}
                >
                  <option value="">Araç seçin</option>
                  {vehicles.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.plate ? `[${v.plate}] ` : ""}
                      {v.description} {v.vin ? `(VIN: ${v.vin.slice(-6)})` : ""}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="insp-appt">
                  <b>İlişkili Randevu (Opsiyonel)</b>
                </label>
                <select
                  id="insp-appt"
                  value={appointmentId}
                  onChange={(e) => setAppointmentId(e.target.value)}
                  style={{ width: "100%", padding: "0.5rem", marginTop: "0.3rem" }}
                >
                  <option value="">Randevu Seçilmedi (Doğrudan Giriş)</option>
                  {appointments
                    .filter((a) => a.vehicle_id === vehicleId && a.status !== "cancelled")
                    .map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.customer} (Ref: {a.id.slice(0, 8)})
                      </option>
                    ))}
                </select>
              </div>

              <div>
                <label htmlFor="insp-tech">
                  <b>Teknisyen Adı *</b>
                </label>
                <input
                  id="insp-tech"
                  type="text"
                  value={technicianName}
                  onChange={(e) => setTechnicianName(e.target.value)}
                  required
                  style={{ width: "100%", padding: "0.5rem", marginTop: "0.3rem" }}
                />
              </div>
            </div>

            <div className="grid-2"
              style={{
                display: "grid",
                
                gap: "1rem",
                marginBottom: "1rem",
              }}
            >
              <div>
                <label htmlFor="insp-km">
                  <b>Kilometre (km) *</b>
                </label>
                <input
                  id="insp-km"
                  type="number"
                  min="0"
                  required
                  value={mileage}
                  onChange={(e) => setMileage(e.target.value === "" ? "" : Number(e.target.value))}
                  style={{ width: "100%", padding: "0.5rem", marginTop: "0.3rem" }}
                />
              </div>
              <div>
                <label htmlFor="insp-score">
                  <b>Genel Ekspertiz Puanı (0-100) *</b>
                </label>
                <div style={{ display: "flex", alignItems: "center", gap: "0.8rem" }}>
                  <input
                    id="insp-score"
                    type="number"
                    min="0"
                    max="100"
                    required
                    value={score}
                    onChange={(e) => setScore(e.target.value === "" ? "" : Number(e.target.value))}
                    style={{ flex: 1 }}
                  />
                  {getScoreBadge(score)}
                </div>
              </div>
            </div>

            <div style={{ marginBottom: "1rem" }}>
              <label htmlFor="insp-summary">
                <b>Genel Değerlendirme & Uzman Kanaati *</b>
              </label>
              <textarea
                id="insp-summary"
                minLength={5}
                maxLength={1000}
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                rows={2}
                required
                style={{ width: "100%", padding: "0.5rem", marginTop: "0.3rem" }}
              />
            </div>

            {/* 5 Findings Categories Sub-tabs */}
            <div style={{ margin: "1.2rem 0" }}>
              <div
                style={{
                  display: "flex",
                  gap: "0.5rem",
                  flexWrap: "wrap",
                  borderBottom: "1px solid #475569",
                  paddingBottom: "0.4rem",
                }}
              >
                {[
                  { id: "paint", label: "🎨 Boya & Kaporta" },
                  { id: "engine", label: "⚙️ Motor & Mekanik" },
                  { id: "chassis", label: "🔩 Alt Takım & Şasi" },
                  { id: "tires", label: "🛞 Lastik & Jant" },
                  { id: "interior", label: "🛋️ İç Mekan & OBD" },
                ].map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    className={formCategory === c.id ? "selected" : ""}
                    onClick={() => setFormCategory(c.id as any)}
                    style={{ fontSize: "0.85rem", padding: "0.4rem 0.8rem" }}
                  >
                    {c.label}
                  </button>
                ))}
              </div>

              {/* Category 1: Paint & Body */}
              {formCategory === "paint" && (
                <div className="grid-3"
                  style={{
                    display: "grid",
                    
                    gap: "0.8rem",
                    paddingTop: "1rem",
                  }}
                >
                  {[
                    ["kaput", "Ön Kaput"],
                    ["tavan", "Tavan"],
                    ["bagaj", "Bagaj Kapağı"],
                    ["sag_on_camurluk", "Sağ Ön Çamurluk"],
                    ["sol_on_camurluk", "Sol Ön Çamurluk"],
                    ["sag_on_kapi", "Sağ Ön Kapı"],
                    ["sol_on_kapi", "Sol Ön Kapı"],
                    ["sag_arka_kapi", "Sağ Arka Kapı"],
                    ["sol_arka_kapi", "Sol Arka Kapı"],
                    ["sag_arka_camurluk", "Sağ Arka Çamurluk"],
                    ["sol_arka_camurluk", "Sol Arka Çamurluk"],
                  ].map(([key, label]) => (
                    <div key={key}>
                      <small>{label}</small>
                      <select
                        value={(findings.paint_body as any)[key] || ""}
                        onChange={(e) =>
                          setFindings({
                            ...findings,
                            paint_body: {
                              ...findings.paint_body,
                              [key]: e.target.value,
                            },
                          })
                        }
                        style={{ width: "100%", padding: "0.35rem" }}
                      >
                        <option value="">Seçilmedi</option>
                        <option value="Orijinal">Orijinal</option>
                        <option value="Lokal Boyalı">Lokal Boyalı</option>
                        <option value="Boyalı">Boyalı</option>
                        <option value="Değişen">Değişen</option>
                      </select>
                    </div>
                  ))}
                  <div style={{ gridColumn: "1 / -1" }}>
                    <small>Kaporta Notları / Mikron Değerleri</small>
                    <input
                      type="text"
                      value={findings.paint_body.notlar}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          paint_body: {
                            ...findings.paint_body,
                            notlar: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                </div>
              )}

              {/* Category 2: Engine */}
              {formCategory === "engine" && (
                <div className="grid-2"
                  style={{
                    display: "grid",
                    
                    gap: "0.8rem",
                    paddingTop: "1rem",
                  }}
                >
                  <div>
                    <small>Motor Performansı (Dyno %)</small>
                    <input
                      type="text"
                      value={findings.engine_mechanical.motor_performansi_yuzde}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          engine_mechanical: {
                            ...findings.engine_mechanical,
                            motor_performansi_yuzde: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>Turbo / Kompresör Durumu</small>
                    <input
                      type="text"
                      value={findings.engine_mechanical.turbo_durumu}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          engine_mechanical: {
                            ...findings.engine_mechanical,
                            turbo_durumu: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>Şanzıman ve Vites Geçişleri</small>
                    <input
                      type="text"
                      value={findings.engine_mechanical.sanziman_vites}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          engine_mechanical: {
                            ...findings.engine_mechanical,
                            sanziman_vites: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>Yağ ve Sıvı Kaçakları</small>
                    <input
                      type="text"
                      value={findings.engine_mechanical.yag_sivi_kacaklari}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          engine_mechanical: {
                            ...findings.engine_mechanical,
                            yag_sivi_kacaklari: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                </div>
              )}

              {/* Category 3: Chassis */}
              {formCategory === "chassis" && (
                <div className="grid-2"
                  style={{
                    display: "grid",
                    
                    gap: "0.8rem",
                    paddingTop: "1rem",
                  }}
                >
                  <div>
                    <small>Ön ve Arka Podyeler</small>
                    <input
                      type="text"
                      value={findings.chassis_frame.on_podyeler}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          chassis_frame: {
                            ...findings.chassis_frame,
                            on_podyeler: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>Travers ve Kuleler</small>
                    <input
                      type="text"
                      value={findings.chassis_frame.on_arka_travers}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          chassis_frame: {
                            ...findings.chassis_frame,
                            on_arka_travers: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>Marşpiyeller ve Taban Sacı</small>
                    <input
                      type="text"
                      value={findings.chassis_frame.marspiyeller}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          chassis_frame: {
                            ...findings.chassis_frame,
                            marspiyeller: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>Fren Disk ve Balataları</small>
                    <input
                      type="text"
                      value={findings.chassis_frame.fren_disk_balata}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          chassis_frame: {
                            ...findings.chassis_frame,
                            fren_disk_balata: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                </div>
              )}

              {/* Category 4: Tires */}
              {formCategory === "tires" && (
                <div className="grid-3"
                  style={{
                    display: "grid",
                    
                    gap: "0.8rem",
                    paddingTop: "1rem",
                  }}
                >
                  <div>
                    <small>Ön Lastik Diş Derinliği (mm)</small>
                    <input
                      type="text"
                      value={findings.tires_wheels.on_sol_dis_mm}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          tires_wheels: {
                            ...findings.tires_wheels,
                            on_sol_dis_mm: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>Arka Lastik Diş Derinliği (mm)</small>
                    <input
                      type="text"
                      value={findings.tires_wheels.arka_sol_dis_mm}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          tires_wheels: {
                            ...findings.tires_wheels,
                            arka_sol_dis_mm: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>DOT Üretim Yılı</small>
                    <input
                      type="text"
                      value={findings.tires_wheels.dot_yili}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          tires_wheels: {
                            ...findings.tires_wheels,
                            dot_yili: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                </div>
              )}

              {/* Category 5: Interior & Electronics */}
              {formCategory === "interior" && (
                <div className="grid-2"
                  style={{
                    display: "grid",
                    
                    gap: "0.8rem",
                    paddingTop: "1rem",
                  }}
                >
                  <div>
                    <small>Airbag Güvenlik Sistemi</small>
                    <input
                      type="text"
                      value={findings.interior_electronics.airbag_guvenlik}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          interior_electronics: {
                            ...findings.interior_electronics,
                            airbag_guvenlik: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                  <div>
                    <small>OBD Elektronik Beyin Arıza Taraması</small>
                    <input
                      type="text"
                      value={findings.interior_electronics.obd_ariza_taramasi}
                      onChange={(e) =>
                        setFindings({
                          ...findings,
                          interior_electronics: {
                            ...findings.interior_electronics,
                            obd_ariza_taramasi: e.target.value,
                          },
                        })
                      }
                      style={{ width: "100%", padding: "0.4rem" }}
                    />
                  </div>
                </div>
              )}
            </div>

            {/* Photo Upload Section */}
            <div
              style={{
                marginTop: "1.2rem",
                padding: "1rem",
                background: "#0f172a",
                borderRadius: "6px",
              }}
            >
              <h4 style={{ margin: "0 0 0.6rem 0" }}>📸 Fotoğraf Ekle</h4>
              <div
                style={{
                  display: "flex",
                  gap: "0.8rem",
                  alignItems: "center",
                  flexWrap: "wrap",
                }}
              >
                <select
                  value={uploadCategory}
                  onChange={(e) => setUploadCategory(e.target.value)}
                  style={{ padding: "0.4rem" }}
                >
                  <option value="Kaporta">Kaporta</option>
                  <option value="Motor">Motor</option>
                  <option value="Alt Takım">Alt Takım</option>
                  <option value="İç Mekan">İç Mekan</option>
                  <option value="Genel">Genel</option>
                </select>
                <input
                  type="text"
                  placeholder="Görsel açıklaması (Örn: Motor Bloğu)"
                  value={uploadCaption}
                  onChange={(e) => setUploadCaption(e.target.value)}
                  style={{ padding: "0.4rem", flex: 1 }}
                />
                <label
                  className="button"
                  style={{
                    background: "#0284c7",
                    color: "white",
                    padding: "0.45rem 0.9rem",
                    borderRadius: "4px",
                    cursor: "pointer",
                  }}
                >
                  {uploading ? "Yükleniyor..." : "Dosya Seç & Yükle"}
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handleFileUpload}
                    style={{ display: "none" }}
                    disabled={uploading}
                  />
                </label>
              </div>

              {/* Photo preview thumbnails */}
              {photos.length > 0 && (
                <div
                  style={{
                    display: "flex",
                    gap: "0.8rem",
                    marginTop: "0.8rem",
                    flexWrap: "wrap",
                  }}
                >
                  {photos.map((p, idx) => (
                    <div
                      key={idx}
                      style={{
                        position: "relative",
                        width: "100px",
                        borderRadius: "4px",
                        overflow: "hidden",
                        border: "1px solid #475569",
                        textAlign: "center",
                      }}
                    >
                      <img
                        src={p.url}
                        alt={p.caption}
                        style={{ width: "100px", height: "65px", objectFit: "cover" }}
                      />
                      <small
                        style={{
                          display: "block",
                          fontSize: "0.7rem",
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          padding: "2px",
                        }}
                      >
                        {p.caption}
                      </small>
                      <button
                        type="button"
                        onClick={() =>
                          setPhotos((prev) => prev.filter((_, i) => i !== idx))
                        }
                        style={{
                          position: "absolute",
                          top: 2,
                          right: 2,
                          background: "rgba(220, 38, 38, 0.8)",
                          color: "white",
                          border: "none",
                          borderRadius: "50%",
                          width: "18px",
                          height: "18px",
                          lineHeight: "16px",
                          fontSize: "10px",
                          cursor: "pointer",
                        }}
                      >
                        ✕
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div
              style={{
                marginTop: "1.2rem",
                display: "flex",
                justifyContent: "flex-end",
                gap: "0.8rem",
              }}
            >
              <button
                type="button"
                disabled={loading || uploading}
                onClick={() => setShowForm(false)}
                style={{ padding: "0.55rem 1.2rem" }}
              >
                İptal
              </button>
              <button
                type="submit"
                className="selected"
                disabled={loading || uploading}
                style={{ padding: "0.55rem 1.4rem" }}
              >
                {loading ? "Kaydediliyor..." : "💾 Raporu Kaydet & PDF Üret"}
              </button>
            </div>
          </form>
        </section>
      )}

      {/* INSPECTIONS TABLE */}
      <section>
        <div className="inspection-list-heading">
          <h3>Ekspertiz raporları</h3>
          <label>Rapor ara<input type="search" value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="Plaka, araç veya teknisyen" /></label>
          <label>Gönderim durumu<select value={filter} onChange={(e) => {
            const value = e.target.value;
            if (value === "all" || value === "pdf" || value === "send" || value === "sent") setFilter(value);
          }}>
            <option value="all">Tümü</option>
            {metrics.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
          </select></label>
        </div>
        <div className="table-wrap"><table style={{ width: "100%", marginTop: "0.8rem" }}>
          <thead>
            <tr>
              <th>Plaka & Araç</th>
              <th>Tarih</th>
              <th>Teknisyen</th>
              <th>Kilometre</th>
              <th>Skor</th>
              <th>Dijital Teslim</th>
              <th>İşlemler</th>
            </tr>
          </thead>
          <tbody>
            {filteredReports.map((r) => (
              <tr key={r.id}>
                <td>
                  <b>{r.vehicle_plate || "PLAKASIZ"}</b>
                  <br />
                  <small style={{ color: "#94a3b8" }}>
                    {r.vehicle_description || "Bilinmeyen Araç"}
                  </small>
                </td>
                <td>{r.inspected_at?.slice(0, 16).replace("T", " ")}</td>
                <td>{r.technician_name}</td>
                <td>{r.mileage_km != null ? r.mileage_km.toLocaleString("tr-TR") + " km" : "—"}</td>
                <td>{getScoreBadge(r.score)}</td>
                <td>
                  {r.delivered_at ? (
                    <span className="pill green" title={r.delivered_at}>
                      ✓ Gönderildi (
                      {r.delivered_at.slice(8, 10)}.{r.delivered_at.slice(5, 7)})
                    </span>
                  ) : (
                    <span className="pill yellow">{r.pdf_path ? "Gönderim bekliyor" : "PDF eksik"}</span>
                  )}
                </td>
                <td>
                  <div style={{ display: "flex", gap: "0.4rem" }}>
                    <button
                      type="button"
                      onClick={() => openPdf(r.id)}
                      disabled={!r.pdf_path || loading}
                      style={{
                        padding: "0.3rem 0.6rem",
                        fontSize: "0.78rem",
                        background: "#0284c7",
                        color: "white",
                        borderRadius: "4px",
                      }}
                    >
                      📥 PDF İndir
                    </button>
                    <button
                      onClick={() => setSendReport(r)}
                      disabled={loading || !r.pdf_path || Boolean(r.delivered_at)}
                      style={{
                        padding: "0.3rem 0.6rem",
                        fontSize: "0.78rem",
                        background: "#16a34a",
                        color: "white",
                        border: "none",
                        borderRadius: "4px",
                        cursor: "pointer",
                      }}
                      title="Müşteriye SMS, kurumsal hesaba WhatsApp ile dijital link gönderir"
                    >
                      📱 SMS/WA İlet
                    </button>
                    <button
                      onClick={() => setViewReport(r)}
                      style={{
                        padding: "0.3rem 0.6rem",
                        fontSize: "0.78rem",
                        borderRadius: "4px",
                        cursor: "pointer",
                      }}
                    >
                      🔍 Detay
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {filteredReports.length === 0 && (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: "1.5rem" }}>
                  {!hasSnapshot ? (loading ? "Raporlar yükleniyor…" : "Rapor verisi alınamadı.")
                    : reports.length ? "Bu arama ve filtreye uyan rapor yok." : "Henüz ekspertiz raporu yok."}
                </td>
              </tr>
            )}
          </tbody>
        </table></div>
      </section>

      {sendReport && <dialog ref={sendDialog} className="inspection-dialog"
        aria-labelledby="inspection-send-title" onCancel={() => setSendReport(null)}>
        <h3 id="inspection-send-title">Rapor bağlantısını gönder</h3>
        <p>{sendReport.vehicle_plate || sendReport.vehicle_description || "Seçilen araç"} için
          kayıtlı alıcılara PDF bağlantısı gönderme isteği oluşturulacak.</p>
        <div className="inspection-actions">
          <button type="button" autoFocus onClick={() => setSendReport(null)}>Vazgeç</button>
          <button type="button" className="selected" onClick={() => handleSendLink(sendReport.id)}>Gönderimi onayla</button>
        </div>
      </dialog>}

      {/* REPORT DETAIL MODAL */}
      {viewReport && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Ekspertiz rapor detayı"
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            background: "rgba(0,0,0,0.7)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
          }}
        >
          <div
            style={{
              background: "#1e293b",
              borderRadius: "8px",
              padding: "1.5rem",
              width: "700px",
              maxWidth: "92vw",
              maxHeight: "85vh",
              overflowY: "auto",
              border: "1px solid #475569",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <h3 style={{ margin: 0 }}>
                🔍 Ekspertiz Rapor Detayı: {viewReport.vehicle_plate}
              </h3>
              <button
                onClick={() => setViewReport(null)}
                aria-label="Kapat"
                style={{ background: "transparent", border: "none", fontSize: "1.2rem" }}
              >
                ✕
              </button>
            </div>
            <hr style={{ borderColor: "#334155", margin: "0.8rem 0" }} />
            <p>
              <b>Araç:</b> {viewReport.vehicle_description} | <b>Teknisyen:</b>{" "}
              {viewReport.technician_name}
            </p>
            <p>
              <b>Kilometre:</b> {viewReport.mileage_km.toLocaleString()} km |{" "}
              <b>Puan:</b> {viewReport.score}/100
            </p>
            <p>
              <b>Özet Değerlendirme:</b> {viewReport.summary}
            </p>

            <div style={{ marginTop: "1rem" }}>
              <h4>Bulgular (JSON):</h4>
              <pre
                style={{
                  background: "#0f172a",
                  padding: "0.8rem",
                  borderRadius: "4px",
                  fontSize: "0.78rem",
                  overflowX: "auto",
                }}
              >
                {safeJson(viewReport.findings_json)}
              </pre>
            </div>

            <div
              style={{
                display: "flex",
                justifyContent: "flex-end",
                gap: "0.8rem",
                marginTop: "1rem",
              }}
            >
              <button
                type="button"
                className="selected"
                onClick={() => openPdf(viewReport.id)}
                disabled={!viewReport.pdf_path || loading}
                style={{ padding: "0.4rem 0.9rem" }}
              >
                📥 PDF Raporunu Görüntüle
              </button>
              <button
                onClick={() => setViewReport(null)}
                style={{ padding: "0.4rem 0.9rem" }}
              >
                Kapat
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

