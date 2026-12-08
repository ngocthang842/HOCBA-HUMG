import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: "#1E4FA3",
          dark: "#0B2E6B",
          light: "#E8F0FC",
        },
        accent: {
          DEFAULT: "#F08A24",
          dark: "#D47212",
        },
        surface: "#F5F7FB",
      },
      fontFamily: {
        sans: ["var(--font-be-vietnam)", "Be Vietnam Pro", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
export default config;
