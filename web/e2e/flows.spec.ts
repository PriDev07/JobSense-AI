import { expect, test, type Page, type Route } from "@playwright/test";
import { result, searchResponse } from "../src/test/fixtures";

const API = "http://localhost:8000";
const headers = { "Access-Control-Allow-Origin": "*" };

const json = (route: Route, body: unknown, status = 200) =>
  route.fulfill({ status, headers, json: body });

async function mockApi(page: Page, { delayMs = 0 } = {}) {
  await page.route(`${API}/**`, async (route) => {
    const { pathname, searchParams } = new URL(route.request().url());
    if (delayMs) await new Promise((resolve) => setTimeout(resolve, delayMs));
    if (pathname === "/search") {
      return json(route, { ...searchResponse, mode: searchParams.get("mode") ?? "hybrid" });
    }
    if (pathname === "/jobs/1/similar") return json(route, { results: [] });
    if (pathname === "/jobs/1") {
      return json(route, { ...result, description: "Build APIs.", is_active: true });
    }
    if (pathname === "/eval/results") return json(route, { available: false });
    return json(route, { detail: "not mocked" }, 404);
  });
}

test("search is shareable and survives opening a job", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  await page.getByRole("searchbox", { name: "Search jobs" }).fill("python");
  await expect(page).toHaveURL("/?q=python");

  await page.getByRole("radio", { name: "Keyword" }).click();
  await expect(page).toHaveURL(/mode=keyword/);

  await page.getByRole("link", { name: "Backend Engineer" }).click();
  await expect(page.getByRole("dialog")).toContainText("Build APIs.");
  await page.getByRole("button", { name: "Close" }).click();

  await expect(page).toHaveURL(/q=python&mode=keyword/);
  await expect(page.getByRole("link", { name: "Backend Engineer" })).toBeVisible();
});

test("the slash key focuses search", async ({ page }) => {
  await mockApi(page);
  await page.goto("/");
  // The listener is attached on hydration, so retry until it is there.
  await expect(async () => {
    await page.locator("body").press("/");
    await expect(page.getByRole("searchbox", { name: "Search jobs" })).toBeFocused({
      timeout: 200,
    });
  }).toPass();
});

test("a job link opens a full page", async ({ page }) => {
  await mockApi(page);
  await page.goto("/jobs/1");
  await expect(page.getByRole("heading", { level: 1, name: "Backend Engineer" })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("a slow server is explained", async ({ page }) => {
  await mockApi(page, { delayMs: 6000 });
  await page.goto("/?q=python");
  await expect(page.getByText("The server is waking up")).toBeVisible({ timeout: 5000 });
  await expect(page.getByRole("link", { name: "Backend Engineer" })).toBeVisible({
    timeout: 10_000,
  });
});

test("no evaluation numbers without results", async ({ page }) => {
  await mockApi(page);
  await page.goto("/evaluation");
  await expect(page.getByRole("heading", { name: "Not evaluated yet" })).toBeVisible();
  await expect(page.getByRole("table")).toHaveCount(0);
});

test("theme can be switched and navigation works", async ({ page, isMobile }) => {
  await mockApi(page);
  await page.goto("/");
  const html = page.locator("html");
  const wasDark = (await html.getAttribute("class"))?.includes("dark");
  await page.getByRole("button", { name: "Toggle light or dark theme" }).click();
  await expect(html).toHaveClass(wasDark ? /light/ : /dark/);

  if (isMobile) await page.getByRole("button", { name: "Open menu" }).click();
  await page.getByRole("link", { name: "About" }).click();
  await expect(page.getByRole("heading", { name: "How it works" })).toBeVisible();
});

for (const path of ["/", "/compare", "/match", "/chat", "/evaluation", "/about"]) {
  test(`${path} does not scroll sideways at 360px`, async ({ page }) => {
    await mockApi(page);
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow).toBeLessThanOrEqual(0);
  });
}
