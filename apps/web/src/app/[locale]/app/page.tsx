"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useSession } from "next-auth/react";
import { z } from "zod";

const businessesSchema = z.array(
  z.object({
    id: z.string().min(1),
    archived_at: z.string().nullable().optional()
  })
);

export default function AppIndexClient({ params }: { params: { locale: string } }) {
  const { locale } = params;
  const router = useRouter();
  const { data: session, status } = useSession();

  useEffect(() => {
    if (status === "loading") return;

    if (status === "authenticated" && session?.needsRole === true) {
      router.replace(`/${locale}/onboarding/role`);
      return;
    }

    const role = status === "authenticated" ? session?.user.role : undefined;
    const destination =
      role === "tadbirkor"
        ? "/app/home"
        : role === "buxgalter"
          ? "/accounting"
        : role === "investor"
          ? "/investors"
          : role === "admin"
            ? "/admin"
            : "/app/finadvisor";

    if (role !== "tadbirkor") {
      router.replace(`/${locale}${destination}`);
      return;
    }

    const controller = new AbortController();
    const onboardingUrl = `/${locale}/onboarding/business`;
    if (!session?.accessToken) {
      router.replace(onboardingUrl);
      return;
    }
    void fetch("/api/businesses", {
      headers: { Authorization: `Bearer ${session.accessToken}` },
      cache: "no-store",
      signal: controller.signal
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("businesses_load_failed");
        const parsed = businessesSchema.safeParse(await response.json());
        if (!parsed.success) throw new Error("businesses_response_invalid");
        const hasActiveBusiness = parsed.data.some(
          (business) => !business.archived_at
        );
        router.replace(
          `/${locale}${hasActiveBusiness ? destination : "/onboarding/business"}`
        );
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        router.replace(onboardingUrl);
      });

    return () => controller.abort();
  }, [locale, router, session, status]);

  return null;
}
