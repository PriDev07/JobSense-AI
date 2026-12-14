import { GeistSans } from "geist/font/sans";
import type { Metadata, Viewport } from "next";
import { SpeedInsights } from "@vercel/speed-insights/next";
import { Header } from "@/components/shell/header";
import { Providers } from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000"),
  title: { default: "JobSense: hybrid job search", template: "%s · JobSense" },
  description:
    "Search real job postings by keyword, by meaning or both, match them to your profile and chat with an assistant that remembers your preferences.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#fcfcfc" },
    { media: "(prefers-color-scheme: dark)", color: "#0c0c0e" },
  ],
};

export default function RootLayout({
  children,
  sheet,
}: {
  children: React.ReactNode;
  sheet: React.ReactNode;
}) {
  return (
    <html lang="en" className={GeistSans.variable} suppressHydrationWarning>
      <body>
        <Providers>
          <a
            href="#main"
            className="bg-primary text-primary-foreground sr-only z-50 rounded-md px-4 py-3 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
          >
            Skip to content
          </a>
          <Header />
          <main id="main" className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
            {children}
          </main>
          {sheet}
        </Providers>
        <SpeedInsights />
      </body>
    </html>
  );
}
