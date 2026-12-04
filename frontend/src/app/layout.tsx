import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TraceForge AI — Autonomous Bug Investigation & Verified Code Repair",
  description:
    "Don't just fix the bug. Prove why it was broken. End-to-end 7-stage autonomous root-cause analysis and verified Python code repair.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#09090b] text-zinc-100 antialiased selection:bg-indigo-500/30 selection:text-indigo-200">
        {children}
      </body>
    </html>
  );
}
