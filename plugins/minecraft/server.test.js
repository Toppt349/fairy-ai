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

test('introduces itself and lists the commands', async () => {
  const { send } = harness()
  assert.equal((await send('initialize', {})).result.serverInfo.name, 'fairy-minecraft')
  const names = (await send('tools/list')).result.tools.map((t) => t.name)
  assert.deepEqual(names, ['join', 'status', 'follow', 'come', 'collect_wood', 'goal', 'set_home', 'give', 'chest_take', 'chest_look', 'inventory', 'recover', 'mark', 'goto', 'explore', 'say', 'stop'])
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

test('a death is reported, and after coming back the bot fetches its things once', async () => {
  const out = []
  const bot = fakeBot()
  const calls = []
  const server = createServer({
    write: (line) => out.push(JSON.parse(line)),
    createBot: () => (setImmediate(() => bot.emit('spawn')), bot),
    load: () => ({
      stop: () => calls.push('stop'),
      died: () => ({ x: 1, y: 2, z: 3, lost: { torch: 1 } }),
      recover: async () => (calls.push('recover'), { got: { torch: 1 }, missing: {}, reason: 'done' }),
    }),
    respawnMs: 5,
  })
  server.handle(JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'join', arguments: { port: 25565, owner: 'Me' } } }))
  await new Promise((r) => setTimeout(r, 20))
  bot.emit('death')
  assert.deepEqual(out.find((m) => m.method === 'notifications/death').params, { x: 1, y: 2, z: 3, lost: { torch: 1 } })
  assert.ok(!calls.includes('recover'), 'not before it is alive again')
  bot.emit('spawn')
  await new Promise((r) => setTimeout(r, 30))
  assert.equal(out.find((m) => m.method === 'notifications/recovered').params.reason, 'done')
  bot.emit('spawn') // A change of world is not a death
  await new Promise((r) => setTimeout(r, 30))
  assert.equal(calls.filter((c) => c === 'recover').length, 1)
  server.close()
})

// A bot the server keeps putting back where it was: its picture of the blocks is wrong
function dragged(extra = {}) {
  const out = []
  const made = []
  const calls = []
  const server = createServer({
    write: (line) => out.push(JSON.parse(line)),
    createBot: () => {
      const bot = fakeBot()
      bot.entity = {
        position: {
          x: 0,
          distanceTo(other) {
            return Math.abs(this.x - other.x)
          },
          clone() {
            return { x: this.x }
          },
        },
      }
      made.push(bot)
      setImmediate(() => bot.emit('spawn'))
      return bot
    },
    load: () => ({ stop: () => calls.push('stop') }),
    ...extra,
  })
  server.handle(JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'join', arguments: { port: 25565, owner: 'Me' } } }))
  return { server, out, made, calls }
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

test('put back again and again without moving: it leaves and comes in afresh, saying so', async () => {
  const { server, out, made, calls } = dragged()
  await wait(20)
  for (let i = 0; i < 25; i++) made[0].emit('forcedMove')
  await wait(30)
  assert.equal(made.length, 2)
  assert.equal(made[0].quits, 1)
  assert.ok(calls.includes('stop'))
  assert.ok(!out.some((m) => m.method === 'notifications/bot_end'), 'the owner is not told it left for good')
  assert.ok(out.some((m) => m.method === 'notifications/progress' && m.params.do === 'rejoin'))
  // Once a minute at the most
  for (let i = 0; i < 25; i++) made[1].emit('forcedMove')
  await wait(30)
  assert.equal(made.length, 2)
  server.close()
})

test('a few corrections, or corrections while it still gets somewhere, are normal', async () => {
  const { server, made } = dragged()
  await wait(20)
  for (let i = 0; i < 5; i++) made[0].emit('forcedMove')
  for (let i = 0; i < 40; i++) {
    made[0].entity.position.x = i
    made[0].emit('forcedMove')
  }
  await wait(30)
  assert.equal(made.length, 1)
  server.close()
})
