/**
 * Design tokens for an Indian government procurement portal.
 *
 * The visual grammar follows gem.gov.in / cpcl.co.in / mopng.gov.in:
 * information-dense, high-trust, restrained. Borders do the structural work,
 * not shadows; radius is capped at 4px; there is no gradient hero.
 */
/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        gov: {
          navy: '#0B3C68',
          blue: '#1B6EC2',
          'blue-tint': '#EAF2FA',
          saffron: '#E1701A',
          green: '#1E7A46',
          red: '#B32217',
          amber: '#B8860B',
          ink: '#1A1A1A',
          grey: '#5B6770',
          line: '#D5DBE0',
          bg: '#FFFFFF',
          'bg-alt': '#F4F6F8',
        },
      },
      fontFamily: {
        sans: ['"Noto Sans"', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
        deva: ['"Noto Sans Devanagari"', '"Noto Sans"', 'sans-serif'],
      },
      fontSize: {
        // 16px base with a 1.55 line-height, per the brief.
        base: ['1rem', { lineHeight: '1.55' }],
      },
      borderRadius: {
        DEFAULT: '4px',
        sm: '2px',
        md: '4px',
        lg: '4px',   // deliberately capped: no oversized rounded cards
      },
      maxWidth: {
        content: '1280px',
      },
      spacing: {
        // 4px base unit
        1.5: '0.375rem',
      },
    },
  },
  plugins: [],
}
