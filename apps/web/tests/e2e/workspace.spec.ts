import { expect, test, type Page } from "@playwright/test";

import { mockCredentialsSignIn } from "./auth-fixture";

type E2EBusiness = {
  id: string;
  name: string;
  sector_id: string;
  stage: "idea" | "running";
  location: string;
  currency: string;
  archived_at: null;
};

const sectors = [
  {
    id: "restaurant_cafe",
    names: {
      en: "Restaurant or cafe",
      ru: "Ресторан или кафе",
      uz: "Restoran yoki kafe"
    }
  },
  {
    id: "generic_other",
    names: { en: "Other business", ru: "Другой бизнес", uz: "Boshqa biznes" }
  }
];

async function installFakeAIProvider(page: Page) {
  const conversationId = "c207bd06-d14f-4429-8ed6-7dc5fd507051";
  let chatRequest: Record<string, unknown> | undefined;
  await page.route("**/api/chat/stream", async (route) => {
    chatRequest = route.request().postDataJSON() as Record<string, unknown>;
    const body = [
      `event: metadata\ndata: ${JSON.stringify({
        conversation_id: conversationId,
        intent: "general",
        sources: []
      })}\n\n`,
      `event: tool_result\ndata: ${JSON.stringify({
        tool_name: "export_accounting_summary",
        result: {
          ok: true,
          content_type: "text/csv",
          filename: "accounting-summary.csv",
          content: "metric,value\nrevenue,0"
        }
      })}\n\n`,
      'data: {"text":"I prepared the requested accounting summary."}\n\n'
    ].join("");
    await route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      body
    });
  });
  return () => chatRequest;
}

function emptyDashboardItem(business: E2EBusiness) {
  return {
    business_id: business.id,
    business_name: business.name,
    sector_id: business.sector_id,
    currency: business.currency,
    actuals: {
      start_month: "2025-11",
      end_date: "2026-10-31",
      revenue: null,
      expenses: null,
      profit: null,
      months: []
    },
    forecast: {
      months: null,
      source: null,
      revenue_growth_percent: null
    },
    charts: {
      forecast: null,
      actuals: [],
      startup_budget: {
        capex_share_percent: null,
        other_share_percent: null
      }
    },
    startup_budget: {
      total: null,
      equipment_and_capex: null,
      other: null
    },
    break_even_revenue: null,
    loans: {
      principal: null,
      monthly_payment: null,
      annual_debt_service: null
    },
    health: {
      score: null,
      status: "insufficient_data",
      market_size: { value: null, source: null, verified: false },
      risk: "not_assessed",
      profitability: null,
      benchmark_verified: null,
      benchmark_source: null,
      ring_dash_offset_percent: null,
      missing_fields: ["cash_balance"]
    },
    missing_fields: [
      "actual_income",
      "actual_expenses",
      "revenue_forecast",
      "startup_budget_split",
      "health_score",
      "risk_assessment"
    ],
    formulas: {}
  };
}

async function installWorkspaceApiMocks(page: Page) {
  const businesses: E2EBusiness[] = [];
  let nextBusinessId = 1;
  await page.route("**/api/register", async (route) => {
    await route.fulfill({
      status: 201,
      contentType: "application/json",
      body: JSON.stringify({ message: "registered" })
    });
  });
  await page.route("**/api/businesses", async (route) => {
    if (route.request().method() === "GET") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify(businesses)
      });
      return;
    }
    if (route.request().method() === "POST") {
      const payload = route.request().postDataJSON() as {
        name: string;
        sector_id: string;
        stage: "idea" | "running";
      };
      const business: E2EBusiness = {
        id: `e2e-business-${nextBusinessId++}`,
        name: payload.name,
        sector_id: payload.sector_id,
        stage: payload.stage,
        location: "Tashkent",
        currency: "UZS",
        archived_at: null
      };
      businesses.push(business);
      await route.fulfill({
        status: 201,
        contentType: "application/json",
        body: JSON.stringify({ id: business.id })
      });
      return;
    }
    await route.fallback();
  });
  await page.route("**/api/businesses/dashboard", async (route) => {
    const items = businesses.map(emptyDashboardItem);
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        count: items.length,
        items,
        comparison: items.map((item) => ({
          business_id: item.business_id,
          business_name: item.business_name,
          actual_revenue: null,
          width_percent: 0
        }))
      })
    });
  });
  await page.route("**/api/sectors", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(sectors)
    });
  });
  await page.route("**/api/ai/status", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        connected: true,
        provider: "playwright-fake",
        model: "fake-tool-model"
      })
    });
  });
  await page.route("**/api/plans/mine**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ items: [] })
    });
  });
  await page.route("**/api/chat/conversations**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([])
    });
  });
  return businesses;
}

for (const viewportWidth of [375, 1280]) {
  test(`signup, use a fake AI tool, and view two businesses at ${viewportWidth}px`, async ({
    page
  }) => {
    await page.setViewportSize({ width: viewportWidth, height: 900 });
    await mockCredentialsSignIn(page);
    const businesses = await installWorkspaceApiMocks(page);
    const getChatRequest = await installFakeAIProvider(page);

    await page.goto("/en/signup");
    await page.locator("#signup-name").fill("Playwright Owner");
    await page.locator("#signup-email").fill("playwright@example.test");
    await page.locator("#signup-password").fill("TestPassword123!");
    await page.locator('input[type="checkbox"]').check();
    await page.getByRole("button", { name: "Create account" }).click();

    await expect(page).toHaveURL(/\/en\/app$/);
    await page.goto("/en/app/finadvisor");
    await expect(page).toHaveURL(/\/en\/app\/finadvisor$/);
    async function addBusiness(name: string) {
      if (viewportWidth < 1024) {
        await page.getByTestId("workspace-menu-toggle").click();
      }
      await page.getByRole("button", { name: "Add business" }).click();
      const dialog = page.getByRole("dialog", { name: "Add a business" });
      await dialog.getByLabel("Business name").fill(name);
      await dialog.getByRole("radio", { name: "Restaurant or cafe" }).check();
      await dialog.getByRole("button", { name: "Add business" }).click();
      await expect.poll(() => businesses.length).toBe(
        name === "First bakery" ? 1 : 2
      );
      await expect(page.getByText(name).last()).toBeVisible();
      if (
        viewportWidth < 1024 &&
        (await page.getByTestId("workspace-mobile-drawer").count())
      ) {
        await page
          .getByTestId("workspace-mobile-drawer")
          .getByRole("button", { name: "Close workspace menu" })
          .click();
      }
    }

    await addBusiness("First bakery");

    await page.getByRole("textbox", { name: "Your message" }).fill(
      "Export my accounting summary."
    );
    await page.getByRole("button", { name: "Send" }).click();
    await expect(
      page.getByRole("link", { name: "Download CSV" })
    ).toBeVisible();
    expect(getChatRequest()).toMatchObject({
      business_id: "e2e-business-1",
      use_tools: true
    });
    expect(getChatRequest()?.message).toContain("Export my accounting summary.");

    await addBusiness("Second cafe");
    if (viewportWidth < 1024) {
      await page.getByTestId("workspace-menu-toggle").click();
    }
    await page.getByRole("link", { name: "Dashboard" }).click();
    await expect(
      page.getByRole("heading", { name: "Your businesses" })
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "First bakery", level: 3 })
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Second cafe", level: 3 })
    ).toBeVisible();
    expect(businesses.map((business) => business.name)).toEqual([
      "First bakery",
      "Second cafe"
    ]);
  });
}
