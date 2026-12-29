// Records a captioned demo of a web product. Needs ffmpeg and ffprobe on the PATH, and Playwright's own
// ffmpeg for recording (`npx playwright install ffmpeg`).
//
//   import { film } from '<this file>'
//   const demo = await film(browser, 'out/orders.mp4', { storageState: 'signed-in.json' })
//   await demo.page.goto(url)
//   await demo.chapter('Cancel an order', 'commit 1a2b3c4')      // a full-screen card, until the next step
//   await demo.step('Open the order')                            // a caption, until the next step
//   await demo.click(demo.page.getByRole('link', { name: '42' }))
//   await demo.type(demo.page.getByLabel('Reason'), 'Duplicate')
//   await demo.wait(() => demo.page.getByText('Cancelled').waitFor())
//   console.log(await demo.finish())   // { video, seconds, steps: [{ at, text, frame }] }
//
// `browser` is a Playwright browser. The third argument goes to browser.newContext(): sign in earlier and
// pass storageState, so that no password is filmed. Put anything that may take long into wait(): after two
// seconds it is played eight times faster, and the screen says so. finish() writes the video and, next to
// it, a folder with the last frame of every step. If a scenario fails, close the browser: nothing is written.
import { execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'

const SPEED = 8
const GRACE = 2 // seconds of a wait that play at normal speed

// Runs in the page. Draws the whole overlay from its state, so a navigation cannot lose it.
const draw = ({ caption, card, fast, delay }) => {
  let root = document.getElementById('demo-overlay')
  if (!root) {
    root = document.createElement('div')
    root.id = 'demo-overlay'
    root.setAttribute('aria-hidden', 'true')
    root.style.cssText = 'position:fixed;inset:0;z-index:2147483647;pointer-events:none;color:#fff;font:500 20px/1.4 system-ui,sans-serif'
    const part = (name, css) => {
      const node = document.createElement('div')
      node.dataset.part = name
      node.style.cssText = css
      root.append(node)
      return node
    }
    part('caption', 'position:absolute;left:0;right:0;bottom:0;padding:14px 28px;background:rgba(12,14,20,.94)')
    part('fast', 'position:absolute;top:14px;right:14px;padding:6px 14px;border-radius:8px;background:rgba(12,14,20,.94)')
    const pointer = part('pointer', 'position:absolute;left:-40px;top:-40px;width:18px;height:18px;margin:-9px;border-radius:50%;background:rgba(245,165,36,.85);box-shadow:0 0 0 4px rgba(245,165,36,.3)')
    part('card', 'position:absolute;inset:0;flex-direction:column;align-items:center;justify-content:center;gap:12px;padding:10%;text-align:center;background:#0c0e14')
    window.addEventListener('mousemove', (e) => {
      pointer.style.left = `${e.clientX}px`
      pointer.style.top = `${e.clientY}px`
    }, true)
    document.documentElement.append(root)
  }
  const show = (name, on, display = 'block') => {
    const node = root.querySelector(`[data-part=${name}]`)
    node.style.display = on ? display : 'none'
    return node
  }
  show('caption', caption).textContent = caption
  show('fast', false).textContent = fast
  clearTimeout(root.timer)
  if (fast) root.timer = setTimeout(() => show('fast', true), delay)
  const lines = (card ?? []).filter(Boolean).map((text, i) => {
    const line = document.createElement('div')
    line.textContent = text
    line.style.cssText = i ? 'opacity:.7' : 'font-size:44px;font-weight:700'
    return line
  })
  show('card', card, 'flex').replaceChildren(...lines)
}

export const film = async (browser, video, contextOptions = {}) => {
  const viewport = contextOptions.viewport ?? { width: 1440, height: 900 }
  const raw = mkdtempSync(join(tmpdir(), 'demo-'))
  const context = await browser.newContext({ ...contextOptions, viewport, recordVideo: { dir: raw, size: viewport } })
  const page = await context.newPage()
  const start = Date.now()
  const now = () => (Date.now() - start) / 1000

  const state = { caption: '', card: null, fast: '' }
  let fastFrom = 0 // when the current wait starts to play fast
  const steps = [] // { at, text } in seconds of the raw recording
  const waits = [] // [from, to] of the parts to speed up
  const render = async (change = {}) => {
    Object.assign(state, change)
    // A navigation can destroy the page mid-call; the next page draws the same state when it loads.
    await page.evaluate(draw, { ...state, delay: Math.max(0, fastFrom - now()) * 1000 }).catch((error) => {
      if (!/navigation|context was destroyed/i.test(error.message)) throw error
    })
  }
  page.on('domcontentloaded', () => render().catch(() => {}))

  // Leaves the result of the previous step on the screen for a moment, then starts the next one.
  const begin = async (text) => {
    if (steps.length) await page.waitForTimeout(800)
    steps.push({ at: now(), text })
  }
  const step = async (text, hold = 2) => {
    await begin(text)
    await render({ caption: text, card: null })
    await page.waitForTimeout(hold * 1000)
  }
  const chapter = async (title, subtitle = '', hold = 2.5) => {
    await begin(`# ${title}`)
    await render({ caption: '', card: [title, subtitle] })
    await page.waitForTimeout(hold * 1000)
  }
  const click = async (locator) => {
    await locator.scrollIntoViewIfNeeded()
    const box = await locator.boundingBox()
    if (box) await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 20 })
    await page.waitForTimeout(500)
    await locator.click()
  }
  const type = async (locator, text) => {
    await click(locator)
    await locator.pressSequentially(text, { delay: 30 })
  }
  const wait = async (work) => {
    // The page itself shows the mark when the time comes: it cannot be reached while it navigates.
    fastFrom = now() + GRACE
    await render({ fast: `▶▶ ×${SPEED}` })
    try {
      return await work()
    } finally {
      if (now() > fastFrom) waits.push([fastFrom, now()])
      await render({ fast: '' })
    }
  }

  const finish = async () => {
    await page.waitForTimeout(1500)
    const end = now()
    await context.close()
    const source = await page.video().path()

    const parts = []
    let at = 0
    for (const [from, to] of waits) {
      parts.push([at, from, 1], [from, to, SPEED])
      at = to
    }
    parts.push([at, end, 1])
    // Where a moment of the raw recording lands in the finished video.
    const place = (t) => parts.reduce((sum, [a, b, s]) => sum + Math.max(0, Math.min(t, b) - a) / s, 0)

    const filter = parts.map(([a, b, s], i) => `[0:v]trim=${a}:${b},setpts=(PTS-STARTPTS)/${s}[v${i}];`).join('')
      + parts.map((_, i) => `[v${i}]`).join('') + `concat=n=${parts.length}:v=1:a=0,fps=30,pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p[v]`
    const frames = `${video.replace(/\.mp4$/, '')}-frames`
    mkdirSync(dirname(video), { recursive: true })
    rmSync(frames, { recursive: true, force: true })
    mkdirSync(frames)
    const ffmpeg = (...args) => execFileSync('ffmpeg', ['-y', '-v', 'error', ...args])
    ffmpeg('-i', source, '-filter_complex', filter, '-map', '[v]', '-c:v', 'libx264', '-crf', '23', '-movflags', '+faststart', video)
    const seconds = Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video]))

    const report = steps.map(({ at, text }, i) => {
      const last = i + 1 < steps.length ? place(steps[i + 1].at) : seconds
      const frame = join(frames, `${String(i + 1).padStart(2, '0')}.png`)
      ffmpeg('-ss', String(Math.max(place(at), last - 0.3)), '-i', video, '-frames:v', '1', frame)
      const whole = Math.floor(place(at))
      return { at: `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`, text, frame }
    })
    rmSync(raw, { recursive: true, force: true })
    return { video, seconds, steps: report }
  }

  return { page, chapter, step, click, type, wait, finish }
}
