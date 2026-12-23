import type { Metadata } from "next";
import "./globals.css";
import SplashScreen from "./splash-screen";

export const metadata: Metadata = {
  title: "DXB Signals | Market Analysis Platform",
  description: "DXB Signals provides market charts, technical analysis and structured trading setups across supported markets.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body><SplashScreen />{children}</body></html>;
}
