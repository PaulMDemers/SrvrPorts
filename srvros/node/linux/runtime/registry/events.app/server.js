'use strict'

const fs = require('node:fs')
const http = require('node:http')
const { clock, codec, readArchive } = require('./native')
const events = readArchive(fs.readFileSync(__dirname + '/events.msgpack'))
const stations = new Map()
for (const { station, celsius } of events) {
  const stats = stations.get(station) || { count: 0, total: 0 }
  stats.count++
  stats.total += celsius
  stations.set(station, stats)
}

const server = http.createServer(async (req, res) => {
  res.setHeader('Connection', 'close')
  res.setHeader('Content-Type', 'application/json')
  res.setHeader('X-Station-Time-Us', String(clock.now()))
  if (req.method === 'GET' && req.url === '/stations') {
    return res.end(JSON.stringify(Array.from(stations.keys())))
  }
  if (req.method !== 'POST' || req.url !== '/average') return res.writeHead(404).end()
  const chunks = []
  let length = 0
  for await (const chunk of req) {
    length += chunk.length
    if (length > 1024) return res.writeHead(413).end()
    chunks.push(chunk)
  }
  let name
  try {
    name = codec.unpack(Buffer.concat(chunks))
  } catch {
    return res.writeHead(400).end('{"error":"invalid MessagePack"}')
  }
  const stats = stations.get(name)
  if (!stats) return res.writeHead(404).end('{"error":"unknown station"}')
  res.end(JSON.stringify({ count: stats.count, celsius: stats.total / stats.count }))
  server.close()
})
server.listen(0, '0.0.0.0', () => console.log('stations ready', server.address().port))
