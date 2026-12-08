import type { Metadata } from "next";
import { Be_Vietnam_Pro } from "next/font/google";
import "./globals.css";
import { Header } from "@/components/Header";
import { CandidateChatWidget } from "@/components/CandidateChatWidget";

const beVietnam = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-be-vietnam",
});

export const metadata: Metadata = {
  title: "Cổng xét tuyển học bạ – Trường Đại học Mỏ - Địa chất (MDA)",
  description:
    "Hệ thống đăng ký xét tuyển học bạ THPT trực tuyến Trường Đại học Mỏ - Địa chất (mã trường MDA)",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="vi" className={beVietnam.variable}>
      <body className="min-h-screen flex flex-col font-sans antialiased">
        <Header />
        <main className="flex-1">{children}</main>
        <CandidateChatWidget />
      </body>
    </html>
  );
}
