const test = require('node:test')
const assert = require('node:assert')
const { createTasks } = require('./tasks')

const vec = (x, y = 0, z = 0) => ({
  x, y, z,
  offset: (dx, dy, dz) => vec(x + dx, y + dy, z + dz),
  minus: (o) => vec(x - o.x, y - o.y, z - o.z),
  distanceTo: (o) => Math.hypot(x - o.x, y - o.y, z - o.z),
  floored: () => vec(Math.floor(x), Math.floor(y), Math.floor(z)),
})
const goals = {
  GoalFollow: class {}, GoalNear: class { constructor(x, y, z) { this.pos = vec(x, y, z) } },
  GoalInvert: class {}, GoalLookAtBlock: class { constructor(pos) { this.pos = pos } },
  GoalNearXZ: class { constructor(x, z) { this.pos = vec(x, 0, z) } },
}

function world({ held = {}, chest = null, owner = vec(3), blocks = {} } = {}) {
  const pool = { ...held }
  const inside = { ...(chest ?? {}) }
  const map = { ...blocks, ...(chest ? { '5,0,0': 'chest' } : {}) }
  const stacks = (of) => Object.entries(of).filter(([, n]) => n > 0).map(([name, count]) => ({ name, count, type: name }))
  const bot = {
    log: [], health: 20, food: 20, entities: {}, currentWindow: null,
    entity: { position: vec(0) },
    registry: { itemsByName: new Proxy({}, { get: (_, name) => ({ id: name }) }) },
    players: owner ? { Me: { username: 'Me', entity: { position: owner, height: 1.8 } } } : {},
    inventory: { items: () => stacks(pool), slots: {} },
    blockAt: (p) => {
      const name = map[`${p.x},${p.y},${p.z}`] ?? 'air'
      return { name, position: p, boundingBox: name === 'air' ? 'empty' : 'block' }
    },
    findBlocks: ({ matching }) =>
      Object.entries(map).filter(([, name]) => matching({ name })).map(([k]) => vec(...k.split(',').map(Number))),
    canDigBlock: () => true,
    dig: async (block) => {
      delete map[`${block.position.x},${block.position.y},${block.position.z}`]
      pool[block.name] = (pool[block.name] ?? 0) + 1
    },
    lookAt: async () => bot.log.push('look'),
    toss: async (type, meta, count) => {
      pool[type] -= count
      bot.log.push(`toss ${type} ${count}`)
    },
    openContainer: async () => {
      const window = {
        containerItems: () => stacks(inside),
        withdraw: async (type, meta, count) => {
          inside[type] -= count
          pool[type] = (pool[type] ?? 0) + count
          bot.log.push(`withdraw ${type} ${count}`)
        },
      }
      bot.currentWindow = window
      bot.log.push('open')
      return window
    },
    closeWindow: () => {
      bot.log.push('close')
      bot.currentWindow = null
    },
    stopDigging: () => {}, clearControlStates: () => {}, chat: () => {},
    pathfinder: { setGoal: () => {}, goto: async (goal) => (bot.entity.position = goal.pos.offset(-1, 0, 0)) },
  }
  return { bot, pool, inside }
}
const make = (bot, extra = {}) => {
  const told = []
  const tasks = createTasks(bot, {
    owner: 'me', goals, recipes: {}, progress: (step) => told.push(step),
    sleep: () => new Promise((r) => setTimeout(r, 1)),
    limits: { follow: 2000, come: 2000, perLog: 2000, perTry: 200, collect: 2000, goal: 2000 },
    ...extra,
  })
  return { tasks, told }
}

test('hands over what was asked, judged by what is left', async () => {
  const { bot, pool } = world({ held: { oak_log: 3, jungle_log: 2, dirt: 5 } })
  const result = await make(bot).tasks.give('log', 4)
  assert.deepEqual(result, { item: 'log', given: 4, wanted: 4, reason: 'done' })
  assert.equal((pool.oak_log ?? 0) + (pool.jungle_log ?? 0), 1)
  assert.equal(pool.dirt, 5)
  assert.ok(bot.log.indexOf('look') < bot.log.findIndex((l) => l.startsWith('toss')))
})

test('no count means all of it; less than asked and nothing at all are said', async () => {
  const some = world({ held: { torch: 6 } })
  assert.deepEqual(await make(some.bot).tasks.give('torch'), { item: 'torch', given: 6, wanted: 6, reason: 'done' })
  const few = world({ held: { torch: 2 } })
  assert.deepEqual(await make(few.bot).tasks.give('torch', 5), { item: 'torch', given: 2, wanted: 5, reason: 'short' })
  assert.equal((await make(world().bot).tasks.give('torch')).reason, 'dont_have')
})

test('a throw that changes nothing is not counted', async () => {
  const { bot } = world({ held: { torch: 2 } })
  bot.toss = async () => {}
  assert.equal((await make(bot).tasks.give('torch')).given, 0)
})

test('nothing is thrown when the owner cannot be seen or the bad count is asked', async () => {
  const { bot } = world({ held: { torch: 2 }, owner: null })
  await assert.rejects(make(bot).tasks.give('torch'), /owner_unseen/)
  await assert.rejects(make(world().bot).tasks.give('torch', 0), /bad_count/)
  assert.deepEqual(bot.log, [])
})

test('looks into a chest and closes it, taking nothing', async () => {
  const { bot, inside } = world({ chest: { bread: 4, coal: 10 } })
  assert.deepEqual(await make(bot).tasks.chestLook(), { found: true, items: { bread: 4, coal: 10 }, reason: 'done' })
  assert.equal(bot.currentWindow, null)
  assert.deepEqual(inside, { bread: 4, coal: 10 })
  assert.deepEqual(await make(world().bot).tasks.chestLook(), { found: false, items: {}, reason: 'no_chest' })
})

test('takes only what was asked from a chest', async () => {
  const { bot, pool, inside } = world({ chest: { bread: 4, coal: 10 } })
  const result = await make(bot).tasks.chestTake('coal', 3)
  assert.deepEqual(result, { item: 'coal', taken: 3, wanted: 3, reason: 'done' })
  assert.equal(pool.coal, 3)
  assert.deepEqual(inside, { bread: 4, coal: 7 })
  assert.equal(bot.currentWindow, null)
  assert.equal((await make(bot).tasks.chestTake('diamond', 1)).reason, 'not_in_chest')
  assert.equal((await make(world().bot).tasks.chestTake('coal')).reason, 'no_chest')
})

test('stop while the chest is opening closes it and takes nothing', async () => {
  const { bot, pool } = world({ chest: { coal: 10 } })
  const open = bot.openContainer
  let release
  bot.openContainer = () => new Promise((resolve) => (release = () => resolve(open())))
  const { tasks } = make(bot)
  const running = tasks.chestTake('coal', 3)
  await new Promise((r) => setTimeout(r, 20))
  tasks.stop()
  assert.equal((await running).reason, 'cancelled')
  release()
  await new Promise((r) => setTimeout(r, 20))
  assert.equal(bot.currentWindow, null)
  assert.equal(pool.coal, undefined)
})

test('gathering says how far it is', async () => {
  const blocks = {}
  for (let x = 4; x < 7; x++) Object.assign(blocks, { [`${x},0,0`]: 'oak_log', [`${x},1,0`]: 'oak_leaves', [`${x},-1,0`]: 'dirt' })
  const { tasks, told } = make(world({ blocks }).bot, { reportMs: 0 })
  await tasks.collectWood(2)
  assert.deepEqual(told, [
    { do: 'got', item: 'log', count: 1, wanted: 2 },
    { do: 'got', item: 'log', count: 2, wanted: 2 },
  ])
})

// Like the real game: the bot's own inventory only catches up when the chest is closed
test('takes exactly what was asked even while the inventory has not caught up', async () => {
  const { bot, pool, inside } = world({ chest: { oak_log: 5, jungle_log: 5 } })
  const waiting = {}
  const open = bot.openContainer
  bot.openContainer = async () => {
    const window = await open()
    window.withdraw = async (type, meta, count) => {
      inside[type] -= count
      waiting[type] = (waiting[type] ?? 0) + count
    }
    return window
  }
  const close = bot.closeWindow
  bot.closeWindow = (window) => {
    Object.assign(pool, waiting)
    close(window)
  }
  assert.deepEqual(await make(bot).tasks.chestTake('log', 3), { item: 'log', taken: 3, wanted: 3, reason: 'done' })
  assert.equal(inside.oak_log + inside.jungle_log, 7)
})

test('it throws towards the feet, so that what is thrown lands there', async () => {
  const { bot } = world({ held: { torch: 1 } })
  let aimed
  bot.lookAt = async (point) => (aimed = point)
  await make(bot).tasks.give('torch')
  assert.ok(aimed.y < 0.5, String(aimed.y))
})

test('one throw per kind of item, however many stacks it sits in', async () => {
  const { bot, pool } = world({ held: { dirt: 4 } })
  const whole = bot.inventory.items
  bot.inventory.items = () => (pool.dirt ? [{ name: 'dirt', type: 'dirt', count: Math.ceil(pool.dirt / 2) }, { name: 'dirt', type: 'dirt', count: Math.floor(pool.dirt / 2) }].filter((s) => s.count) : whole())
  const result = await make(bot).tasks.give('dirt', 3)
  assert.deepEqual([result.given, result.reason], [3, 'done'])
  assert.deepEqual(bot.log.filter((l) => l.startsWith('toss')), ['toss dirt 3'])
})

test('exploring walks one way and says how far it really got', async () => {
  const { bot } = world()
  const tasks = make(bot).tasks
  assert.deepEqual(await tasks.explore('east'), { direction: 'east', moved: 31, reason: 'done' })
  assert.equal(tasks.status().task, null)
  const stuck = world()
  stuck.bot.pathfinder.goto = async () => {
    throw new Error('No path')
  }
  assert.deepEqual(await make(stuck.bot).tasks.explore('north'), { direction: 'north', moved: 0, reason: 'too_far' })
  await assert.rejects(tasks.explore('up'), /bad_direction/)
})
