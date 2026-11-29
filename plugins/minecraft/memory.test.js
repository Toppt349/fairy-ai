const test = require('node:test')
const assert = require('node:assert')
const { createTasks } = require('./tasks')

const vec = (x, y = 0, z = 0) => ({
  x, y, z,
  offset: (dx, dy, dz) => vec(x + dx, y + dy, z + dz),
  minus: (o) => vec(x - o.x, y - o.y, z - o.z),
  distanceTo: (o) => Math.hypot(x - o.x, y - o.y, z - o.z),
  floored: () => vec(Math.floor(x), Math.floor(y), Math.floor(z)),
  clone: () => vec(x, y, z),
})
const goals = {
  GoalFollow: class {}, GoalNear: class { constructor(x, y, z) { this.pos = vec(x, y, z) } },
  GoalInvert: class {}, GoalLookAtBlock: class {}, GoalNearXZ: class {},
}

function world({ held = {}, owner = vec(3), walks = true } = {}) {
  const pool = { ...held }
  const bot = {
    log: [], health: 20, food: 20, entities: {}, currentWindow: null,
    entity: { position: vec(0) },
    players: owner ? { Me: { username: 'Me', entity: { position: owner } } } : {},
    inventory: {
      items: () => Object.entries(pool).filter(([, n]) => n > 0).map(([name, count]) => ({ name, count })),
      slots: { 5: { name: 'iron_helmet' } },
    },
    getEquipmentDestSlot: (slot) => ({ head: 5, torso: 6, legs: 7, feet: 8 })[slot],
    equip: async () => {},
    stopDigging: () => {}, clearControlStates: () => {}, chat: () => {},
    pathfinder: {
      setGoal: () => {},
      goto: async (goal) => {
        if (!walks) throw new Error('No path')
        bot.entity.position = goal.pos
        // What lies where it arrives is picked up
        for (const [id, drop] of Object.entries(bot.entities))
          if (drop.position.distanceTo(goal.pos) <= 1.5) {
            pool[drop.item] = (pool[drop.item] ?? 0) + drop.count
            delete bot.entities[id]
          }
      },
    },
  }
  return { bot, pool }
}
const make = (bot, extra = {}) =>
  createTasks(bot, {
    owner: 'me', goals, recipes: {},
    sleep: () => new Promise((r) => setTimeout(r, 1)),
    limits: { follow: 2000, come: 2000, perLog: 2000, perTry: 200, collect: 2000, goal: 2000 },
    ...extra,
  })

test('what it holds and wears is listed', () => {
  const { bot } = world({ held: { torch: 4, dirt: 2 } })
  assert.deepEqual(make(bot).inventory(), { items: { torch: 4, dirt: 2 }, wearing: ['iron_helmet'] })
})

test('a death tells where, and what was held a moment before', async () => {
  const { bot, pool } = world({ held: { torch: 4 } })
  const tasks = make(bot)
  await tasks.tick() // The last look at what is held while alive
  bot.entity.position = vec(30.7, 64, -2.2)
  delete pool.torch // The server empties the pockets
  assert.deepEqual(tasks.died(), { x: 30, y: 64, z: -3, lost: { torch: 4 } })
})

test('it goes back for what it dropped, judged by what it holds again', async () => {
  const { bot, pool } = world({ held: { torch: 4, dirt: 2 } })
  const tasks = make(bot)
  await tasks.tick()
  bot.entity.position = vec(30, 0, 0)
  tasks.died()
  delete pool.torch
  delete pool.dirt
  bot.entity.position = vec(0)
  bot.entities = { 1: { name: 'item', position: vec(31, 0, 0), item: 'torch', count: 4 } }
  const result = await tasks.recover()
  assert.deepEqual(result, { got: { torch: 4 }, missing: { dirt: 2 }, reason: 'short' })
  // Once: there is nothing left to go back for
  assert.equal((await tasks.recover()).reason, 'no_death')
})

test('no way back, nothing to recover and too late are said', async () => {
  assert.equal((await make(world().bot).recover()).reason, 'no_death')
  const stuck = world({ held: { torch: 1 }, walks: false })
  const tasks = make(stuck.bot)
  await tasks.tick()
  tasks.died()
  delete stuck.pool.torch
  assert.equal((await tasks.recover()).reason, 'too_far')
  let now = 1000
  const late = world({ held: { torch: 1 } })
  const slow = make(late.bot, { clock: () => now })
  await slow.tick()
  slow.died()
  now += 6 * 60 * 1000
  assert.equal((await slow.recover()).reason, 'too_late')
})

test('dying with empty pockets leaves nothing to go back for', async () => {
  const tasks = make(world().bot)
  await tasks.tick()
  assert.deepEqual(tasks.died().lost, {})
  assert.equal((await tasks.recover()).reason, 'no_death')
})

test('a spot is marked where the owner stands, and walked to', async () => {
  const { bot } = world({ owner: vec(8.9, 1, -0.5) })
  const tasks = make(bot)
  assert.deepEqual(tasks.mark(), { x: 8, y: 1, z: -1 })
  assert.deepEqual(await tasks.goto({ x: 50, y: 0, z: 0 }), { arrived: true, distance: 0, reason: 'done' })
  assert.equal(tasks.status().task, null)
  assert.throws(() => make(world({ owner: null }).bot).mark(), /owner_unseen/)
  await assert.rejects(tasks.goto({ x: 'a', y: 0, z: 0 }), /bad_place/)
  const blocked = make(world({ walks: false }).bot)
  assert.deepEqual(await blocked.goto({ x: 50, y: 0, z: 0 }), { arrived: false, distance: 50, reason: 'too_far' })
})

test('stop ends a walk to a spot', async () => {
  const { bot } = world()
  bot.pathfinder.goto = () => new Promise(() => {})
  const tasks = make(bot)
  const walking = tasks.goto({ x: 50, y: 0, z: 0 })
  await new Promise((r) => setTimeout(r, 10))
  tasks.stop()
  assert.equal((await walking).reason, 'cancelled')
})

test('a walk that stops getting closer is given up', async () => {
  const { bot } = world()
  bot.pathfinder.goto = () => new Promise(() => {})
  const tasks = make(bot, { limits: { follow: 2000, come: 2000, perLog: 2000, perTry: 200, collect: 5000, goal: 2000, stall: 40 } })
  const result = await tasks.goto({ x: 50, y: 0, z: 0 })
  assert.deepEqual(result, { arrived: false, distance: 50, reason: 'too_far' })
})

test('what has not appeared yet at the spot is looked for once more', async () => {
  const { bot, pool } = world({ held: { torch: 2 } })
  const tasks = make(bot)
  await tasks.tick()
  bot.entity.position = vec(30, 0, 0)
  tasks.died()
  delete pool.torch
  bot.entity.position = vec(0)
  const walk = bot.pathfinder.goto
  let calls = 0
  bot.pathfinder.goto = async (goal) => {
    calls += 1
    await walk(goal)
    // The server tells of the dropped things only after the bot has been there a moment
    if (calls === 1) setTimeout(() => (bot.entities = { 1: { name: 'item', position: vec(31, 0, 0), item: 'torch', count: 2 } }), 0)
  }
  assert.deepEqual(await tasks.recover(), { got: { torch: 2 }, missing: {}, reason: 'done' })
})
