import { defineConfig, type Plugin } from 'vite'
import { writeFileSync } from 'node:fs'
import { join } from 'node:path'

/** Dev only: the tuning panel posts here to save src/dev/tuning.json. */
function tuningSaver(): Plugin {
  return {
    name: 'taste-tuning-saver',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/__tuning', (req, res) => {
        let body = ''
        req.on('data', (c) => (body += c))
        req.on('end', () => {
          try {
            JSON.parse(body)
            writeFileSync(join(__dirname, 'src/dev/tuning.json'), body + '\n')
            res.statusCode = 200
          } catch {
            res.statusCode = 400
          }
          res.end()
        })
      })
    },
  }
}

export default defineConfig({
  plugins: [tuningSaver()],
  server: {
    proxy: { '/api': 'http://127.0.0.1:8787' },
  },
  build: { target: 'es2022', assetsInlineLimit: 0 },
  test: { include: ['src/**/*.test.ts', '../sim/**/*.test.ts'], environment: 'node' },
} as any)
