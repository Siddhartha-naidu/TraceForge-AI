import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TraceForge AI — Socratic Guided Debugging & Verification Platform",
  description:
    "Don't just hand over the fix. Guide developers to discover and prove it themselves.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-transparent text-zinc-100 antialiased selection:bg-indigo-500/30 selection:text-indigo-200">
        {children}
      </body>
    </html>
  );
}
