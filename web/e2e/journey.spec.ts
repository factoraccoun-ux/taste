import { test, expect } from '@playwright/test'

/**
 * The prototype's acceptance journey: scroll 200 items, build a profile, reach a drop.
 * No keys, no server: everything runs from the static build.
 */
test('scroll 200 items, build a profile, reach the drop', async ({ page }) => {
  test.setTimeout(600_000)
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto('/')
  await expect(page.locator('.slide').first()).toBeVisible()
  await expect(page.locator('.slide img').first()).toHaveClass(/on/, { timeout: 15_000 })

  let items = 0
  let ends = 0
  const seen = new Set<string>()
  while (items < 200) {
    const active = await page.evaluate(() => {
      const t = (window as unknown as { __taste: { feed: { current: { id: string; type: string } | null } } }).__taste
      return t.feed.current
    })
    if (active) {
      if (!seen.has(`${items}`)) seen.add(`${items}`)
    } else {
      // the natural end of a session: choose to keep going
      const more = page.locator('[data-more]').last()
      if (await more.isVisible()) {
        ends++
        await more.click()
        await page.waitForTimeout(700)
        continue
      }
    }
    // linger on some things, skip others: a person with a taste for some types
    const dwell = active && /ring|lamp/.test(active.type) && items % 2 === 0 ? 1900 : 220
    await page.waitForTimeout(dwell)
    await page.keyboard.press('ArrowDown')
    await page.waitForTimeout(380)
    if (active) items++
  }
  const st = await page.evaluate(() => JSON.parse(localStorage.getItem('taste.v1') || '{}'))
  expect(st.signals.length).toBeGreaterThanOrEqual(150)
  expect(ends).toBeGreaterThanOrEqual(1) // sessions end on their own

  await page.goto('/#/you')
  await expect(page.locator('.profile h1')).not.toHaveText(/Still learning/)
  const sentences = await page.locator('.sentence p').allTextContents()
  expect(sentences.length).toBeGreaterThanOrEqual(3)
  await page.waitForTimeout(800) // let the page fade finish before the evidence shot
  await page.screenshot({ path: 'test-results/profile.png' })

  await page.goto('/#/drop')
  await expect(page.locator('.drop h1')).toContainText('crossed the line')
  const drops = page.locator('.dropitem')
  expect(await drops.count()).toBeGreaterThanOrEqual(1)
  await drops.first().click()
  await expect(page.locator('.item')).toContainText('Mock · nothing is charged or made')
  await page.locator('.item [data-reserve]').click()
  await expect(page.locator('.item [data-reserve]')).toContainText('Your name is down')
  expect(errors).toEqual([])
})
