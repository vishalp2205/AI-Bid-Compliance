/**
 * Fold the preview build into one self-contained HTML file.
 *
 *   npm run build:preview        # produces dist/
 *   node scripts/bundle-preview.mjs
 *
 * Writes ../preview.html at the repository root: a single file you can email,
 * attach to a submission, or open by double-clicking. It answers its own API
 * calls (see src/preview/mockApi.js), so nothing needs to be running.
 *
 * The self-hosted @font-face rules are stripped and replaced with a Google
 * Fonts link, because the font files are not bundled into the single file.
 * This applies to the preview only -- the real application self-hosts its
 * typography, as a government portal should.
 */
import { readFile, readdir, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const distDir = join(here, '..', 'dist')
const outFile = join(here, '..', '..', 'preview.html')

const files = await readdir(join(distDir, 'assets'))
const cssName = files.find((f) => f.endsWith('.css'))
const jsName = files.find((f) => f.endsWith('.js') && !f.endsWith('.map'))

if (!cssName || !jsName) {
  console.error('No build found in dist/. Run "npm run build:preview" first.')
  process.exit(1)
}

const css = await readFile(join(distDir, 'assets', cssName), 'utf8')
const js = await readFile(join(distDir, 'assets', jsName), 'utf8')

const cssWithoutFontFaces = css.replace(/@font-face\{[^}]*\}/g, '')

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Bid Compliance Verification Platform — preview</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;600&family=Noto+Sans+Devanagari:wght@400;600&display=swap">
<style>
${cssWithoutFontFaces}
</style>
</head>
<body>
<div id="root"></div>
<script type="module">
${js}
</script>
</body>
</html>
`

await writeFile(outFile, html, 'utf8')
console.log(`wrote ${outFile} (${(html.length / 1024).toFixed(0)} kB)`)
