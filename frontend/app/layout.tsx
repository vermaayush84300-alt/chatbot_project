import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "OpenCrewBot 2.0 | Intelligent Chief of Staff",
  description:
    "Enterprise multi-agent planning, capability-based selection, DAG dependency validation, and human approval workspace.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
