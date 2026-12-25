/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f0f4f9',
          100: '#dce6f2',
          200: '#b8cde5',
          300: '#84a8d2',
          400: '#4f7fb8',
          500: '#2d5c94',
          600: '#1f4575',
          700: '#19376d',
          800: '#0f274c',
          900: '#0b1e3b',
          950: '#071428',
        },
        skyaccent: {
          50: '#f0f9ff',
          100: '#e0f2fe',
          200: '#bae6fd',
          400: '#38bdf8',
          500: '#0ea5e9',
          600: '#0284c7',
          700: '#0369a1',
        },
        campusgreen: {
          50: '#ecfdf5',
          100: '#d1fae5',
          200: '#a7f3d0',
          500: '#10b981',
          600: '#059669',
          700: '#047857',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        display: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px rgba(11, 30, 59, 0.06), 0 1px 2px rgba(11, 30, 59, 0.04)',
        'card-hover': '0 10px 25px -5px rgba(11, 30, 59, 0.08), 0 4px 10px -4px rgba(11, 30, 59, 0.05)',
        soft: '0 4px 20px rgba(11, 30, 59, 0.06)',
      },
      keyframes: {
        'fade-in': {
          from: { opacity: '0', transform: 'translateY(6px)' },
          to: { opacity: '1', transform: 'translateY(0)' },
        },
        'slide-in-right': {
          from: { opacity: '0', transform: 'translateX(16px)' },
          to: { opacity: '1', transform: 'translateX(0)' },
        },
      },
      animation: {
        'fade-in': 'fade-in 0.25s ease-out',
        'slide-in': 'slide-in-right 0.25s ease-out',
      },
    },
  },
  plugins: [],
};
