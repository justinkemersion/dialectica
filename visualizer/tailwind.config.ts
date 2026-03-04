import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        background: "#050816",
        surface: "rgba(15,23,42,0.75)"
      },
      boxShadow: {
        glass: "0 0 0 1px rgba(148,163,184,0.3), 0 18px 45px rgba(15,23,42,0.9)"
      }
    }
  },
  plugins: []
};

export default config;

