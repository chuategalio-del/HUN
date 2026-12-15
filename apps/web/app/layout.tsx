import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "HUN — Hypothetical Universe Network",
  description: "An AI-first universe for building, creating, and operating digital products.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
