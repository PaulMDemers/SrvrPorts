import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'

export async function * messages (stream) {
  let buffer = Buffer.alloc(0)
  for await (const chunk of stream) {
    buffer = Buffer.concat([buffer, chunk])
    while (true) {
      const boundary = buffer.indexOf('\r\n\r\n')
      if (boundary < 0) break
      const length = /Content-Length: *(\d+)/i.exec(buffer.toString('ascii', 0, boundary))
      assert(length)
      const end = boundary + 4 + Number(length[1])
      if (buffer.length < end) break
      yield JSON.parse(buffer.toString('utf8', boundary + 4, end))
      buffer = buffer.subarray(end)
    }
  }
  assert.equal(buffer.length, 0)
}

export function frame (message) {
  const body = JSON.stringify({ jsonrpc: '2.0', ...message })
  return 'Content-Length: ' + Buffer.byteLength(body) + '\r\n\r\n' + body
}

export function connect (command, args, env = process.env) {
  const server = spawn(command, args, { env, stdio: ['pipe', 'pipe', 'inherit'] })
  const closed = once(server, 'close')
  const replies = messages(server.stdout)
  let sequence = 0
  function send (message) {
    server.stdin.write(frame(message))
  }

  async function request (method, params) {
    const id = ++sequence
    send({ id, method, params })
    for (;;) {
      const { value, done } = await replies.next()
      assert(!done, 'language server exited during ' + method)
      if (value.method) {
        if (value.id !== undefined && value.method === 'workspace/diagnostic/refresh') {
          send({ id: value.id, result: null })
        } else if (value.id !== undefined) {
          // No optional dynamic client capabilities were advertised.
          send({ id: value.id, error: { code: -32601, message: 'Unsupported ' + value.method } })
        }
        continue
      }
      assert.equal(value.id, id)
      assert(!value.error, JSON.stringify(value.error))
      console.log('LSP', method)
      return value.result
    }
  }

  async function close () {
    server.stdin.end()
    for await (const message of replies) assert(message.method)
    assert.deepEqual(await closed, [0, null])
  }
  return { send, request, close }
}
