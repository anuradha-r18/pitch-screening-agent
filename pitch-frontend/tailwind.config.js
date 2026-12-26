/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{js,jsx}", "./public/index.html"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        display: ["'Bricolage Grotesque'", "Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ["'Instrument Serif'", "ui-serif", "Georgia", "serif"],
      },
      colors: {
        // Cobalt blue: bright but readable with white text (600 on white ≈ 6:1).
        brand: {
          50: "#EEF3FF", 100: "#DDE7FF", 200: "#BFD0FF", 300: "#93AEFF", 400: "#5F84FF",
          500: "#3A63FF", 600: "#2449E8", 700: "#1C39C2", 800: "#1B319B", 900: "#1B2D78", 950: "#121C47",
        },
        ink: { DEFAULT: "#17171A", 900: "#17171A", 950: "#0E0E10" },
        cream: { DEFAULT: "#FAF7F1", 100: "#F4EFE6", 200: "#EAE3D6", 300: "#DCD3C2" },
        // Pastel blocks + bright accents
        lime: { DEFAULT: "#D9F56B", soft: "#EEFBC4", deep: "#7A9A00" },
        butter: { DEFAULT: "#FFE07A", soft: "#FFF4C9" },
        peach: { DEFAULT: "#FFBFA3", soft: "#FFE8DD" },
        coral: { DEFAULT: "#FF6A4D", deep: "#E14A2C" },
        sky: { soft: "#DDF1FF", DEFAULT: "#9CD5FF" },
        mint: { soft: "#D9F7E8", DEFAULT: "#93E6BE" },
        lilac: { soft: "#ECE6FF", DEFAULT: "#CBBDFF" },
      },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.06)",
        pop: "0 12px 32px -8px rgba(16,24,40,.18)",
        lift: "0 18px 36px -18px rgba(23,23,26,.28), 0 2px 6px -2px rgba(23,23,26,.06)",
        hard: "4px 4px 0 0 #17171A",
        "hard-sm": "2px 2px 0 0 #17171A",
        inner1: "inset 0 1px 0 0 rgba(255,255,255,.08)",
      },
      keyframes: {
        fadeIn: { from: { opacity: 0, transform: "translateY(4px)" }, to: { opacity: 1, transform: "none" } },
        slideUp: { from: { opacity: 0, transform: "translateY(16px)" }, to: { opacity: 1, transform: "none" } },
        scaleIn: { from: { opacity: 0, transform: "scale(.96)" }, to: { opacity: 1, transform: "none" } },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-10px)" } },
        shimmer: { "100%": { transform: "translateX(100%)" } },
        marquee: { from: { transform: "translateX(0)" }, to: { transform: "translateX(-50%)" } },
        wiggle: { "0%,100%": { transform: "rotate(var(--r,0deg))" }, "50%": { transform: "rotate(calc(var(--r,0deg) + 3deg)) translateY(-6px)" } },
        spinSlow: { to: { transform: "rotate(360deg)" } },
        blink: { "0%,100%": { opacity: 1 }, "50%": { opacity: 0 } },
        progress: { from: { transform: "scaleX(0)" }, to: { transform: "scaleX(1)" } },
        toastIn: { from: { opacity: 0, transform: "translateY(12px) scale(.98)" }, to: { opacity: 1, transform: "none" } },
      },
      animation: {
        "fade-in": "fadeIn .25s ease-out both",
        "slide-up": "slideUp .5s cubic-bezier(.2,.8,.2,1) both",
        "scale-in": "scaleIn .2s ease-out both",
        float: "float 6s ease-in-out infinite",
        shimmer: "shimmer 1.6s infinite",
        marquee: "marquee 40s linear infinite",
        wiggle: "wiggle 5s ease-in-out infinite",
        "spin-slow": "spinSlow 24s linear infinite",
        blink: "blink 1s step-end infinite",
        progress: "progress linear both",
        "toast-in": "toastIn .25s cubic-bezier(.2,.8,.2,1) both",
      },
    },
  },
  plugins: [],
};
