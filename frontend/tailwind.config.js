/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        bg:       '#080a10',
        surface:  '#12141a',
        surface2: '#1a1d26',
        border:   '#252836',
        accent:   '#00e5ff',
        accent2:  '#ff6b35',
        accent3:  '#7c3aed',
        green:    '#00ff9d',
        red:      '#ff4757',
        yellow:   '#ffd32a',
        muted:    '#5a5f72',
      },
      fontFamily: {
        display: ['Syne', 'sans-serif'],
        mono:    ['JetBrains Mono', 'monospace'],
      },
    },
  },
  plugins: [],
}
