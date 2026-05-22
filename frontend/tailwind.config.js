/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: '#6366f1',
        secondary: '#22d3ee',
        surface: '#1a1a2e',
        background: '#0f0f1a',
        border: '#2d2d44',
      },
    },
  },
  plugins: [],
}
