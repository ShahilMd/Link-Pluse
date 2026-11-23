import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "LinkPulse — links that open the app",
  description:
    "Short links that open the right app, one page for everything you share, and analytics you can read.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
