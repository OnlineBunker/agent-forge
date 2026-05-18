import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        forge: {
          bg: "#0a0a0c",
          panel: "#121215",
          line: "#26262b",
          ember: "#ff7a18",
          molten: "#ffb347",
          cyan: "#3ad6c5",
          dim: "#6b6b75",
        },
      },
      fontFamily: {
        display: ['"Bricolage Grotesque"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
      keyframes: {
        pop: {
          "0%": { transform: "scale(.6) translateY(8px)", opacity: "0" },
          "100%": { transform: "scale(1) translateY(0)", opacity: "1" },
        },
        glow: {
          "0%,100%": { boxShadow: "0 0 0 0 rgba(255,122,24,.0)" },
          "50%": { boxShadow: "0 0 24px 2px rgba(255,122,24,.45)" },
        },
      },
      animation: {
        pop: "pop .45s cubic-bezier(.2,.9,.3,1.3) forwards",
        glow: "glow 2s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
export default config;
