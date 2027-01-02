import type { Metadata } from "next";
import { Anek_Latin, Mukta } from "next/font/google";

import { AppHeader } from "@/components/app-header";
import { WakingUpNotice } from "@/components/waking-up-notice";

import "./globals.css";
import { Providers } from "./providers";

// Fonts are downloaded at build time and served from our own domain (no request to Google
// from the visitor's browser). Each sets a CSS variable that the design tokens use.
const anekLatin = Anek_Latin({
  subsets: ["latin"],
  variable: "--font-anek-latin", // variable font: any weight 100–800, incl. 650
});

const mukta = Mukta({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"], // not a variable font: list the weights we use
  variable: "--font-mukta",
});

export const metadata: Metadata = {
  title: "Safarnaksha",
  description: "Deep AI travel planner for Indian travellers.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      data-theme="light"
      className={`${anekLatin.variable} ${mukta.variable} h-full antialiased`}
    >
      <body className="flex min-h-full flex-col">
        <Providers>
          <AppHeader />
          <WakingUpNotice />
          {children}
        </Providers>
      </body>
    </html>
  );
}
