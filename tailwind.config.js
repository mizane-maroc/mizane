/** Tailwind Mizane : utilitaires compiles localement, sans CDN.
 * Le preflight est desactive pour conserver le design King deja
 * porte par static/css/mizane.css.
 */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./*/templates/**/*.html",
    "./static/js/**/*.js",
  ],
  corePlugins: { preflight: false },
  theme: {
    extend: {
      colors: {
        navy: "#0E2A47",
        gold: "#C9A227",
        cream: "#FAF8F3",
      },
      fontFamily: {
        sans: ["Inter", "Plus Jakarta Sans", "Segoe UI", "Roboto", "Arial", "sans-serif"],
        arabic: ["Cairo", "IBM Plex Sans Arabic", "Noto Sans Arabic", "Tahoma", "sans-serif"],
      },
    },
  },
  plugins: [],
};
