const test = require('node:test')
const assert = require('node:assert')
const { bestFood, hungry, starving, armorToWear, threat } = require('./survival')
const { createTasks } = require('./tasks')

const foods = require('minecraft-data')('26.1').foodsByName
const recipes = require('./planner').book(require('minecraft-data')('26.1'))
const vec = (x, y = 0, z = 0) => ({
  x, y, z,
  offset: (dx, dy, dz) => vec(x + dx, y + dy, z + dz),
  minus: (o) => vec(x - o.x, y - o.y, z - o.z),
  distanceTo: (o) => Math.hypot(x - o.x, y - o.y, z - o.z),
  floored: () => vec(Math.floor(x), Math.floor(y), Math.floor(z)),
})
const items = (...names) => names.map((name) => ({ name, count: 1 }))
const mob = (x, name = 'zombie', kind = 'Hostile mobs') => ({ name, kind, position: vec(x) })

test('the best safe food is chosen; harmful and precious ones never', () => {
  assert.equal(bestFood(items('apple', 'cooked_beef', 'bread'), foods).name, 'cooked_beef')
  assert.equal(bestFood(items('rotten_flesh', 'spider_eye', 'poisonous_potato', 'pufferfish', 'chicken', 'golden_apple', 'enchanted_golden_apple', 'chorus_fruit', 'suspicious_stew', 'dirt'), foods), null)
})

test('when to eat, and when it cannot wait', () => {
  assert.ok(!hungry({ food: 20, health: 20 }) && !hungry({ food: 17, health: 20 }))
  assert.ok(hungry({ food: 14, health: 20 }), 'getting hungry')
  assert.ok(hungry({ food: 17, health: 12 }), 'hurt, and food must be high to heal')
  assert.ok(!hungry({ food: 20, health: 5 }), 'full already')
  assert.ok(starving({ food: 6, health: 20 }) && starving({ food: 17, health: 9 }))
  assert.ok(!starving({ food: 12, health: 20 }))
})

test('only better armour is put on, one piece a slot', () => {
  const held = items('iron_helmet', 'leather_helmet', 'diamond_boots', 'leather_chestplate', 'stone_pickaxe')
  const worn = { head: null, torso: { name: 'iron_chestplate' }, legs: null, feet: { name: 'golden_boots' } }
  assert.deepEqual(
    armorToWear(held, worn).map(({ item, slot }) => `${item.name} ${slot}`),
    ['iron_helmet head', 'diamond_boots feet'],
  )
})

test('the nearest hostile creature close by is a threat, others are not', () => {
  const near = (entities) => threat({ entity: { position: vec(0) }, entities }, 8)
  assert.equal(near({ a: mob(30), b: mob(6, 'creeper'), c: mob(4) }).name, 'zombie')
  assert.equal(near({ a: mob(2, 'cow', 'Passive mobs'), b: mob(3, 'enderman'), c: mob(3, 'zombified_piglin'), d: mob(20) }), null)
})

function world({ held = [], food = 20, health = 20, entities = {}, owner = vec(20) } = {}) {
  const worn = {}
  const bot = {
    log: [], food, health, entities,
    entity: { position: vec(0) },
    registry: { foodsByName: foods },
    players: owner ? { Me: { username: 'Me', entity: { position: owner } } } : {},
    inventory: { items: () => held.map((name) => ({ name, count: 1 })), slots: {} },
    getEquipmentDestSlot: (slot) => slot,
    equip: async (item, slot) => {
      bot.log.push(`equip ${item.name} ${slot}`)
      if (slot !== 'hand') bot.inventory.slots[slot] = item
      worn[slot] = item
    },
    consume: async () => {
      bot.log.push('eat ' + worn.hand.name)
      held.splice(held.indexOf(worn.hand.name), 1)
      bot.food = 20
    },
    blockAt: () => null,
    findBlocks: () => [],
    stopDigging: () => {}, clearControlStates: () => {}, chat: () => {},
    pathfinder: {
      moving: false,
      isMoving: () => bot.pathfinder.moving,
      setGoal: (goal) => goal && bot.log.push('go ' + goal.kind),
      goto: () => new Promise(() => {}),
    },
  }
  return bot
}
const goals = {
  GoalFollow: class { constructor() { this.kind = 'follow' } },
  GoalNear: class { constructor() { this.kind = 'near' } },
  GoalInvert: class { constructor() { this.kind = 'away' } },
  GoalLookAtBlock: class { constructor() { this.kind = 'look' } },
}
const make = (bot) => {
  const told = []
  const tasks = createTasks(bot, {
    owner: 'me', goals, recipes, progress: (step) => told.push(step),
    sleep: () => new Promise((r) => setTimeout(r, 1)),
    limits: { follow: 2000, come: 2000, perLog: 2000, perTry: 100, collect: 2000, goal: 2000 },
  })
  return { tasks, told }
}

test('standing about, it eats when hungry and puts on armour', async () => {
  const bot = world({ held: ['bread', 'iron_helmet'], food: 10 })
  await make(bot).tasks.tick()
  assert.deepEqual(bot.log, ['equip bread hand', 'eat bread', 'equip iron_helmet head'])
})

test('nothing to do when well, and no eating while walking or digging', async () => {
  const well = world({ held: ['bread'] })
  await make(well).tasks.tick()
  const walking = world({ held: ['bread'], food: 10 })
  walking.pathfinder.moving = true
  await make(walking).tasks.tick()
  const digging = world({ held: ['bread'], food: 10 })
  digging.targetDigBlock = {}
  await make(digging).tasks.tick()
  assert.deepEqual([...well.log, ...walking.log, ...digging.log], [])
})

test('a monster nearby ends the work and the bot retreats to its owner', async () => {
  const bot = world()
  const { tasks, told } = make(bot)
  const running = tasks.come()
  bot.entities.z = mob(5)
  await tasks.tick()
  assert.equal(tasks.status().task, 'come', 'coming to the owner is already a retreat')
  assert.deepEqual(told, [])
  tasks.stop()
  assert.equal((await running).reason, 'cancelled')
  bot.findBlocks = () => []
  const working = tasks.goal('crafting_table')
  bot.log.length = 0
  await tasks.tick()
  assert.equal((await working).reason, 'danger')
  assert.ok(bot.log.includes('go near'))
})

test('idle with a monster near: it says so once and moves away, even with no owner in sight', async () => {
  const bot = world({ owner: null, entities: { z: mob(4) } })
  const { tasks, told } = make(bot)
  await tasks.tick()
  await tasks.tick()
  assert.deepEqual(told, [{ do: 'flee', item: 'zombie' }])
  assert.equal(bot.log.filter((l) => l === 'go away').length, 1)
})

test('following goes on near a monster', async () => {
  const bot = world({ owner: vec(2), entities: { z: mob(4) } })
  const { tasks, told } = make(bot)
  await tasks.follow()
  bot.log.length = 0
  await tasks.tick()
  assert.equal(tasks.status().task, 'follow')
  assert.deepEqual(bot.log, [])
  assert.deepEqual(told, [])
  tasks.stop()
})

test('a failed bite is harmless and does not run twice at once', async () => {
  const bot = world({ held: ['bread'], food: 5 })
  let bites = 0
  bot.consume = () => {
    bites += 1
    return new Promise((_, reject) => setTimeout(() => reject(new Error('interrupted')), 20))
  }
  const { tasks } = make(bot)
  await Promise.all([tasks.tick(), tasks.tick()])
  assert.equal(bites, 1)
})
