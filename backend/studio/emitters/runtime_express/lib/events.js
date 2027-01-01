// Server-sent events: every write publishes the entity name so open browsers refresh live.
const clients = new Set()
function publish(entity) { const msg = `data: ${JSON.stringify({ entity })}\n\n`; for (const res of clients) res.write(msg) }
function handler(req, res) {
  res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache', Connection: 'keep-alive', 'X-Accel-Buffering': 'no' })
  res.write(': connected\n\n')
  clients.add(res)
  const ping = setInterval(() => res.write(': ping\n\n'), 15000)
  req.on('close', () => { clearInterval(ping); clients.delete(res) })
}
module.exports = { publish, handler }
