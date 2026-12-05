// ÖZEL LİSANS — TÜM HAKLAR SAKLIDIR
import { expect, test } from "@playwright/test";

test("Randevu rapora dönüşür ve simülasyon gönderildi sayılmaz", async ({ page }) => {
  const vehicle = { id: "vehicle-1", description: "Demo Corolla", plate: "61 DEM 10", vin: "" };
  const appointment = { id: "appt-1", vehicle_id: vehicle.id, customer: "Demo", status: "confirmed",
    confirmed: true, package_type: "vip_premium", created_at: "2026-12-01T09:00:00Z" };
  const reports: Record<string, unknown>[] = [];
  let sends = 0;

  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/api/vehicles") return route.fulfill({ json: [vehicle] });
    if (path === "/api/appointments") return route.fulfill({ json: [appointment] });
    if (path === "/api/readiness") return route.fulfill({ json: { demo_mode: true } });
    if (path === "/api/inspections") return route.fulfill({ json: reports });
    if (path === `/api/vehicles/${vehicle.id}/inspections`) {
      const payload = route.request().postDataJSON();
      expect(payload.appointment_id).toBe(appointment.id);
      const report = { ...payload, id: "report-1", vehicle_id: vehicle.id, vehicle_plate: vehicle.plate,
        vehicle_description: vehicle.description, inspected_at: appointment.created_at, pdf_path: "fixture.pdf" };
      reports.push(report);
      return route.fulfill({ json: report });
    }
    if (path === "/api/inspections/report-1/send-link") {
      sends++;
      return route.fulfill({ json: { status: "simulated", delivered_at: null } });
    }
    return route.fulfill({ json: [] });
  });

  await page.goto(process.env.SUPERVISOR_UI_URL ?? "http://127.0.0.1:8000");
  await page.getByLabel("Yönetici parolası").fill("isolated-test");
  await page.getByRole("button", { name: "Panele giriş" }).click();
  await page.getByRole("button", { name: /Yönetici/ }).first().click();
  await page.getByRole("button", { name: "Rapor hazırla" }).click();
  await expect(page.locator("#insp-vehicle")).toHaveValue(vehicle.id);
  await expect(page.locator("#insp-appt")).toHaveValue(appointment.id);
  await page.locator("#insp-tech").fill("Demo Teknisyen");
  await page.locator("#insp-km").fill("0");
  await page.locator("#insp-score").fill("80");
  await page.locator("#insp-summary").fill("Sentetik kabul verisi");
  await page.getByRole("button", { name: /Raporu Kaydet/ }).click();
  await expect(page.getByText("Onaylanmış ve rapor bekleyen ekspertiz randevusu yok.")).toBeVisible();
  await page.getByRole("searchbox", { name: "Rapor ara" }).fill("61dem10");
  await expect(page.getByText("0 km", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /SMS\/WA İlet/ }).click();
  expect(sends).toBe(0);
  await page.getByRole("button", { name: "Gönderimi onayla" }).click();
  await expect(page.getByText("Simülasyon: müşteriye mesaj gönderilmedi.")).toBeVisible();
  expect(sends).toBe(1);
  await page.getByRole("combobox", { name: "Gönderim durumu" }).selectOption("sent");
  await expect(page.getByText("Bu arama ve filtreye uyan rapor yok.")).toBeVisible();
});
