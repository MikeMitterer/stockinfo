/// <reference types="vitest/config" />
import vue from '@vitejs/plugin-vue'
import license from 'rollup-plugin-license'
import { defineConfig, type Plugin } from 'vite'

// Die Liste steht in `api-prefixes.ts` — sie hat zwei Verbraucher, und der
// Test kommt an diese Datei hier nicht heran, ohne esbuild in die
// Testumgebung zu ziehen.
import { apiPrefixes } from './api-prefixes'

// Ziel-Backend für den Dev-Proxy. `make dev-up` setzt VITE_DEV_API_TARGET in
// Procfile.dev aus `dev-ports --port-of backend`; der Port steht nur dort in der
// Zeile `backend`, hier gibt es keine zweite Angabe. 127.0.0.1 statt localhost:
// Das Backend lauscht per Vorgabe nur auf IPv4, und Node löst localhost
// womöglich zuerst als ::1 auf.
const apiTarget = process.env.VITE_DEV_API_TARGET

// Einzelstart aus dem Projekt-Root: dev-ports findet Procfile.dev nur dort.
const START_ALONE =
  'VITE_DEV_API_TARGET="http://127.0.0.1:$(dev-ports --port-of backend)" ' +
  'npm run dev --prefix dashboard'

/**
 * Der Dev-Server startet nicht ohne gültiges Proxy-Ziel. Sonst beantwortet er
 * jede API-Anfrage mit der `index.html` (200), und der Fehler sieht aus wie ein
 * kaputtes Backend (vgl. T-04 in `tests/viteProxy.spec.ts`). Unvollständig ist
 * ein Ziel, das auf `:` endet: So sieht es aus, wenn die Portabfrage mit
 * dev-ports scheitert. Build, Vorschau und Vitest brauchen kein Ziel.
 */
function requireApiTarget(): Plugin {
  return {
    name: 'require-api-target',
    apply: (_config, { command, isPreview }) =>
      command === 'serve' && !isPreview && !process.env.VITEST,
    configResolved() {
      if (!apiTarget) {
        throw new Error(`VITE_DEV_API_TARGET fehlt. make dev-up setzt es; allein: ${START_ALONE}`)
      }
      if (apiTarget.endsWith(':') || !URL.canParse(apiTarget)) {
        throw new Error(
          `VITE_DEV_API_TARGET unvollständig: "${apiTarget}". Portabfrage im Projekt-Root: ` +
            START_ALONE,
        )
      }
    },
  }
}

/**
 * Legt `third-party-licenses.txt` neben das Bündel, in jeden Ausgabeordner.
 *
 * Die Pakete stehen dort ohne ihre Lizenztexte, die sie aber mitzugeben
 * verlangen. Die Datei entsteht bei jedem Build aus dem, was wirklich
 * darin ist; eine von Hand gepflegte Liste veraltete.
 */
function bundledLicenses(): Plugin[] {
  let notices = ''
  return [
    license({
      thirdParty: (dependencies) => {
        notices = dependencies.map((dependency) => dependency.text()).join('\n\n---\n\n')
      },
    }) as Plugin,
    {
      name: 'emit-bundled-licenses',
      apply: 'build',
      generateBundle() {
        this.emitFile({ type: 'asset', fileName: 'third-party-licenses.txt', source: notices })
      },
    },
  ]
}

export default defineConfig({
  plugins: [
    vue(),
    requireApiTarget(),
    bundledLicenses(),
  ],

  /*
   * `exclude` verhindert das Vorbündeln. Das Paket liefert Quellen aus, und
   * esbuild kann mit `.vue` nichts anfangen — ohne diese Zeile bricht der
   * Dev-Server beim ersten Import ab.
   */
  optimizeDeps: {
    exclude: ['@mmit/ux-foundation'],
  },

  css: {
    preprocessorOptions: {
      scss: {
        /*
         * Breakpoint-Mixins und der Farb-Helfer stehen in jeder Komponente
         * zur Verfügung, ohne dass jede SFC dieselbe `@use`-Zeile trägt.
         * Die Datei erzeugt selbst kein CSS — sonst läge sie einmal je
         * Komponente im Bündel.
         */
        additionalData: '@use "@mmit/ux-foundation/styles/shared" as *;\n',
      },
    },
  },

  server: {
    // Port des Dashboards, auch für `make dev-up`: Procfile.dev nennt keinen,
    // dev-ports (ProjectTools) liest ihn hier.
    port: 5173,
    proxy: apiTarget
      ? Object.fromEntries(
          apiPrefixes.map((prefix) => [prefix, { target: apiTarget, changeOrigin: true }]),
        )
      : undefined,
  },
  test: { environment: 'jsdom', setupFiles: ['tests/setup.ts'] },
})
