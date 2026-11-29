const test = require('node:test')
const assert = require('node:assert')
const { createTasks } = require('./tasks')

const vec = (x, y = 0, z = 0) => ({
  x, y, z,
  offset: (dx, dy, dz) => vec(x + dx, y + dy, z + dz),
  distanceTo: (o) => Math.hypot(x - o.x, y - o.y, z - o.z),
  floored: () => vec(Math.floor(x), Math.floor(y), Math.floor(z)),
})
const goals = {
  GoalFollow: class { constructor(entity, range) { Object.assign(this, { kind: 'follow', entity, range }) } },
  GoalNear: class { constructor(x, y, z, range) { Object.assign(this, { kind: 'near', x, y, z, range }) } },
  GoalLookAtBlock: class { constructor(pos) { Object.assign(this, { kind: 'look', pos }) } },
}
const key = (p) => `${p.x},${p.y},${p.z}`

// A tiny world: blocks by position, and a path finder that simply teleports
function world({ blocks = {}, owner = vec(20), walks = true } = {}) {
  const bot = {
    log: [],
    health: 20,
    food: 18,
    logs: 0,
    entity: { position: vec(0) },
    entities: {},
    players: owner ? { Me: { username: 'Me', entity: { position: owner } } } : {},
    inventory: { items: () => (bot.logs ? [{ name: 'oak_log', count: bot.logs }] : []) },
    blockAt: (p) => ({ name: blocks[key(p)] ?? 'air', position: p }),
    findBlocks: ({ matching }) =>
      Object.entries(blocks)
        .filter(([, name]) => matching({ name }))
        .map(([k]) => vec(...k.split(',').map(Number)))
        .sort((a, b) => a.distanceTo(bot.entity.position) - b.distanceTo(bot.entity.position)),
    canDigBlock: () => true,
    dig: async (block) => {
      bot.log.push('dig ' + key(block.position))
      delete blocks[key(block.position)]
      bot.logs += 1
    },
    stopDigging: () => bot.log.push('stopDigging'),
    clearControlStates: () => bot.log.push('clear'),
    chat: (text) => bot.log.push('chat ' + text),
    pathfinder: {
      setGoal: (goal) => {
        bot.log.push('goal ' + (goal ? goal.kind : 'none'))
        if (goal?.kind === 'follow' && walks) bot.entity.position = goal.entity.position.offset(-2, 0, 0)
      },
      goto: async (goal) => {
        if (!walks) throw new Error('No path to the goal!')
        const p = goal.pos ?? vec(goal.x, goal.y, goal.z)
        bot.entity.position = p.offset(-1, 0, 0)
      },
    },
  }
  return bot
}
const fast = { follow: 40, come: 40, perLog: 40, perTry: 200, collect: 400 }
const make = (bot) => createTasks(bot, { owner: 'me', goals, sleep: () => new Promise((r) => setTimeout(r, 2)), limits: fast })
const tree = { '5,0,0': 'oak_log', '5,1,0': 'oak_log', '5,2,0': 'oak_log', '5,3,0': 'oak_leaves' }

test('follow reports arrival by measured distance and keeps going', async () => {
  const bot = world()
  const tasks = make(bot)
  assert.deepEqual(await tasks.follow(), { arrived: true, distance: 2 })
  assert.equal(tasks.status().task, 'follow')
  tasks.stop() // The watching goes on until it is told otherwise
})

test('follow that cannot get there says how far it is', async () => {
  const result = await make(world({ walks: false })).follow()
  assert.equal(result.arrived, false)
  assert.equal(result.distance, 20)
})

test('an owner out of sight is an error and nothing moves', async () => {
  const bot = world({ owner: null })
  await assert.rejects(make(bot).follow(), /owner_unseen/)
  await assert.rejects(make(bot).come(), /owner_unseen/)
  assert.ok(!bot.log.some((l) => l.startsWith('goal follow')))
})

test('come is judged by distance, not by the path finder', async () => {
  assert.deepEqual(await make(world()).come(), { arrived: true, distance: 1 })
  assert.deepEqual(await make(world({ walks: false })).come(), { arrived: false, distance: 20 })
})

test('collect stops at the count the inventory shows', async () => {
  const bot = world({ blocks: { ...tree } })
  assert.deepEqual(await make(bot).collectWood(2), { collected: 2, wanted: 2, reason: 'done' })
  assert.equal(bot.log.filter((l) => l.startsWith('dig')).length, 2)
})

test('collect reports a shortfall', async () => {
  assert.deepEqual(await make(world({ blocks: { ...tree } })).collectWood(9), { collected: 3, wanted: 9, reason: 'no_tree' })
})

test('logs without leaves are never dug', async () => {
  const bot = world({ blocks: { '5,0,0': 'oak_log', '5,1,0': 'oak_planks', '6,0,0': 'stripped_oak_log', '6,1,0': 'oak_leaves' } })
  // The stripped log has leaves but is player work; the bare log is too far from any leaves in this world
  const house = world({ blocks: { '5,0,0': 'oak_log', '20,0,0': 'oak_leaves' } })
  assert.equal((await make(house).collectWood(1)).collected, 0)
  assert.ok(!house.log.some((l) => l.startsWith('dig')))
  await make(bot).collectWood(3)
  assert.ok(!bot.log.includes('dig 6,0,0'))
})

test('a dig that adds nothing to the inventory is not counted', async () => {
  const bot = world({ blocks: { ...tree } })
  bot.dig = async () => {}
  assert.equal((await make(bot).collectWood(1)).collected, 0)
})

test('stop during digging: nothing is dug afterwards', async () => {
  const bot = world({ blocks: { ...tree } })
  let finish
  bot.dig = () => {
    bot.log.push('dig')
    return new Promise((resolve) => (finish = resolve))
  }
  const tasks = make(bot)
  const running = tasks.collectWood(3)
  await new Promise((r) => setTimeout(r, 10))
  assert.deepEqual(tasks.stop(), { stopped: true, task: 'collect_wood' })
  assert.equal((await running).reason, 'cancelled')
  finish()
  await new Promise((r) => setTimeout(r, 20))
  assert.equal(bot.log.filter((l) => l === 'dig').length, 1)
  assert.ok(bot.log.includes('stopDigging') && bot.log.includes('goal none'))
  assert.equal(tasks.status().task, null)
})

test('a new order cancels the old one', async () => {
  const bot = world({ walks: false })
  const tasks = make(bot)
  const first = tasks.follow()
  await tasks.come()
  assert.equal((await first).reason, 'cancelled')
})

test('a task has a time limit', async () => {
  const bot = world({ blocks: { ...tree } })
  bot.dig = () => new Promise(() => {})
  assert.equal((await make(bot).collectWood(1)).reason, 'timeout')
})

test('stop while still is harmless; status shows what is measured', () => {
  const tasks = make(world())
  assert.deepEqual(tasks.stop(), { stopped: true, task: null })
  assert.deepEqual(tasks.status(), {
    position: { x: 0, y: 0, z: 0 }, health: 20, food: 18, logs: 0, task: null, ownerDistance: 20, home: false,
  })
})

test('say can never run a server command', () => {
  const bot = world()
  make(bot).say(' //op me\nsecond line ' + 'x'.repeat(300))
  const sent = bot.log.at(-1).slice(5)
  assert.ok(sent.startsWith('op me second line') && sent.length <= 200)
  assert.throws(() => make(bot).say(' / '), /empty/)
})

test('a log with no path is not walked to', async () => {
  const bot = world({ blocks: { ...tree } })
  const walked = []
  const walk = bot.pathfinder.goto
  bot.pathfinder.goto = (goal) => (walked.push(goal.kind === 'look' ? key(goal.pos) : 'item'), walk(goal))
  bot.pathfinder.getPathTo = (moves, goal) => ({ status: key(goal.pos) === '5,0,0' ? 'noPath' : 'success' })
  assert.equal((await make(bot).collectWood(2)).collected, 2)
  assert.ok(!walked.includes('5,0,0'))
})

test('one log that never arrives does not use up the whole job', async () => {
  const bot = world({ blocks: { ...tree } })
  const walk = bot.pathfinder.goto
  let first = true
  bot.pathfinder.goto = (goal) => {
    if (!first) return walk(goal)
    first = false
    return new Promise(() => {})
  }
  const result = await createTasks(bot, {
    owner: 'me', goals, sleep: () => new Promise((r) => setTimeout(r, 2)), limits: { ...fast, perLog: 400, perTry: 20 },
  }).collectWood(2)
  assert.deepEqual(result, { collected: 2, wanted: 2, reason: 'done' })
})

test('come counts as arrived within 4 blocks, like follow', async () => {
  assert.equal((await make(world({ owner: vec(4), walks: false })).come()).arrived, true)
  assert.equal((await make(world({ owner: vec(4.5), walks: false })).come()).arrived, false)
})
