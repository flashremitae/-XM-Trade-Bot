import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "XM Trade Bot | Private Demo Dashboard",
  description: "Private, demo-only XM market monitoring and trade management dashboard.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
