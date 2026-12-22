export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: { sans: ['Inter', 'Segoe UI', 'system-ui', 'sans-serif'] },
      colors: { brand: { 50: '#eef4ff', 100: '#dbe7ff', 500: '#3b6fd8', 600: '#2f5cb8', 700: '#264a96', 900: '#16264d' } },
    },
  },
  plugins: [],
}
