'use strict'

const http = require('node:http')
const { summarize } = require('transit')
const routes = require('./report.json')

const server = http.createServer(async (req, res) => {
  res.setHeader('Connection', 'close')
  res.setHeader('Content-Type', 'application/json')
  if (req.method === 'GET' && req.url === '/routes') {
    res.end(JSON.stringify(routes))
    return
  }
  if (req.method !== 'POST' || req.url !== '/times') {
    res.writeHead(404).end()
    return
  }
  let body = ''
  for await (const chunk of req) {
    if (body.length + chunk.length > 4096) {
      res.writeHead(413).end()
      return
    }
    body += chunk
  }
  try {
    const samples = JSON.parse(body)
    if (!Array.isArray(samples) || !samples.every(x =>
      Number.isInteger(x) && x >= 0 && x <= 0xffffffff)) throw new TypeError()
    res.end(JSON.stringify(summarize(Uint32Array.from(samples))))
    server.close()
  } catch (err) {
    if (!(err instanceof RangeError || err instanceof TypeError || err instanceof SyntaxError)) throw err
    res.writeHead(400).end('{"error":"invalid sample"}')
  }
})
server.listen(0, '0.0.0.0', () => console.log('transit ready', server.address().port))
