// Run in a scratch directory with the optional packages in README.md.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { join } from 'node:path'
import { gunzipSync, gzipSync } from 'node:zlib'
import { build } from 'esbuild'
import { chromium } from 'playwright'

const folder = process.argv[2]
const repetitions = Number(process.argv[3] || 5)
const json = readFileSync(join(folder, 'sky.json.gz'))
const parquet = readFileSync(join(folder, 'sky.parquet'))
const reference = JSON.parse(gunzipSync(json))
const { outputFiles } = await build({
  stdin: {
    resolveDir: process.cwd(),
    contents: `
      import { parquetRead } from 'hyparquet'
      import { decompress } from 'fzstd'
      export async function decode(file) {
        let rows
        await parquetRead({
          file, compressors: { ZSTD: buf => decompress(buf) },
          onComplete: data => { rows = data }
        })
        for (const row of rows) row[0] = String(row[0])
        return rows
      }
    `
  },
  format: 'esm', bundle: true, minify: true, write: false
})
const decoder = gzipSync(outputFiles[0].contents, { level: 9 })
const files = new Map([
  ['/', ['text/html', Buffer.from('<meta name="viewport" content="width=device-width"><canvas width="360" height="100"></canvas>')]],
  ['/sky.json', ['application/json', json]],
  ['/sky.parquet', ['application/octet-stream', parquet]],
  ['/decode.js', ['text/javascript', decoder]]
])
const server = createServer((request, response) => {
  const file = files.get(request.url)
  if (!file) return response.writeHead(404).end()
  const [type, body] = file
  if (body === json || body === decoder) response.setHeader('Content-Encoding', 'gzip')
  response.writeHead(200, { 'Content-Type': type, 'Content-Length': body.length, 'Cache-Control': 'no-store' })
  response.end(body)
})

// Both routes materialize the same rows and draw the same sky projection.
// Two frames give Chromium a paint opportunity between drawing and the timestamp.
async function plot(kind) {
  const ctx = document.querySelector('canvas').getContext('2d')
  const start = performance.now()
  const response = fetch('/sky.' + kind)
  const rows = kind === 'json'
    ? await (await response).json()
    : await Promise.all([import('/decode.js'), response.then(r => r.arrayBuffer())])
      .then(([reader, buf]) => reader.decode(buf))
  globalThis.rows = rows
  for (const [, ra, dec] of rows) ctx.fillRect((ra - 130) * 3.6, 50 - 3.6 * dec, 1, 1)
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
  return {
    ms: Math.round(performance.now() - start),
    bytes: performance.getEntriesByType('resource')
      .filter(r => /\/(sky.json|sky.parquet|decode.js)$/.test(r.name))
      .reduce((total, r) => total + r.encodedBodySize, 0)
  }
}

async function run(browser, kind) {
  const context = await browser.newContext({
    viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true
  })
  try {
    const page = await context.newPage()
    const cdp = await context.newCDPSession(page)
    await page.goto('http://127.0.0.1:' + server.address().port)
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
    await cdp.send('Network.enable')
    await cdp.send('Network.emulateNetworkConditions', {
      offline: false, latency: 150, downloadThroughput: 200000, uploadThroughput: 100000
    })
    async function memory() {
      const usage = await cdp.send('Runtime.getHeapUsage')
      return usage.usedSize + usage.backingStorageSize
    }
    await cdp.send('HeapProfiler.collectGarbage')
    const baseline = await memory()
    let peak = baseline
    let done = false
    async function monitor() {
      while (!done) {
        peak = Math.max(peak, await memory())
        await new Promise(resolve => setTimeout(resolve, 10))
      }
    }
    const sampler = monitor()
    const sample = await page.evaluate(plot, kind).finally(() => { done = true })
    await sampler
    peak = Math.max(peak, await memory())
    assert.equal(sample.bytes, kind === 'json' ? json.length : parquet.length + decoder.length)
    // Check the result after timing, so validation adds no bytes or memory to the trial.
    const exact = await page.evaluate(expected => globalThis.rows.length === expected.length &&
      expected.every((row, i) => row.every((v, j) => Object.is(v, globalThis.rows[i][j]))), reference)
    assert.ok(exact)
    return { ...sample, heapKiB: Math.ceil((peak - baseline) / 1024) }
  } finally {
    await context.close()
  }
}

const browser = await chromium.launch()
try {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  console.log('Chromium', browser.version(), 'decoder bytes', outputFiles[0].contents.length, 'gzip', decoder.length)
  const samples = { json: [], parquet: [] }
  for (let i = 0; i < repetitions; i++) {
    const kinds = Object.keys(samples)
    if (i % 2) kinds.reverse()
    for (const kind of kinds) {
      const sample = await run(browser, kind)
      samples[kind].push(sample)
      console.log(kind, sample)
    }
  }
  for (const [kind, trials] of Object.entries(samples)) {
    const times = trials.map(t => t.ms).sort((a, b) => a - b)
    const median = (times[Math.floor((times.length - 1) / 2)] + times[Math.floor(times.length / 2)]) / 2
    console.log(kind, 'median ms', median, 'max heap KiB above baseline', Math.max(...trials.map(t => t.heapKiB)))
  }
} finally {
  server.close()
  await browser.close()
}
