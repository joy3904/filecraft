import type { Metadata } from "next";
import { Inter, Instrument_Serif } from "next/font/google";
import "./globals.css";
import { Navbar } from "@/components/Navbar";
import { FooterAds } from "@/components/FooterAds";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const instrumentSerif = Instrument_Serif({
  subsets: ["latin"],
  weight: "400",
  style: ["normal", "italic"],
  variable: "--font-instrument-serif",
  display: "swap",
});

export const metadata: Metadata = {
  title: "FileCraft | Photo, Signature & Document Preparation Platform",
  description:
    "Precision pixel dimensions, honest KB/MB file-size targeting, clean PDF merging & splitting, and zero-safe Excel/CSV conversion.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`dark ${inter.variable} ${instrumentSerif.variable}`}>
      <body className="font-sans min-h-screen flex flex-col selection:bg-[#b8232e] selection:text-white">
        <div className="grain-overlay" aria-hidden="true" />
        <Navbar />
        <main className="flex-1">{children}</main>
        <FooterAds />
      </body>
    </html>
  );
}
