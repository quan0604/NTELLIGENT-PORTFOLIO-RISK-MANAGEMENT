import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";

type ViewInventory = {
  headings: string[];
  buttons: string[];
  fields: string[];
  columns: string[];
  classes: string[];
  errors: string[];
};

const inventoryPath = fileURLToPath(new URL("../../docs/superpowers/thiet-ke/chuan/kiem-ke.json", import.meta.url));
const inventory = JSON.parse(readFileSync(inventoryPath, "utf8")) as Record<string, ViewInventory>;

export const VIEW_SETUP: Record<string, (page: Page) => Promise<void>> = {};

test("parity inventory exposes fixed labels and class lists", () => {
  expect(Object.keys(inventory).length).toBeGreaterThan(0);
  for (const view of Object.values(inventory)) {
    expect(view.headings).toBeDefined();
    expect(view.buttons).toBeDefined();
    expect(view.fields).toBeDefined();
    expect(view.columns).toBeDefined();
    expect(view.classes).toBeDefined();
    expect(view.errors).toBeDefined();
  }
  expect(Object.keys(VIEW_SETUP).every((viewName) => viewName in inventory)).toBe(true);
});

for (const [viewName, setup] of Object.entries(VIEW_SETUP)) {
  const expected = inventory[viewName];
  test(`${viewName} matches inventoried labels and classes`, async ({ page }) => {
    await setup(page);

    for (const label of [...expected.headings, ...expected.buttons, ...expected.fields, ...expected.columns, ...expected.errors]) {
      await expect(page.getByText(label, { exact: true }).first()).toBeVisible();
    }
    for (const className of expected.classes) {
      await expect(page.locator(`.${className}`).first()).toHaveCount(1);
    }
  });
}
