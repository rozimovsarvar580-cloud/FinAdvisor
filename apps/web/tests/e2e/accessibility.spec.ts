import axe from "axe-core";
import { expect, test, type Page } from "@playwright/test";

<<<<<<< HEAD
import { installAuthenticatedSession } from "./auth-session";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

const publicPages = [
  {
    name: "landing",
    path: "/en",
    heading: "Run your business with confidence and clear numbers"
  },
  {
    name: "pricing",
    path: "/en/pricing",
    heading: "Planning tools that fit your business"
  },
  {
    name: "login",
    path: "/en/login",
    heading: "Log in to your account"
  },
  { name: "signup", path: "/en/signup", heading: "Create an account" }
];

async function openAccessiblePage(page: Page, path: string) {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(path);
}

for (const { name, path, heading } of publicPages) {
  test(`${name} page has no serious accessibility violations`, async ({
    page
  }) => {
    await openAccessiblePage(page, path);
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
    await page.addScriptTag({ content: axe.source });

    const violations = await page.evaluate(async () => {
      const results = await window.axe.run(document, {
        runOnly: {
          type: "tag",
          values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
        }
      });
      return results.violations.filter(
        (violation) =>
          violation.impact === "critical" || violation.impact === "serious"
      );
    });

    expect(violations, JSON.stringify(violations, null, 2)).toEqual([]);
  });
}

test("wizard has no serious accessibility violations", async ({ page }) => {
  await installAuthenticatedSession(page);
  await openAccessiblePage(page, "/en/app/finadvisor");
  await expect(page.getByRole("tab").first()).toBeVisible();
  await page.addScriptTag({ content: axe.source });

  const violations = await page.evaluate(async () => {
    const results = await window.axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]
      }
    });
    return results.violations.filter(
      (violation) =>
        violation.impact === "critical" || violation.impact === "serious"
    );
  });

  expect(violations, JSON.stringify(violations, null, 2)).toEqual([]);
});

test("signup controls follow a logical keyboard focus order", async ({
  page
}) => {
  await openAccessiblePage(page, "/en/signup");
  const name = page.locator("#signup-name");
  const email = page.getByLabel("Email");
  const password = page.locator("#signup-password");
  const passwordVisibility = password.locator("xpath=..").getByRole("button");
  const role = page.getByLabel("Account type");
  const consent = page.locator('input[type="checkbox"]');

  await name.focus();
  await page.keyboard.press("Tab");
  await expect(email).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(password).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(passwordVisibility).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(role).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(consent).toBeFocused();
});

test("workspace tabs support vertical arrow-key navigation", async ({
  page
}) => {
  await installAuthenticatedSession(page);
  await openAccessiblePage(page, "/en/app/finadvisor");
  const tabs = page.getByRole("tab");
  const firstTab = tabs.nth(0);
  const secondTab = tabs.nth(1);
=======
import { installAuthenticatedSession } from "./auth-fixture";

interface AxeViolation {
  id: string;
  help: string;
  impact: string | null;
  nodes: Array<{ failureSummary?: string; html: string; target: string[] }>;
}

interface AxeFinding {
  id: string;
  impact: string | null;
  help: string;
  nodes: Array<{
    failureSummary?: string;
    html: string;
    target: string[];
  }>;
  page: string;
}

declare global {
  interface Window {
    axe: {
      run: (context: Document) => Promise<{ violations: AxeViolation[] }>;
    };
  }
}

async function expectNoSeriousAxeViolations(
  page: Page,
  pageName: string
): Promise<AxeFinding[]> {
  await page.evaluate(async () => {
    const activeAnimations = document
      .getAnimations()
      .filter(
        (animation) =>
          animation.effect?.getTiming().iterations !== Number.POSITIVE_INFINITY
      );
    await Promise.all(
      activeAnimations.map((animation) =>
        animation.finished.catch(() => undefined)
      )
    );
  });
  await page.addScriptTag({ content: axe.source });
  const violations = await page.evaluate(async () => {
    const results = await window.axe.run(document);
    return results.violations
      .filter(
        (violation) =>
          violation.impact === "serious" || violation.impact === "critical"
      )
      .map((violation) => ({
        id: violation.id,
        impact: violation.impact,
        help: violation.help,
        nodes: violation.nodes.map((node) => ({
          target: node.target,
          failureSummary: node.failureSummary,
          html: node.html
        }))
      }));
  });

  return violations.map((violation) => ({ ...violation, page: pageName }));
}

test("landing, pricing, login, signup, and wizard have no serious axe violations", async ({
  page
}) => {
  const findings: AxeFinding[] = [];
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const route of ["/en", "/en/pricing", "/en/login", "/en/signup"]) {
    await page.goto(route);
    await expect(page.locator("main")).toBeVisible();
    findings.push(...(await expectNoSeriousAxeViolations(page, route)));
  }

  await installAuthenticatedSession(page);
  await page.goto("/en/app/finadvisor");
  await expect(
    page.getByRole("heading", { name: "Create a business plan" })
  ).toBeVisible();
  findings.push(
    ...(await expectNoSeriousAxeViolations(page, "/en/app/finadvisor"))
  );
  expect(findings, "Target pages have serious axe violations").toEqual([]);
});

test("signup controls follow a predictable keyboard focus order", async ({
  page
}) => {
  await page.goto("/en/signup");
  const focusOrder = [
    "#signup-email",
    "#signup-password",
    'button[aria-label="Show password"]',
    "#signup-role",
    'form input[type="checkbox"]',
    'form a[href$="/terms"]',
    'form a[href$="/privacy"]',
    'form button[type="submit"]'
  ];

  await page.locator("#signup-name").focus();
  for (const selector of focusOrder) {
    await page.keyboard.press("Tab");
    await expect(page.locator(selector)).toBeFocused();
  }
});

test("workspace tabs support vertical arrow and boundary-key navigation", async ({
  page
}) => {
  await installAuthenticatedSession(page);
  await page.goto("/en/app/finadvisor");

  const tabs = page.getByRole("tab");
  const firstTab = tabs.first();
  const secondTab = tabs.nth(1);
  const lastTab = tabs.last();
>>>>>>> loop/work

  await firstTab.focus();
  await page.keyboard.press("ArrowDown");
  await expect(secondTab).toBeFocused();
  await expect(secondTab).toHaveAttribute("aria-selected", "true");

  await page.keyboard.press("ArrowUp");
  await expect(firstTab).toBeFocused();
  await expect(firstTab).toHaveAttribute("aria-selected", "true");
<<<<<<< HEAD
=======

  await page.keyboard.press("End");
  await expect(lastTab).toBeFocused();
  await expect(lastTab).toHaveAttribute("aria-selected", "true");

  await page.keyboard.press("Home");
  await expect(firstTab).toBeFocused();
  await expect(firstTab).toHaveAttribute("aria-selected", "true");
>>>>>>> loop/work
});
