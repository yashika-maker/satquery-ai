/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        space: {
          950: "#0a0f1c",
          900: "#0e1526",
          800: "#141d33",
          700: "#1c2942",
          600: "#26385a",
        },
        accent: "#3b9bf0",
        accent2: "#2e9e5b",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "Segoe UI", "Arial", "sans-serif"],
      },
    },
  },
  plugins: [],
};
