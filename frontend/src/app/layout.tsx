import type { Metadata } from "next";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import "./globals.css";
import { Providers } from "./providers";
import { ThemeToggle, themeInitScript } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = {
  title: "Warden Crash Testing Lab — Agent Reliability & Compliance Tester",
  description: "Independent pre-deployment reliability and compliance testing for AI agents.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className="min-h-screen font-sans antialiased">
        <Providers>
          <header className="sticky top-0 z-20 border-b bg-background/80 backdrop-blur">
            <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3">
              <Link href="/" className="flex items-center gap-2 font-semibold">
                <ShieldCheck className="h-5 w-5 text-primary" />
                Warden Crash Testing Lab
              </Link>
              <nav className="flex items-center gap-1.5 text-sm">
                <Button asChild variant="ghost" size="sm">
                  <Link href="/onboarding">New test</Link>
                </Button>
                <ThemeToggle />
              </nav>
            </div>
          </header>
          <main className="mx-auto max-w-6xl px-5 py-8">{children}</main>
        </Providers>
      </body>
    </html>
  );
}
