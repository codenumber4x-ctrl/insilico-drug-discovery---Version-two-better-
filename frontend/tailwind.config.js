/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        forge: {
          bg: "#0b1020",
          panel: "#111827",
          border: "#1f2937",
          accent: "#38bdf8",
          good: "#22c55e",
          warn: "#f59e0b",
          bad: "#ef4444",
        },
      },
    },
  },
  plugins: [],
};
