import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Dialectica – Republic Knowledge Graph",
  description: "Interactive concept graph of Plato's Republic."
};

export default function RootLayout({
  children
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-gradient-to-b from-slate-950 via-slate-900 to-slate-950">
        {children}
      </body>
    </html>
  );
}

