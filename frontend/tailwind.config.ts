import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: "#1E3A5F",
        accent: "#00D4AA",
        ink: "#0D1B2A"
      }
    }
  },
  plugins: []
} satisfies Config;
