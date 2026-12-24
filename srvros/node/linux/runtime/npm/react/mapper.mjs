// A TypeScript 7 content mapper for a fenced TypeScript example.
// Map only the code so hover and diagnostics use the Markdown coordinates.
import assert from 'node:assert/strict'
import { messages, frame } from './rpc.mjs'

for await (const { id, method, params } of messages(process.stdin)) {
  let result = null
  switch (method) {
    case 'initialize':
      assert(params.positionEncodings.includes('utf-16'))
      result = { positionEncoding: 'utf-16', diagnosticSource: 'fence' }
      break
    case 'openProject':
      result = {}
      break
    case 'transform': {
      const block = /~~~ts\n([\s\S]*?)\n~~~/.exec(params.content)
      const text = block?.[1] ?? ''
      result = { text, extension: '.ts', mappings: text ? [[0, text.length, block.index + 6, text.length, 0]] : [] }
      break
    }
    case 'closeProject':
      break
    default:
      throw new Error(method)
  }
  if (id !== undefined) process.stdout.write(frame({ id, result }))
}
