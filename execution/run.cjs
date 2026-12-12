// Only structured test data reaches this worker. Never evaluate generated text.
const { chromium } = require('playwright')
const {pathToFileURL} = require('node:url')
const {join} = require('node:path')
async function run() {
  const [, , amount, expected, selector] = process.argv
  if (!/^\d{1,9}$/.test(amount) || !['Accepted','Rejected'].includes(expected)
      || !['#submit-transfer','#send'].includes(selector)) throw Error('Invalid test')
  const browser = await chromium.launch({channel:'msedge'})
  try {
    const page = await browser.newPage({viewport:{width:680,height:400},serviceWorkers:'block'})
    const target = pathToFileURL(join(__dirname,'transfer.html')).href
    await page.route('**/*', route => route.request().url() === target ? route.continue() : route.abort())
    await page.goto(target)
    await page.fill('#amount',amount)
    const found = await page.locator(selector).count()
    if (found) await page.click(selector)
    const actual = await page.innerText('#result')
    const button = await page.locator('button').evaluate(b => b.outerHTML)
    const image = await page.screenshot()
    console.log(JSON.stringify({actual,button,image:image.toString('base64'),
      status: !found ? 'Locator missing' : actual === expected ? 'Passed' : 'Assertion failed'}))
  } finally { await browser.close() }
}
run().catch(e => {console.error(e.message);process.exitCode=1})
