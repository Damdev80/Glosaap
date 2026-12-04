import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-ibm-plex-sans)", "'Segoe UI'", "system-ui", "sans-serif"],
        mono: ["var(--font-ibm-plex-mono)", "'Cascadia Mono'", "ui-monospace", "monospace"],
      },
      colors: {
        clinical: {
          50: "#e9f5fc",
          100: "#cbe9fa",
          500: "#188dcc",
          600: "#188dcc",
          700: "#1375ac",
          900: "#0f1b2a",
        },
      },
    },
  },
  plugins: [],
};

export default config;
