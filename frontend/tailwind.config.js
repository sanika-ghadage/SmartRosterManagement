/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        navy: {
          50: "#eff4ff",
          100: "#dbe6fe",
          200: "#bfd3fe",
          600: "#2546a8",
          700: "#1e3a8a",
          800: "#1a2f6f",
          900: "#142454",
        },
      },
    },
  },
  plugins: [],
};
