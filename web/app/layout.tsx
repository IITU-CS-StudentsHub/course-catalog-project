import type { Metadata, Viewport } from "next";
import "@fontsource-variable/source-sans-3";

import SiteFooter from "@/components/SiteFooter";
import SiteHeader from "@/components/SiteHeader";
import { getOptionalUser } from "@/lib/dal";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "CourseCatalog — learn with university courses", template: "%s | CourseCatalog" },
  description: "Browse university courses, enroll for free and learn with video lessons at your own pace.",
};

export const viewport: Viewport = { themeColor: "#0056d2" };

// Every page is rendered per request: the CSP nonce from proxy.ts is applied to Next.js scripts (SEC-06).
export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const user = await getOptionalUser().catch(() => null);

  return (
    <html lang="en">
      <body className="flex min-h-screen flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-white focus:px-4 focus:py-2 focus:font-semibold focus:shadow-lg"
        >
          Skip to content
        </a>
        <SiteHeader user={user ? {
          email: user.email, role: user.role, name: user.name, hasStudentProfile: user.studentId !== null,
        } : null} />
        <main id="main" className="flex-1 pb-16">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
