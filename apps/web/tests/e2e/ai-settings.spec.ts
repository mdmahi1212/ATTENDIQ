import { expect, test } from "@playwright/test";
import type { Json } from "@/lib/database.types";
import { adminClient, E2E } from "./supabase-admin";
import { signIn } from "./helpers";

let saved: Json | null = null;

test.beforeAll(async () => {
  const { data } = await adminClient().from("settings").select("value").eq("key", "ai_review").maybeSingle();
  saved = data?.value ?? null;
});

test.afterAll(async () => {
  if (saved) await adminClient().from("settings").upsert({ key: "ai_review", value: saved, updated_at: new Date().toISOString() });
});

test("admin switches the AI review to an opencode model", async ({ page }) => {
  await signIn(page, E2E.adminEmail(), E2E.adminPassword(), /\/admin$/);
  await page.goto("/admin/settings");
  const engine = page.getByLabel("AI model");

  await engine.selectOption("ollama|qwen2.5:3b");
  await expect(page.getByText(/Cloud model:/)).toHaveCount(0);

  await engine.selectOption("opencode|opencode/big-pickle");
  await expect(page.getByText(/Cloud model:/)).toBeVisible();
  await page.getByRole("button", { name: "Save AI settings" }).click();
  await expect(page.getByText("AI review settings saved.")).toBeVisible();
  const { data } = await adminClient().from("settings").select("value").eq("key", "ai_review").single();
  expect(data?.value).toMatchObject({ provider: "opencode", model: "opencode/big-pickle" });

  await engine.selectOption("custom");
  await page.getByLabel(/opencode model id/).fill("not-a-model");
  await page.getByRole("button", { name: "Save AI settings" }).click();
  await expect(page.getByText(/opencode model id like/)).toBeVisible();
});
