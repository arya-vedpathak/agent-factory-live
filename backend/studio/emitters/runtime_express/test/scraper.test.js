// Web scraper module: extraction works offline and private addresses are refused.
const test = require('node:test')
const assert = require('node:assert/strict')
const { extract, checkUrl, isPrivate } = require('../lib/scraper')
const HTML = `<html lang="en"><head><title>Acme Store</title><meta name="description" content="Best tools">
<script type="application/ld+json">{"@type":"Product","name":"Hammer","offers":{"price":"499"}}</script></head>
<body><h1>Welcome</h1><a href="/about">About</a><a href="https://other.com/x">Other</a><img src="/logo.png" alt="Logo">
<p>Mail sales@acme.com or call +91 98765 43210</p>
<table><tr><th>Item</th><th>Price</th></tr><tr><td>Hammer</td><td>499</td></tr><tr><td>Saw</td><td>899</td></tr></table>
<span class="price">499</span><span class="price">899</span></body></html>`

test('extract offline', () => {
  const d = extract(HTML, 'https://acme.com/', [{ name: 'prices', selector: '.price' }])
  assert.equal(d.title, 'Acme Store'); assert.equal(d.description, 'Best tools'); assert.equal(d.language, 'en')
  assert.deepEqual(d.headings[0], { level: 'h1', text: 'Welcome' })
  assert.ok(d.links.some((l) => l.url === 'https://acme.com/about' && l.internal))
  assert.deepEqual(d.tables[0].headers, ['Item', 'Price']); assert.deepEqual(d.tables[0].rows[1], ['Saw', '899'])
  assert.deepEqual(d.emails, ['sales@acme.com']); assert.ok(d.phones.length)
  assert.equal(d.structured_data[0].name, 'Hammer'); assert.deepEqual(d.fields.prices, ['499', '899'])
})
test('private addresses refused', async () => {
  assert.ok(isPrivate('127.0.0.1') && isPrivate('10.1.2.3') && isPrivate('192.168.0.5') && isPrivate('::1') && !isPrivate('8.8.8.8'))
  await assert.rejects(checkUrl('http://127.0.0.1:9/'), /private/)
})
