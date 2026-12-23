import type { Config } from "tailwindcss";

export default <Partial<Config>>{
  content: [
    "./components/**/*.{vue,js,ts}",
    "./layouts/**/*.vue",
    "./pages/**/*.vue",
    "./app.vue",
  ],
  theme: {
    extend: {
      colors: {
        graphite: {
          950: "#0B0D11",
          925: "#0E1117",
          900: "#11141B",
          850: "#161B24",
          800: "#1D2430",
          700: "#2B3444",
          600: "#374151",
        },
        slateink: {
          100: "#ECEFF4",
          200: "#D8DEE9",
          300: "#B8C1D1",
          400: "#8A96AA",
          500: "#64748B",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Readex Pro"', "system-ui", "sans-serif"],
        arabic: ['"Readex Pro"', '"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "monospace"],
      },
    },
  },
};
