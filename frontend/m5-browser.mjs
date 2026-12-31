import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { writeFile } from 'node:fs/promises'
import { createServer } from 'vite'

const { chromium } = createRequire(import.meta.url)('playwright-core')
const [target, room, start] = process.argv.slice(2)
process.env.TWIN_API_TARGET = target
const vite = await createServer({server: {host: '127.0.0.1', port: 5187, strictPort: true}})
let browser
try {
  await vite.listen()
  browser = await chromium.launch({channel: 'chrome', headless: true})
  const page = await browser.newPage()
  page.setDefaultTimeout(10000)
  const errors = []
  const frames = []
  async function capture(locator, title) {
    if (process.env.M5_VIDEO !== '1') return
    await locator.evaluate(el => el.scrollIntoView({block: 'center', behavior: 'instant'}))
    await page.waitForTimeout(500)
    frames.push({title, image: (await page.screenshot()).toString('base64')})
  }
  let expectExpired = false
  page.on('pageerror', e => errors.push(e.message))
  page.on('response', r => {
    if (expectExpired && r.status() === 401 && r.url().includes('/snapshots/')) return
    if (r.status() >= 400 && !r.url().endsWith('/auth/me')) errors.push([r.status(), r.url()])
  })
  const button = name => page.getByRole('button', {name})
  const field = name => page.getByLabel(name)
  const checkWidth = async () => {
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
    assert.equal(overflow, 0, 'Unexpected page overflow in pixels: ' + overflow)
  }
  const fillTime = async (label, value) => {
    const input = field(label)
    await input.fill(value)
    await input.press('ArrowUp')
    await input.press('ArrowDown')
    await input.press('Tab')
    assert.equal(await input.inputValue(), value)
  }
  try {
    await page.goto('http://127.0.0.1:5187')
    await field('Username').fill('planner')
    await field('Password').fill('test-only-long-password')
    await button(/Sign in/).click()
    await button('Create dated snapshot').waitFor()
    if (process.env.M5_GRAPHICS === '1') {
      const canvas = page.locator('.scene-viewport canvas')
      await canvas.waitFor()
      await page.locator('.building-tag').first().waitFor()
      for (const mode of ['standard', 'low']) {
        if (mode === 'low') await button('Low graphics off').click()
        await canvas.scrollIntoViewIfNeeded()
        const box = await canvas.boundingBox()
        const x = box.x + box.width / 2
        const y = box.y + box.height / 2
        await page.mouse.move(x, y)
        await page.mouse.down()
        const times = []
        for (let i = 0; i < 14; i++) {
          await page.mouse.move(x + 6 * (i + 1), y)
          times.push(await page.evaluate(() => new Promise(resolve => requestAnimationFrame(resolve))))
        }
        await page.mouse.up()
        const intervals = times.slice(2).map((t, i) => t - times[i + 1]).sort((a,b) => a-b)
        console.log('Orbit input-to-frame sampling', mode, 'median ms', ((intervals[5]+intervals[6])/2).toFixed(1),
          'max ms', intervals.at(-1).toFixed(1))
      }
      await button('Low graphics on').waitFor()
    }
    await field('Find a building or room').fill('F1')
    await button(/^F1 · Classroom.*IT .*ECE/).click()
    await capture(page.locator('.scene-viewport'), 'Select classroom F1 in the campus directory')
    await fillTime('Cutoff time', '00:00')
    await button('Create dated snapshot').click()
    await page.getByRole('cell', {name: 'room overlap', exact: true}).first().waitFor()
    await page.getByText(/conflict-free planning snapshot/).waitFor()
    await capture(page.getByRole('cell', {name: 'room overlap', exact: true}).first(),
      '5 January   /   An overlap blocks planning on this date')
    assert.equal(await button('Simulate closure').count(), 0)
    const ist = hours => new Date(Date.parse(start) + (168 + 5.5 + hours) * 3600000).toISOString().slice(0,16)
    await fillTime('Synthetic date', ist(0).slice(0,10))
    await button('Create dated snapshot').click()
    await button(/Use selected campus room/).click()
    assert.equal(await field('Room to close').inputValue(), room)
    await fillTime('Closure start', ist(0))
    await fillTime('Closure end', ist(1))
    await capture(button('Simulate closure'), '12 January   /   Close the same room on a conflict-free date')
    await button('Simulate closure').click()
    await page.getByRole('region', {name: 'Stage comparison'}).waitFor()
    const rows = page.getByRole('region', {name: 'Affected session assignments'}).locator('tbody tr')
    await rows.first().waitFor()
    assert.equal(await rows.count(), 1)
    for (const row of await rows.all()) assert.match(await row.innerText(), /reassigned/)
    await capture(page.getByRole('region', {name: 'Stage comparison'}), 'Compare the baseline, disruption and reassignment')
    const course = field('Course offering')
    for (const [kind, message] of [['classroom', /estimated probability/], ['lab', /Insufficient history/]]) {
      const option = course.locator('option').filter({hasText: kind}).first()
      await course.selectOption(await option.getAttribute('value'))
      await button('Calculate attendance risk').click()
      await page.getByText(message).first().waitFor()
      await capture(page.getByText(message).first(), kind === 'lab'
        ? 'Weekly lab   /   Insufficient history suppresses the score'
        : 'Attendance forecast   /   Independent of the room closure')
    }
    assert.equal(await page.getByText(/estimated probability/).count(), 0)
    const snapshot = await page.locator('p').filter({hasText: /Saved snapshot /}).locator('code').innerText()
    const simulation = await field('Saved simulation ID').inputValue()
    await page.setViewportSize({width: 390, height: 844})
    await checkWidth()
    await button('Sign out').click()
    await field('Username').waitFor()
    await page.addInitScript(() => Object.defineProperty(window, 'WebGL2RenderingContext', {value: undefined}))
    await page.reload()
    await field('Username').fill('viewer')
    await field('Password').fill('test-only-long-password')
    await button(/Sign in/).click()
    await field('Saved snapshot ID').waitFor()
    await page.getByText('Explore without 3D').waitFor()
    const search = field('Find a building or room')
    await search.fill('unknown-space-test')
    await page.getByText('No matching rooms.').waitFor()
    await search.fill('F1')
    await search.press('Tab')
    assert.match(await page.locator(':focus').innerText(), /F1/)
    await page.keyboard.press('Enter')
    await button('Second · ECE').press('Enter')
    await button('S4 HOD room').press('Space')
    await page.getByRole('heading', {name: 'S4', exact: true}).waitFor()
    await page.getByText('No linked dataset record', {exact: true}).first().waitFor()
    await checkWidth()
    await field('Saved snapshot ID').fill(snapshot)
    await button('Open saved snapshot').click()
    await page.getByText(snapshot, {exact: true}).first().waitFor()
    assert.equal(await button('Create dated snapshot').count(), 0)
    assert.equal(await button('Simulate closure').count(), 0)
    await field('Saved simulation ID').fill(simulation)
    await page.route('**/simulations/' + simulation, async route => {
      await page.getByText('Loading simulation…').waitFor()
      await route.abort()
    }, {times: 1})
    await button('Open saved simulation').click()
    await page.getByRole('alert').first().waitFor()
    await button('Open saved simulation').click()
    await rows.first().waitFor()
    assert.match(await rows.first().innerText(), /reassigned/)
    const table = page.getByRole('region', {name: 'Stage comparison'})
    await table.focus()
    await page.keyboard.press('ArrowRight')
    await page.waitForFunction(() => document.activeElement.scrollLeft > 0)
    await checkWidth()
    console.log('PASS narrow layout, keyboard search, floor selection, scrolling and WebGL fallback')
    expectExpired = true
    await page.context().clearCookies()
    await button('Open saved snapshot').click()
    await page.getByText(/Your session ended/).waitFor()
    assert.equal(await page.getByRole('region', {name: 'Stage comparison'}).count(), 0)
    console.log('PASS viewer retrieval, network retry and session loss')
    assert.deepEqual(errors, [])
    if (frames.length) {
      const recorder = await browser.newPage()
      const data = await recorder.evaluate(async slides => {
        const canvas = document.createElement('canvas')
        canvas.width = 1280
        canvas.height = 800
        const ctx = canvas.getContext('2d')
        const stream = canvas.captureStream(10)
        const encoder = new MediaRecorder(stream, {mimeType: 'video/webm;codecs=vp8', videoBitsPerSecond: 4000000})
        const chunks = []
        encoder.ondataavailable = e => chunks.push(e.data)
        const stopped = new Promise(resolve => { encoder.onstop = resolve })
        for (const [index, slide] of slides.entries()) {
          const image = new Image()
          image.src = 'data:image/png;base64,' + slide.image
          await image.decode()
          if (!index) encoder.start()
          ctx.fillStyle = '#173d32'
          ctx.fillRect(0, 0, 1280, 800)
          ctx.fillStyle = '#fff'
          ctx.font = 'bold 25px Arial'
          ctx.fillText(slide.title, 28, 49)
          ctx.font = '16px Arial'
          ctx.fillText('SYNTHETIC TEST   /   ' + (index + 1) + ' OF ' + slides.length, 1050, 48)
          ctx.drawImage(image, 0, 80)
          for (let tick = 1; tick <= 35; tick++) {
            ctx.fillStyle = '#98d4ac'
            ctx.fillRect(0, 76, 1280 * tick / 35, 4)
            await new Promise(resolve => setTimeout(resolve, 100))
          }
        }
        encoder.stop()
        await stopped
        stream.getTracks().forEach(track => track.stop())
        const blob = new Blob(chunks, {type: 'video/webm'})
        const video = document.createElement('video')
        video.muted = true
        video.src = URL.createObjectURL(blob)
        video.playbackRate = 4
        const ended = new Promise((resolve, reject) => { video.onended = resolve; video.onerror = reject })
        await video.play()
        await ended
        if (video.currentTime < 20 || video.videoWidth !== 1280) throw Error('Incomplete playback')
        const reader = new FileReader()
        const encoded = new Promise(resolve => { reader.onload = () => resolve(reader.result) })
        reader.readAsDataURL(blob)
        return encoded
      }, frames)
      await writeFile('../.tmp/m5-walkthrough.webm', Buffer.from(data.split(',')[1], 'base64'))
      console.log('PASS backup video playback')
    }
    console.log('PASS mapped room, overlap, clean planning date, reassignment, forecast and sparse history')
  } catch (error) {
    console.error(errors, await page.getByRole('alert').allTextContents())
    throw error
  }
} finally {
  await browser?.close()
  await vite.close()
}
