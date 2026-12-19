import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "XM Trading Signals | Market Analysis Membership",
  description: "XM market analysis, live chart workspaces and structured trading signals for authorised monthly subscribers.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
