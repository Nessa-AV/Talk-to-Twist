import type { Metadata } from "next";
import Link from "next/link";
import { Fraunces, Inter } from "next/font/google";
import "./globals.css";
import { SiteHeader } from "@/components/SiteHeader";
import { AuthProvider } from "@/context/AuthContext";

const inter = Inter({
  subsets: ["latin", "latin-ext"], // latin-ext includes IPA symbols
  variable: "--font-inter",
  display: "swap",
});
const fraunces = Fraunces({
  subsets: ["latin"],
  variable: "--font-fraunces",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "Talk to Twist: practice English pronunciation",
    template: "%s · Talk to Twist",
  },
  icons: { icon: "/talk%202.svg" },
  description:
    "Practice English pronunciation with tongue twisters. Record yourself and see which words the speech recognizer caught.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body
        className={`${inter.variable} ${fraunces.variable} min-h-screen bg-paper font-sans text-ink antialiased`}
      >
        <a href="#main" className="skip-link">
          Skip to content
        </a>
        <AuthProvider>
          <SiteHeader />
          <main id="main" className="mx-auto w-full max-w-5xl px-5 py-10 sm:py-14">
            {children}
          </main>
        </AuthProvider>
        <footer className="border-t border-line">
          <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-5 py-6 text-sm text-ink-soft">
            <p>Recordings are analyzed and not stored.</p>
            <Link href="/privacy" className="underline hover:text-ink">
              Privacy Policy
            </Link>
          </div>
        </footer>
      </body>
    </html>
  );
}