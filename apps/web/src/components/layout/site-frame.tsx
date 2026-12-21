"use client";

import type { ReactNode } from "react";
import { usePathname } from "next/navigation";

import { Footer } from "@/components/layout/footer";
import { Header } from "@/components/layout/header";
import { isProductRoutePath } from "@/lib/product-route";

export function SiteFrame({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const isProductRoute = isProductRoutePath(pathname);

  return (
    <>
      <Header />
      <div className={isProductRoute ? "min-h-screen lg:ml-60" : ""}>
        {children}
        <Footer />
      </div>
    </>
  );
}
