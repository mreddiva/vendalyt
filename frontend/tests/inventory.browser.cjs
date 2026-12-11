const assert = require('node:assert/strict')
const { spawnSync } = require('node:child_process')
const { resolve } = require('node:path')
const { chromium } = require('playwright')

async function main() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  const base = process.env.VENDALYT_TEST_URL || 'http://127.0.0.1:5173'
  const name = `Browser test ${Date.now()}`
  let itemId
  function checkDatabase(expectedName) {
    const result = spawnSync('backend/.venv/bin/python', ['-c', `
import sys
from backend.app import create_app
from backend.models import Item, db
with create_app().app_context():
    item = db.session.get(Item, int(sys.argv[1]))
    if sys.argv[2]:
        assert item is not None and item.name == sys.argv[2]
        assert str(item.purchase_price) == sys.argv[3]
    else:
        assert item is None
`, String(itemId), expectedName, expectedName === name ? '100.10' : '42.25'], { cwd: resolve(__dirname, '../..'), encoding: 'utf8' })
    assert.equal(result.status, 0, result.stderr)
  }
  try {
    await page.goto(`${base}/#inventory`)
    await page.getByRole('button', { name: '+ Add item', exact: true }).waitFor()
    const categoriesResponse = await page.request.get(`${base}/api/categories`)
    assert.equal(categoriesResponse.status(), 200)
    const categories = await categoriesResponse.json()
    assert.ok(categories.length > 0)
    await page.getByRole('button', { name: '+ Add item', exact: true }).click()
    const optionNames = await page.locator('#category_id option').allTextContents()
    assert.deepEqual(optionNames.slice(1), categories.map((category) => category.name))
    await page.getByLabel('Item name', { exact: true }).fill(name)
    await page.getByLabel('Category', { exact: true }).selectOption(String(categories[0].id))
    await page.getByLabel('Purchase price ($)', { exact: true }).fill('100.10')
    await page.getByLabel('Purchase date', { exact: true }).fill('2026-11-01')
    await page.getByLabel('Condition', { exact: true }).fill('Used - good')
    const created = page.waitForResponse((response) => response.url().endsWith('/api/items') && response.request().method() === 'POST')
    await page.getByRole('button', { name: 'Add item', exact: true }).click()
    const creation = await created
    assert.equal(creation.status(), 201)
    itemId = (await creation.json()).id
    await page.getByRole('status').filter({ hasText: 'Item added.' }).waitFor()
    await page.getByRole('button', { name: `Edit ${name}`, exact: true }).waitFor()
    checkDatabase(name)
    await page.reload()
    await page.getByRole('button', { name: `Edit ${name}`, exact: true }).click()
    assert.equal(await page.getByLabel('Purchase price ($)', { exact: true }).inputValue(), '100.10')
    await page.getByLabel('Item name', { exact: true }).fill(`${name} edited`)
    await page.getByLabel('Purchase price ($)', { exact: true }).fill('42.25')
    await page.getByRole('button', { name: 'Save changes', exact: true }).click()
    await page.getByRole('status').filter({ hasText: 'Item updated.' }).waitFor()
    await page.getByRole('button', { name: `Edit ${name} edited`, exact: true }).waitFor()
    checkDatabase(`${name} edited`)
    await page.reload()
    await page.getByRole('button', { name: `Delete ${name} edited`, exact: true }).waitFor()
    page.once('dialog', (dialog) => dialog.dismiss())
    await page.getByRole('button', { name: `Delete ${name} edited`, exact: true }).click()
    assert.equal(await page.getByRole('button', { name: `Edit ${name} edited`, exact: true }).count(), 1)
    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: `Delete ${name} edited`, exact: true }).click()
    await page.getByRole('status').filter({ hasText: 'Item deleted.' }).waitFor()
    await page.getByRole('button', { name: `Edit ${name} edited`, exact: true }).waitFor({ state: 'detached' })
    checkDatabase('')
    itemId = undefined
    await page.setViewportSize({ width: 390, height: 844 })
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true)
    await page.route('**/api/items', (route) => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Test database unavailable' }) }))
    await page.getByRole('button', { name: 'Refresh', exact: true }).click()
    await page.getByRole('alert').filter({ hasText: 'Test database unavailable' }).waitFor()
    await page.unroute('**/api/items')
    await page.getByRole('button', { name: 'Refresh', exact: true }).click()
    await page.getByRole('alert').waitFor({ state: 'detached' })
    assert.deepEqual(errors, [])
    console.log('PASS: dynamic dropdown, browser CRUD, reload persistence, independent SQL checks, cancel/confirm delete, mobile overflow, error/retry, no page errors.')
  } finally {
    if (itemId) await page.request.delete(`${base}/api/items/${itemId}`)
    await browser.close()
  }
}

main().catch((error) => { console.error(error); process.exitCode = 1 })
