/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        navy: '#0F172A',
        primary: '#2563EB',
        indigoAccent: '#4F46E5',
        surface: '#FFFFFF',
        canvas: '#F8FAFC',
        borderSubtle: '#E2E8F0',
        textPrimary: '#0F172A',
        textSecondary: '#64748B',
        success: '#16A34A',
        warning: '#D97706',
        danger: '#DC2626',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
