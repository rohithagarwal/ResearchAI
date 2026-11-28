/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#0c0e11',
        surface: '#111418',
        elevated: '#161a1f',
        line: '#262b32',
        muted: '#858c98',
        blue: '#74a7ff',
      },
      fontFamily: {
        sans: ['DM Sans', 'sans-serif'],
        mono: ['DM Mono', 'monospace'],
        editorial: ['Newsreader', 'serif'],
      },
      boxShadow: {
        panel: '0 18px 64px rgba(0,0,0,.22)',
      },
    },
  },
  plugins: [],
}
