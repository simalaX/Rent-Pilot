import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Pay your rent · RentPilot",
  robots: { index: false, follow: false, nocache: true },
  referrer: "no-referrer",
};

export default function PayLayout({ children }: { children: ReactNode }) {
  return <>{children}</>;
}
