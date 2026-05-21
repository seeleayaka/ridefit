import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RideFit AI",
  description: "Bike riding posture analysis system.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
