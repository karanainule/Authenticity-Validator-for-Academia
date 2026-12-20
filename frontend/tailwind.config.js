/** @type {import('tailwindcss').Config} */
export default {
  // Keep complete class names in the scanned files so Tailwind can discover them.
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: { 50:'#f0f4ff',100:'#dbe4ff',200:'#bac8ff',300:'#91a7ff',400:'#748ffc',500:'#5c7cfa',600:'#4c6ef5',700:'#4263eb',800:'#3b5bdb',900:'#364fc7',950:'#1e3a8a' },
        slate: { 950:'#0b1120' },
      },
      fontFamily: {
        display: ['"DM Sans"','system-ui','sans-serif'],
        body: ['"IBM Plex Sans"','system-ui','sans-serif'],
        mono: ['"JetBrains Mono"','monospace'],
      },
    },
  },
  plugins: [],
}

