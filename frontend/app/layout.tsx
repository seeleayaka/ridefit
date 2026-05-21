import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RideFit AI",
  description: "Bike riding posture analysis system.",
  icons: {
    icon: "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23176b55'/%3E%3Cpath d='M18 44a8 8 0 1 0 0-16 8 8 0 0 0 0 16Zm28 0a8 8 0 1 0 0-16 8 8 0 0 0 0 16Z' fill='none' stroke='white' stroke-width='5'/%3E%3Cpath d='M18 36h12l7-14h8M30 36l-7-16h9m5 2 9 14' fill='none' stroke='white' stroke-width='5' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E",
  },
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
