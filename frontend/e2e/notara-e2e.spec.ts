import { expect, test, type Page } from "@playwright/test";

function uniqueToken() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

async function registerUser(page: Page) {
  const token = uniqueToken();
  const name = `Usuario ${token}`;
  const email = `e2e-${token}@example.com`;
  const password = "secret-pass-123";

  await page.goto("/register");
  await page.getByLabel("Nombre *").fill(name);
  await page.getByLabel("Correo electrónico *").fill(email);
  await page.getByLabel("Contraseña *").fill(password);
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await expect(page).toHaveURL(/\/$/);
  return { name, email, password };
}

async function publishScore(page: Page, title: string) {
  await page.goto("/scores/new");
  await page.getByLabel("Título *").fill(title);
  await page.getByLabel("Instrumento *").selectOption("Piano");
  await page.getByLabel("Descripción *").fill("Idea creada por la prueba E2E.");
  await page.getByLabel("Tu partitura *").fill("C D E F G");
  await page.getByRole("button", { name: /Crear partitura/i }).click();
  await expect(page).toHaveURL(/\/$/);
}

test.describe("Notara E2E", () => {
  test("ABC placeholder contains separate lines", async ({ page }) => {
    await registerUser(page);
    await page.goto("/scores/new");
    await page.getByRole("button", { name: /Notación ABC/i }).click();

    await expect(page.getByLabel("Tu partitura *")).toHaveAttribute(
      "placeholder",
      "X:1\nT:Mañana en Sol\nM:4/4\nL:1/8\nK:G\nGABc d2 B2",
    );
  });

  test("image recognition waits for confirmation and inserts editable ABC", async ({ page }) => {
    await registerUser(page);
    await page.goto("/scores/new");
    let inferenceCalls = 0;
    let reportCalls = 0;
    let reportBody = "";
    const requestId = "0123456789ab";
    const modelOutput = {
      request_id: requestId,
      model_ids: { notes: "sheet-music-player/13", staves: "sheet-music-9gkme/3" },
      model_responses: {
        notes: { predictions: [{ class: "quarter note" }] },
        staves: { predictions: [{ class: "staff" }] },
      },
      combined_predictions: { image_size: { width: 20, height: 20 }, predictions: [] },
      converter_preflight: { status: "passed" },
    };
    await page.route("**/api/v1/scores/recognize-image/", async (route) => {
      inferenceCalls += 1;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          abc: "X:1\nT:Foto\nM:4/4\nL:1/4\nK:C\nC D E F |",
          request_id: requestId,
          model_output: modelOutput,
        }),
      });
    });
    await page.route("**/api/v1/scores/recognition-reports/", async (route) => {
      reportCalls += 1;
      reportBody = (await route.request().postDataBuffer())?.toString("utf8") ?? "";
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({
          report_id: "report-id-1",
          status: "pending_manual_review",
          message: "El reporte se guardó localmente y no se envió a ningún modelo.",
        }),
      });
    });

    await expect(page.getByRole("button", { name: "Reportar un problema" })).toHaveCount(0);
    const uploadInput = page.locator('input[accept="image/jpeg,image/png,image/webp"]');
    const image = Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l3sAAAAASUVORK5CYII=",
      "base64",
    );
    await uploadInput.setInputFiles({ name: "score.png", mimeType: "image/png", buffer: image });
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("button", { name: "Cancelar" }).click();
    await expect(page.getByLabel("Tu partitura *")).toHaveValue("");
    expect(inferenceCalls).toBe(0);

    await uploadInput.setInputFiles({ name: "score.png", mimeType: "image/png", buffer: image });
    await page.getByRole("button", { name: "Confirmar y procesar" }).click();
    await expect(page.getByLabel("Tu partitura *")).toHaveValue("X:1\nT:Foto\nM:4/4\nL:1/4\nK:C\nC D E F |");
    await expect(page.getByRole("button", { name: /Notación ABC/i })).toHaveAttribute("aria-pressed", "true");
    const reportButton = page.getByRole("button", { name: "Reportar un problema" });
    await expect(reportButton).toBeVisible();
    expect(inferenceCalls).toBe(1);
    for (const width of [360, 768, 1280]) {
      await page.setViewportSize({ width, height: 900 });
      const bounds = await reportButton.boundingBox();
      expect(bounds).not.toBeNull();
      if (bounds) {
        expect(bounds.x).toBeGreaterThanOrEqual(0);
        expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
      }
    }

    await reportButton.click();
    const reportDialog = page.getByRole("dialog", { name: "Reportar un problema" });
    await expect(reportDialog).toBeVisible();
    const commentField = page.getByLabel("¿Qué error detectaste? (opcional)");
    await expect(commentField).toBeFocused();
    await page.keyboard.press("Shift+Tab");
    await expect(reportDialog.getByRole("button", { name: "Guardar reporte" })).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(commentField).toBeFocused();
    await reportDialog.getByRole("button", { name: "Cancelar" }).click();
    expect(reportCalls).toBe(0);

    await reportButton.click();
    await page.getByLabel("¿Qué error detectaste? (opcional)").fill("La segunda nota está mal.");
    await page.getByRole("button", { name: "Guardar reporte" }).click();
    await expect(page.getByText(/Reporte guardado localmente para revisión/)).toBeVisible();
    expect(reportCalls).toBe(1);
    expect(reportBody).toContain('name="image"');
    expect(reportBody).toContain('name="model_output"');
    expect(reportBody).toContain('name="recognized_abc"');
    expect(reportBody).toContain("La segunda nota está mal.");
  });

  test("registro, login, logout y acceso anónimo a rutas protegidas", async ({ page }) => {
    const token = uniqueToken();
    const name = `Usuario ${token}`;
    const email = `e2e-${token}@example.com`;
    const password = "secret-pass-123";

    await page.goto("/register");
    await page.getByLabel("Nombre *").fill(name);
    await page.getByLabel("Correo electrónico *").fill(email);
    await page.getByLabel("Contraseña *").fill(password);
    await page.getByRole("button", { name: "Crear cuenta" }).click();

    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: /Qué bueno verte/i })).toBeVisible();

    await page.getByRole("button", { name: /Cerrar sesión/i }).click();
    await expect(page.getByRole("link", { name: /Iniciar sesión/i })).toBeVisible();

    await page.goto("/profile");
    await expect(page.getByRole("heading", { name: /Inicia sesión/i })).toBeVisible();

    await page.goto("/login");
    await page.getByLabel("Correo electrónico *").fill(email);
    await page.getByLabel("Contraseña *").fill(password);
    await page.getByRole("button", { name: /Iniciar sesión/i }).click();
    await expect(page).toHaveURL(/\/$/);
    await page.getByRole("button", { name: /Cerrar sesión/i }).click();
    await expect(page.getByRole("link", { name: /Iniciar sesión/i })).toBeVisible();
  });

  test("publicación con detalle y visualización en el feed", async ({ page }) => {
    await registerUser(page);
    const title = `Partitura ${uniqueToken()}`;

    await publishScore(page, title);
    await expect(page.getByRole("heading", { name: title })).toHaveCount(2);
    await page.getByRole("link", { name: /Ver partitura/i }).first().click();
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(page.getByText("Idea creada por la prueba E2E.")).toBeVisible();
    await expect(page).toHaveURL(/\/scores\/\d+\/?$/);

    await page.getByRole("button", { name: /Me gusta/i }).click();
    await expect(page.getByText(/Te gusta|Me gusta/i)).toBeVisible();
  });

  test("edición de una partitura del propietario", async ({ page }) => {
    await registerUser(page);
    const beforeTitle = `Editar antes ${uniqueToken()}`;
    const afterTitle = `Editar después ${uniqueToken()}`;

    await publishScore(page, beforeTitle);
    await page.getByRole("link", { name: /Ver partitura/i }).first().click();
    await page.getByRole("link", { name: "Editar" }).click();

    await page.getByLabel("Título *").fill(afterTitle);
    await page.getByRole("button", { name: /Guardar cambios/i }).click();

    await expect(page.getByRole("heading", { name: afterTitle })).toBeVisible();
    await expect(page).toHaveURL(/\/scores\/\d+\/?$/);
  });

  test("report button appears on edit after image recognition", async ({ page }) => {
    await registerUser(page);
    await publishScore(page, `Editar con imagen ${uniqueToken()}`);
    await page.getByRole("link", { name: /Ver partitura/i }).first().click();
    await page.getByRole("link", { name: "Editar" }).click();
    await expect(page.getByRole("button", { name: "Reportar un problema" })).toHaveCount(0);
    await page.route("**/api/v1/scores/recognize-image/", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          abc: "X:1\nT:Foto editada\nM:4/4\nL:1/4\nK:C\nC D E F |",
          request_id: "edit-request-1",
          model_output: { predictions: [] },
        }),
      });
    });
    const image = Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l3sAAAAASUVORK5CYII=",
      "base64",
    );
    await page.locator('input[accept="image/jpeg,image/png,image/webp"]').setInputFiles({
      name: "score.png",
      mimeType: "image/png",
      buffer: image,
    });
    await page.getByRole("button", { name: "Confirmar y procesar" }).click();
    await expect(page.getByLabel("Tu partitura *")).toHaveValue(/Foto editada/);
    await expect(page.getByRole("button", { name: "Reportar un problema" })).toBeVisible();
  });

  test("eliminación de una partitura del propietario", async ({ page }) => {
    await registerUser(page);
    const title = `Eliminar ${uniqueToken()}`;

    await publishScore(page, title);
    await page.getByRole("link", { name: /Ver partitura/i }).first().click();
    page.once("dialog", (dialog) => dialog.accept());
    await page.getByRole("button", { name: "Eliminar" }).click();

    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByText(title)).not.toBeVisible();
  });

  test("publicación y acceso anónimo a una ruta protegida", async ({ page }) => {
    const user = await registerUser(page);
    const title = `Anónimo ${uniqueToken()}`;

    await publishScore(page, title);
    await page.getByRole("button", { name: /Cerrar sesión/i }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.locator('header a[href="/login"]')).toBeVisible();
    await page.goto("/scores/new");
    await expect(page).toHaveURL(/\/scores\/new\/?$/);
    await expect(page.getByRole("heading", { name: /Inicia sesión/i })).toBeVisible();

    await page.goto("/login");
    await page.getByLabel("Correo electrónico *").fill(user.email);
    await page.getByLabel("Contraseña *").fill(user.password);
    await page.getByRole("button", { name: /Iniciar sesión/i }).click();
    await expect(page).toHaveURL(/\/$/);
  });
});

// MVP 2 (P07 v2.0): UI states of the voice/audio features without calling any provider
// (no ElevenLabs, Gemini, microphone or AI model download is triggered).
async function publishAbcScore(page: Page, title: string) {
  await page.goto("/scores/new");
  await page.getByLabel("Título *").fill(title);
  await page.getByLabel("Instrumento *").selectOption("Violín");
  await page.getByLabel("Descripción *").fill("Partitura ABC creada por la prueba E2E.");
  await page.getByRole("button", { name: /Notación ABC/i }).click();
  await page.getByLabel("Tu partitura *").fill("X:1\nT:Escala\nM:4/4\nL:1/4\nK:C\nC D E F | G A B c |");
  await page.getByRole("button", { name: /Crear partitura/i }).click();
  await expect(page).toHaveURL(/\/$/);
}

async function openScore(page: Page, title: string) {
  await page.goto("/");
  const card = page.locator("article.post-card", { hasText: title }).first();
  await card.getByRole("link", { name: /Ver partitura/i }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
}

test.describe("Notara E2E — MVP 2", () => {
  test("panel de escucha, instrumentos con IA y tutor en una partitura ABC", async ({ page }) => {
    await registerUser(page);
    const title = `ABC ${uniqueToken()}`;
    await publishAbcScore(page, title);
    await openScore(page, title);

    await expect(page.getByRole("heading", { name: "Escuchar la partitura" })).toBeVisible();
    for (const name of ["Piano", "Guitarra", "Violín", "Flauta", "Trompeta", "Saxofón"]) {
      await expect(page.getByRole("button", { name: `Reproducir ${name}` })).toBeEnabled();
    }
    await expect(page.locator(".instrument-button .ai-badge")).toHaveCount(4);
    await expect(page.getByRole("button", { name: "Reproducir Violín" })).toHaveClass(/selected/);
    await expect(page.getByRole("button", { name: /Descargar solfeo \(MP3\)/ })).toBeDisabled();
    await expect(page.getByText("Genera primero el solfeo para descargarlo.")).toBeVisible();

    await page.getByRole("button", { name: /Preguntar al tutor/ }).click();
    await expect(page.getByText(/se envían a Google Gemini/)).toBeVisible();
    await expect(page.getByRole("button", { name: /Hablar con el tutor/ })).toBeVisible();
    await expect(page.getByText("Respuestas generadas por IA; pueden contener errores.")).toBeVisible();
  });

  test("partitura de texto: escucha desactivada y dictado bloqueado al editar", async ({ page }) => {
    await registerUser(page);
    const title = `Texto ${uniqueToken()}`;
    await publishScore(page, title);
    await openScore(page, title);

    await expect(page.getByText("Disponible solo para partituras en ABC").first()).toBeVisible();
    await expect(page.getByRole("button", { name: "Reproducir Piano" })).toBeDisabled();
    await expect(page.getByRole("button", { name: /Escuchar Solfeo/ })).toBeDisabled();

    await page.getByRole("link", { name: "Editar" }).click();
    await expect(page.getByRole("heading", { name: "Dictar por voz" })).toBeVisible();
    await expect(page.getByText(/El dictado solo se añade a partituras en ABC/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Dictar" })).toBeDisabled();
    await expect(page.getByRole("button", { name: "Cargar archivo .abc" })).toBeVisible();
  });

  test("el comentario de voz solo aparece en partituras de otros usuarios", async ({ page }) => {
    await registerUser(page);
    const title = `Ajena ${uniqueToken()}`;
    await publishAbcScore(page, title);
    await openScore(page, title);
    await expect(page.getByRole("heading", { name: "Comentar con voz" })).toHaveCount(0);

    await page.getByRole("button", { name: /Cerrar sesión/i }).click();
    await registerUser(page);
    await openScore(page, title);
    await expect(page.getByRole("heading", { name: "Comentar con voz" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Grabar comentario" })).toBeVisible();
  });
});
