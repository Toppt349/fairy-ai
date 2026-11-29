const test = require('node:test')
const assert = require('node:assert')
const { EventEmitter } = require('node:events')
const { createServer } = require('./server')

const tick = () => new Promise((r) => setTimeout(r, 5))

function fakeBot() {
  const bot = new EventEmitter()
  Object.assign(bot, {
    username: 'Fairy',
    quits: 0,
    chats: [],
    quit: () => {
      bot.quits += 1
      bot.emit('end', 'quit')
    },
    chat: (text) => bot.chats.push(text),
  })
  return bot
}

function harness({ spawns = true } = {}) {
  const out = []
  const made = []
  const calls = []
  const loaded = []
  const server = createServer({
    write: (line) => out.push(JSON.parse(line)),
    createBot: (options) => {
      const bot = fakeBot()
      made.push({ bot, options })
      if (spawns) setImmediate(() => bot.emit('spawn'))
      return bot
    },
    load: (bot, owner, extra) => {
      calls.push('load ' + owner)
      loaded.push(extra)
      return {
        goal: async (item, count) => ({ done: true, item, count, reason: 'done' }),
        setHome: () => ({ home: { x: 1, y: 2, z: 3 } }),
        hurt: () => calls.push('hurt'),
        status: () => ({ task: null }),
        follow: async () => ({ arrived: true, distance: 2 }),
        come: async () => {
          throw new Error('owner_unseen')
        },
        collectWood: async (count) => ({ collected: count, wanted: count, reason: 'done' }),
        stop: () => {
          calls.push('stop')
          return { stopped: true, task: null }
        },
        say: (text) => ({ sent: text }),
      }
    },
  })
  let id = 0
  const send = async (method, params) => {
    const mine = ++id
    server.handle(JSON.stringify({ jsonrpc: '2.0', id: mine, method, params }))
    for (let i = 0; i < 100; i++) {
      await tick()
      const reply = out.find((m) => m.id === mine)
      if (reply) return reply
    }
    throw new Error('no reply to ' + method)
  }
  const call = async (name, args = {}) => (await send('tools/call', { name, arguments: args })).result
  return { server, send, call, out, made, calls, loaded }
}

test('introduces itself and lists the nine commands', async () => {
  const { send } = harness()
  assert.equal((await send('initialize', {})).result.serverInfo.name, 'fairy-minecraft')
  const names = (await send('tools/list')).result.tools.map((t) => t.name)
  assert.deepEqual(names, ['join', 'status', 'follow', 'come', 'collect_wood', 'goal', 'set_home', 'say', 'stop'])
})

test('join only ever connects to this computer', async () => {
  const { call, made } = harness()
  const result = await call('join', { port: 25565, owner: 'Me', host: 'example.com' })
  assert.equal(result.isError, false)
  assert.deepEqual(made[0].options, { host: '127.0.0.1', port: 25565, username: 'Fairy', auth: 'offline', version: '26.1.2' })
})

test('bad join values and commands before joining are refused', async () => {
  const { call, made } = harness()
  for (const args of [{ port: 0, owner: 'Me' }, { port: 25565, owner: '' }, { port: 25565, owner: 'a b' }, { port: 25565, owner: 'Fairy' }])
    assert.equal((await call('join', args)).isError, true)
  assert.equal((await call('follow')).structuredContent.error, 'not_joined')
  assert.equal(made.length, 0)
})

test('commands return what the bot measured, and errors by name', async () => {
  const { call } = harness()
  await call('join', { port: 25565, owner: 'Me' })
  assert.deepEqual((await call('follow')).structuredContent, { arrived: true, distance: 2 })
  assert.deepEqual((await call('collect_wood', { count: 3 })).structuredContent.collected, 3)
  assert.equal((await call('come')).structuredContent.error, 'owner_unseen')
  assert.equal((await call('dance')).structuredContent.error, 'unknown_command')
  assert.equal((await call('join', { port: 25565, owner: 'Me' })).structuredContent.error, 'already_joined')
})

test('a saved home is passed on, a broken one refused', async () => {
  const { call, loaded, made } = harness()
  for (const home of [{ x: 1 }, { x: 'a', y: 2, z: 3 }, 'here'])
    assert.equal((await call('join', { port: 25565, owner: 'Me', home })).structuredContent.error, 'bad_home')
  assert.equal(made.length, 0)
  await call('join', { port: 25565, owner: 'Me', home: { x: 1, y: 64, z: -3 } })
  assert.deepEqual(loaded[0].home, { x: 1, y: 64, z: -3 })
})

test('goals, home, progress and health reach their places', async () => {
  const { call, made, calls, out, loaded } = harness()
  await call('join', { port: 25565, owner: 'Me' })
  assert.equal(loaded[0].home, null)
  assert.equal((await call('goal', { item: 'stone_pickaxe' })).structuredContent.count, 1)
  assert.equal((await call('goal', { item: 'chest', count: 3 })).structuredContent.count, 3)
  assert.deepEqual((await call('set_home')).structuredContent.home, { x: 1, y: 2, z: 3 })
  loaded[0].progress({ do: 'gather', item: 'log', count: 3 })
  assert.deepEqual(out.at(-1), { jsonrpc: '2.0', method: 'notifications/progress', params: { do: 'gather', item: 'log', count: 3 } })
  made[0].bot.emit('health')
  assert.ok(calls.includes('hurt'))
})

test('only the owner is heard, and their stop is obeyed at once', async () => {
  const { call, made, out, calls } = harness()
  await call('join', { port: 25565, owner: 'me' })
  const { bot } = made[0]
  bot.emit('chat', 'Stranger', 'หยุด')
  bot.emit('chat', 'Fairy', 'หยุด')
  assert.ok(!calls.includes('stop') && !out.some((m) => m.method))
  bot.emit('chat', 'Me', 'ตามมา')
  bot.emit('chat', 'Me', 'หยุด')
  assert.ok(calls.includes('stop'))
  assert.deepEqual(
    out.filter((m) => m.method === 'notifications/owner_chat').map((m) => m.params),
    [{ message: 'ตามมา', stopped: false }, { message: 'หยุด', stopped: true }],
  )
})

test('a closed server is reported, ends the task and allows joining again', async () => {
  const { call, made, out, calls } = harness()
  await call('join', { port: 25565, owner: 'Me' })
  made[0].bot.emit('end', 'socketClosed')
  assert.ok(calls.includes('stop'))
  assert.deepEqual(out.find((m) => m.method === 'notifications/bot_end').params, { reason: 'socketClosed' })
  assert.equal((await call('status')).structuredContent.error, 'not_joined')
  assert.equal((await call('join', { port: 25565, owner: 'Me' })).isError, false)
})

test('a join that is refused fails and leaves nothing behind', async () => {
  const { call, made } = harness({ spawns: false })
  const waiting = call('join', { port: 25565, owner: 'Me' })
  await tick()
  made[0].bot.emit('error', new Error('ECONNREFUSED'))
  await tick()
  await waiting
  const second = call('join', { port: 25565, owner: 'Me' })
  await tick()
  assert.equal(made.length, 2)
  made[1].bot.emit('spawn')
  await second
})

test('closing takes the bot out of the world', async () => {
  const { call, made, server } = harness()
  await call('join', { port: 25565, owner: 'Me' })
  server.close()
  assert.equal(made[0].bot.quits, 1)
})

test('a line that is not a request is ignored', () => {
  const { server, out } = harness()
  server.handle('not json')
  server.handle('42')
  assert.deepEqual(out, [])
})

test('the bot looks after itself on a steady beat, until it leaves', async () => {
  let beats = 0
  const bot = fakeBot()
  const server = createServer({
    write: () => {},
    createBot: () => (setImmediate(() => bot.emit('spawn')), bot),
    load: () => ({ tick: async () => { beats += 1; throw new Error('a bad beat is harmless') }, stop: () => {} }),
    tickMs: 5,
  })
  server.handle(JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'join', arguments: { port: 25565, owner: 'Me' } } }))
  await new Promise((r) => setTimeout(r, 60))
  assert.ok(beats > 2)
  bot.emit('end', 'socketClosed')
  const after = beats
  await new Promise((r) => setTimeout(r, 30))
  assert.equal(beats, after)
  server.close()
})
