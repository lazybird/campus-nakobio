import { loadFont as loadPlayfair } from "@remotion/google-fonts/PlayfairDisplay";
import { loadFont as loadQuicksand } from "@remotion/google-fonts/Quicksand";

const playfair = loadPlayfair("normal", { weights: ["600", "700"], subsets: ["latin"] });
const quicksand = loadQuicksand("normal", { weights: ["400", "500", "600", "700"], subsets: ["latin"] });

/**
 * Charte graphique Nakôbio (synchronisée avec src/styles/design-system/tokens.css)
 */
export const THEME = {
  colors: {
    surface: "#FFFDF6",
    surfaceCard: "#FFFFFF",
    surfaceSunken: "#F4EED8",
    surfaceMuted: "#F8F5EC",
    ink: "#1B2318",
    inkSoft: "#43492F",
    inkFaint: "#6B684E",
    inkInverted: "#FFFDF6",
    primary: "#2F4A34",
    primaryLight: "#416749",
    primaryDark: "#1E3324",
    secondary: "#C86832",
    accent: "#E0A030",
    border: "rgba(27, 35, 24, 0.12)",
  },
  fonts: {
    serif: playfair.fontFamily,
    sans: quicksand.fontFamily,
  },
} as const;
