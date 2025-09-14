/** @type {import('tailwindcss').Config} */
export default {
  content: ['./src/**/*.{html,js,svelte,ts}'],
  theme: {
    extend: {
      fontFamily: {
        'alex-brush': ['"Alex Brush"', 'cursive'],
        'playfair-display': ['"Playfair Display"', 'serif'],
      },
      colors: {
        'soul-pink': '#FF69B4',
      },
    },
  },
  plugins: [],
}
