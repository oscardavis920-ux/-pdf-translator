/** @type {import('tailwindcss').Config} */
module.exports = {
    darkMode: ["class"],
    content: [
    "./src/**/*.{js,jsx,ts,tsx}",
  ],
  theme: {
  	extend: {
  		colors: {
  			'neon-blue': '#00F0FF',
  			'neon-purple': '#7000FF',
  			'neon-green': '#39FF14',
  			'void': '#030304',
  			'panel': '#0A0A0C',
  			'surface': '#131316',
  			border: 'hsl(var(--border))',
  			input: 'hsl(var(--input))',
  			ring: 'hsl(var(--ring))',
  			background: 'hsl(var(--background))',
  			foreground: 'hsl(var(--foreground))',
  			primary: {
  				DEFAULT: 'hsl(var(--primary))',
  				foreground: 'hsl(var(--primary-foreground))'
  			},
  			secondary: {
  				DEFAULT: 'hsl(var(--secondary))',
  				foreground: 'hsl(var(--secondary-foreground))'
  			},
  			destructive: {
  				DEFAULT: 'hsl(var(--destructive))',
  				foreground: 'hsl(var(--destructive-foreground))'
  			},
  			muted: {
  				DEFAULT: 'hsl(var(--muted))',
  				foreground: 'hsl(var(--muted-foreground))'
  			},
  			accent: {
  				DEFAULT: 'hsl(var(--accent))',
  				foreground: 'hsl(var(--accent-foreground))'
  			},
  			popover: {
  				DEFAULT: 'hsl(var(--popover))',
  				foreground: 'hsl(var(--popover-foreground))'
  			},
  			card: {
  				DEFAULT: 'hsl(var(--card))',
  				foreground: 'hsl(var(--card-foreground))'
  			}
  		},
  		fontFamily: {
  			'rajdhani': ['Rajdhani', 'sans-serif'],
  			'mono': ['JetBrains Mono', 'monospace'],
  			'inter': ['Inter', 'sans-serif']
  		},
  		boxShadow: {
  			'neon': '0 0 5px #00F0FF, 0 0 20px #00F0FF',
  			'neon-hover': '0 0 10px #00F0FF, 0 0 40px #00F0FF',
  			'neon-green': '0 0 5px #39FF14, 0 0 20px #39FF14',
  			'neon-purple': '0 0 5px #7000FF, 0 0 20px #7000FF'
  		},
  		borderRadius: {
  			lg: 'var(--radius)',
  			md: 'calc(var(--radius) - 2px)',
  			sm: 'calc(var(--radius) - 4px)'
  		},
  		animation: {
  			'float': 'float 3s ease-in-out infinite',
  			'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
  			'glow': 'glow 2s ease-in-out infinite alternate'
  		},
  		keyframes: {
  			float: {
  				'0%, 100%': { transform: 'translateY(0px)' },
  				'50%': { transform: 'translateY(-10px)' }
  			},
  			glow: {
  				'0%': { boxShadow: '0 0 5px #00F0FF, 0 0 10px #00F0FF' },
  				'100%': { boxShadow: '0 0 10px #00F0FF, 0 0 30px #00F0FF' }
  			}
  		}
  	}
  },
  plugins: [require("tailwindcss-animate")],
}
