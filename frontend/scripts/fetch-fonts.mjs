/**
 * Download the Noto Sans faces into public/fonts/ so the site self-hosts its
 * typography (government portals must not depend on an external font CDN).
 *
 *   node scripts/fetch-fonts.mjs
 *
 * The app renders correctly without running this -- the CSS falls back to the
 * system UI font stack. Run it once before a demo so the typography matches.
 */
import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const outDir = join(here, '..', 'public', 'fonts')

const FONTS = [
  ['NotoSans-Regular.woff2',            'https://cdn.jsdelivr.net/fontsource/fonts/noto-sans@latest/latin-400-normal.woff2'],
  ['NotoSans-SemiBold.woff2',           'https://cdn.jsdelivr.net/fontsource/fonts/noto-sans@latest/latin-600-normal.woff2'],
  ['NotoSansDevanagari-Regular.woff2',  'https://cdn.jsdelivr.net/fontsource/fonts/noto-sans-devanagari@latest/devanagari-400-normal.woff2'],
]

await mkdir(outDir, { recursive: true })

for (const [name, url] of FONTS) {
  try {
    const response = await fetch(url)
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    await writeFile(join(outDir, name), Buffer.from(await response.arrayBuffer()))
    console.log(`saved  ${name}`)
  } catch (error) {
    console.error(`failed ${name}: ${error.message}`)
    console.error('  The site still works -- it will use the fallback font stack.')
  }
}
