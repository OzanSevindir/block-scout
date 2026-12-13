// Fonts for the two candidate directions. Self-hosted by next/font; the picked direction's
// fonts move to app/layout.tsx in R3 and the other pair is deleted.
import { DM_Mono, Funnel_Display, Funnel_Sans, Outfit, Work_Sans } from "next/font/google";

// Direction A (ui-ux-pro-max): Outfit / Work Sans
const outfit = Outfit({ subsets: ["latin"], variable: "--font-outfit" });
const workSans = Work_Sans({ subsets: ["latin"], variable: "--font-work-sans" });

// Direction B (taste-skill): Funnel Display / Funnel Sans + DM Mono
const funnelDisplay = Funnel_Display({ subsets: ["latin"], variable: "--font-funnel-display" });
const funnelSans = Funnel_Sans({ subsets: ["latin"], variable: "--font-funnel-sans" });
const dmMono = DM_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-dm-mono" });

export const fontsA = `${outfit.variable} ${workSans.variable}`;
export const fontsB = `${funnelDisplay.variable} ${funnelSans.variable} ${dmMono.variable}`;
