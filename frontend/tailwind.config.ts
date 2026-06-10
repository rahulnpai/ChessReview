import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Semantic palette driven by CSS variables (see globals.css) so dark
        // mode is a single class toggle on <html>.
        bg: "rgb(var(--bg) / <alpha-value>)",
        surface: "rgb(var(--surface) / <alpha-value>)",
        surface2: "rgb(var(--surface2) / <alpha-value>)",
        border: "rgb(var(--border) / <alpha-value>)",
        fg: "rgb(var(--fg) / <alpha-value>)",
        muted: "rgb(var(--muted) / <alpha-value>)",
        accent: "rgb(var(--accent) / <alpha-value>)",
        // Move-classification colours.
        brilliant: "#1bb8a6",
        great: "#5b8def",
        best: "#7ec850",
        excellent: "#7ec850",
        good: "#a0b4c0",
        book: "#b59a6a",
        inaccuracy: "#e6b800",
        miss: "#e08a3c",
        mistake: "#e07b39",
        blunder: "#d3454f",
      },
    },
  },
  plugins: [],
};

export default config;
