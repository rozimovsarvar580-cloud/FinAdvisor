import { getTranslations } from "next-intl/server";

export default async function WeeklyDigestUnsubscribePage({
  params,
  searchParams
}: {
  params: { locale: string };
  searchParams: { token?: string | string[] };
}) {
  const t = await getTranslations({
    locale: params.locale,
    namespace: "weeklyDigest"
  });
  const token = typeof searchParams.token === "string" ? searchParams.token : "";
  let success = false;
  if (token) {
    const apiUrl = process.env.FINADVISOR_API_URL ?? "http://127.0.0.1:8000";
    try {
      const response = await fetch(
        `${apiUrl}/weekly-digest/unsubscribe?token=${encodeURIComponent(token)}`,
        { cache: "no-store" }
      );
      success = response.ok;
    } catch (error) {
      if (!(error instanceof TypeError)) throw error;
    }
  }

  return (
    <main className="mx-auto max-w-xl px-4 py-12">
      <section className="rounded-xl border border-border bg-card p-6 text-card-foreground shadow-sm">
        <h1 className="text-2xl font-semibold">{t("unsubscribeTitle")}</h1>
        <p
          className={`mt-4 text-sm ${success ? "text-primary" : "text-destructive"}`}
          role={success ? "status" : "alert"}
        >
          {success ? t("unsubscribeSuccess") : t("unsubscribeError")}
        </p>
      </section>
    </main>
  );
}
