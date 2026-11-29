const test = require('node:test')
const assert = require('node:assert')
const { createTasks } = require('./tasks')
const { book, kind } = require('./planner')

const real = require('minecraft-data')('26.1')
const recipes = book(real)

const vec = (x, y = 0, z = 0) => ({
  x, y, z,
  offset: (dx, dy, dz) => vec(x + dx, y + dy, z + dz),
  minus: (o) => vec(x - o.x, y - o.y, z - o.z),
  distanceTo: (o) => Math.hypot(x - o.x, y - o.y, z - o.z),
  floored: () => vec(Math.floor(x), Math.floor(y), Math.floor(z)),
})
const goals = {
  GoalFollow: class { constructor(entity) { this.entity = entity } },
  GoalNear: class { constructor(x, y, z) { this.pos = vec(x, y, z) } },
  GoalLookAtBlock: class { constructor(pos) { this.pos = pos } },
}
const key = (p) => `${p.x},${p.y},${p.z}`

// A flat world of named blocks with an inventory that follows the recipes
function world({ held = {}, blocks, owner = vec(2, 0, 0) } = {}) {
  const ground = {}
  for (let x = -6; x <= 120; x++) for (let z = -6; z <= 6; z++) ground[key(vec(x, -1, z))] = 'grass_block'
  const trees = {}
  for (let x = 100; x < 108; x++) Object.assign(trees, { [`${x},0,0`]: 'oak_log', [`${x},1,0`]: 'oak_leaves' })
  const stones = { '110,0,0': 'stone', '111,0,0': 'stone', '112,0,0': 'stone', '113,0,0': 'stone' }
  const map = { ...ground, ...(blocks ?? { ...trees, ...stones }) }
  const pool = { ...held }
  const bot = {
    log: [], health: 20, food: 20,
    entity: { position: vec(0) },
    entities: {},
    players: owner ? { Me: { username: 'Me', entity: { position: owner } } } : {},
    // Only names the game has, each its own id
    registry: { itemsByName: new Proxy({}, { get: (_, name) => (real.itemsByName[name] ? { id: name } : undefined) }) },
    currentWindow: null,
    inventory: { items: () => Object.entries(pool).filter(([, n]) => n > 0).map(([name, count]) => ({ name, count })) },
    blockAt: (p) => {
      const name = map[key(p)] ?? 'air'
      return { name, position: p, boundingBox: name === 'air' ? 'empty' : 'block' }
    },
    findBlocks: ({ matching }) =>
      Object.entries(map)
        .filter(([, name]) => matching({ name }))
        .map(([k]) => vec(...k.split(',').map(Number)))
        .sort((a, b) => a.distanceTo(bot.entity.position) - b.distanceTo(bot.entity.position)),
    canDigBlock: () => true,
    dig: async (block) => {
      bot.log.push(`dig ${block.name} ${key(block.position)}`)
      delete map[key(block.position)]
      const mined = { stone: 'cobblestone', iron_ore: 'raw_iron' }[block.name]
      const drop = mined ? (bot.held?.endsWith('_pickaxe') ? mined : null) : block.name
      if (drop) pool[drop] = (pool[drop] ?? 0) + 1
    },
    equip: async (item) => (bot.held = item.name),
    placeBlock: async (under) => {
      const at = under.position.offset(0, 1, 0)
      map[key(at)] = bot.held
      pool[bot.held] -= 1
      bot.log.push('place ' + key(at))
    },
    recipesFor: (name, meta, min, table) => {
      // Like the game: a door or a fence takes planks of its own wood only
      const species = kind(name).startsWith('wooden_') && /_(door|fence|stairs|slab|boat)$/.test(name) ? name.replace(/_(door|fence|stairs|slab|boat)$/, '') : null
      const have = (part) =>
        Object.entries(pool)
          .filter(([n]) => kind(n) === part && (part !== 'planks' || !species || n === species + '_planks'))
          .reduce((sum, [, n]) => sum + n, 0)
      const recipe = (recipes[kind(name)] ?? []).find(
        (r) => (table || !r.table) && Object.entries(r.needs).every(([part, n]) => have(part) >= n),
      )
      return recipe ? [{ name, recipe }] : []
    },
    craft: async ({ name, recipe }, count) => {
      assert.equal(count, 1, 'one craft at a time')
      for (const [part, n] of Object.entries(recipe.needs)) {
        let left = n
        const own = part === 'planks' && /_(door|fence|stairs|slab|boat)$/.test(name) ? name.replace(/_(door|fence|stairs|slab|boat)$/, '_planks') : null
        for (const have of Object.keys(pool).filter((k) => kind(k) === part && (!own || k === own))) {
          const used = Math.min(left, pool[have])
          pool[have] -= used
          left -= used
        }
      }
      // Planks come out of the wood that went in
      const made = name === 'planks' ? 'oak_planks' : name
      pool[made] = (pool[made] ?? 0) + recipe.gives
      bot.log.push('craft ' + made)
    },
    openFurnace: async () => {
      const furnace = {
        slots: [null, null, null],
        inputItem: () => furnace.slots[0],
        fuelItem: () => furnace.slots[1],
        outputItem: () => furnace.slots[2],
        putFuel: async (name, meta, count) => {
          pool[name] -= count
          furnace.slots[1] = { name, count }
        },
        putInput: async (name, meta, count) => {
          pool[name] -= count
          furnace.slots[0] = { name, count }
          const out = { raw_iron: 'iron_ingot', sand: 'glass', oak_log: 'charcoal' }[name]
          setTimeout(() => (furnace.slots[2] = { name: out, count }), 5)
        },
        takeOutput: async () => {
          const out = furnace.slots[2]
          pool[out.name] = (pool[out.name] ?? 0) + out.count
          furnace.slots[2] = null
          bot.log.push('smelted ' + out.name)
        },
      }
      bot.furnace = furnace
      bot.currentWindow = furnace
      return furnace
    },
    closeWindow: () => {
      bot.log.push('close')
      bot.currentWindow = null
    },
    stopDigging: () => {}, clearControlStates: () => {}, chat: () => {},
    pathfinder: { setGoal: () => {}, goto: async (goal) => (bot.entity.position = goal.pos.offset(-1, 0, 0)) },
  }
  return { bot, pool, map }
}

function make(bot, extra = {}) {
  const progress = []
  const tasks = createTasks(bot, {
    owner: 'me', goals, recipes,
    sleep: () => new Promise((r) => setTimeout(r, 1)),
    limits: { follow: 50, come: 50, perLog: 2000, perTry: 200, collect: 4000, goal: 4000 },
    progress: (step) => progress.push(step),
    ...extra,
  })
  return { tasks, progress }
}
const farHome = { x: 500, y: 0, z: 500 }

test('from nothing to a stone pickaxe, judged by the inventory', async () => {
  const { bot, pool } = world()
  const { tasks, progress } = make(bot, { home: farHome })
  assert.deepEqual(await tasks.goal('stone_pickaxe'), { done: true, item: 'stone_pickaxe', count: 1, reason: 'done' })
  assert.equal(pool.stone_pickaxe, 1)
  assert.equal(pool.wooden_pickaxe, 1)
  assert.ok(progress.some((s) => s.do === 'gather' && s.item === 'cobblestone'))
})

test('what is already held is not made again, and a second order has nothing to do', async () => {
  const { bot } = world({ held: { wooden_pickaxe: 1, stick: 2, crafting_table: 1 } })
  const { tasks } = make(bot, { home: farHome })
  assert.equal((await tasks.goal('stone_pickaxe')).done, true)
  assert.ok(!bot.log.some((l) => l.includes('oak_log')))
  const before = bot.log.length
  assert.equal((await tasks.goal('stone_pickaxe')).done, true)
  assert.equal(bot.log.length, before)
})

test('without a home nothing but trees is dug', async () => {
  const { bot } = world()
  const { tasks } = make(bot)
  const result = await tasks.goal('stone_pickaxe')
  assert.equal(result.done, false)
  assert.equal(result.reason, 'need_home')
  assert.ok(bot.log.filter((l) => l.startsWith('dig')).every((l) => l.includes('_log')))
})

test('inside the home radius nothing is dug and nothing is placed', async () => {
  const { bot } = world()
  const { tasks } = make(bot, { home: { x: 100, y: 0, z: 0 } })
  const result = await tasks.goal('stone_pickaxe')
  assert.equal(result.done, false)
  assert.ok(!bot.log.some((l) => l.startsWith('dig')))
  assert.equal((await tasks.collectWood(1)).collected, 0)
  const near = world({ held: { crafting_table: 1, stick: 2, oak_planks: 3 } })
  const placed = await make(near.bot, { home: { x: 0, y: 0, z: 0 } }).tasks.goal('wooden_pickaxe')
  assert.equal(placed.reason, 'no_spot')
  assert.ok(!near.bot.log.some((l) => l.startsWith('place')))
})

test('set home uses where the owner stands, and needs to see them', () => {
  const { tasks } = make(world().bot)
  assert.deepEqual(tasks.setHome(), { home: { x: 2, y: 0, z: 0 } })
  assert.equal(tasks.status().home, true)
  assert.throws(() => make(world({ owner: null }).bot).tasks.setHome(), /owner_unseen/)
})

test('a craft that adds nothing ends the goal instead of repeating for ever', async () => {
  const { bot } = world({ held: { oak_log: 3 } })
  let crafts = 0
  bot.craft = async () => (crafts += 1)
  const result = await make(bot).tasks.goal('crafting_table')
  assert.equal(result.done, false)
  assert.ok(crafts <= 2, String(crafts))
})

test('stop ends the goal: nothing more is dug or crafted', async () => {
  const { bot } = world()
  const { tasks } = make(bot, { home: farHome })
  let release
  bot.craft = () => new Promise((resolve) => (release = resolve))
  const running = tasks.goal('stone_pickaxe')
  await new Promise((r) => setTimeout(r, 200))
  assert.ok(release, 'should be crafting')
  tasks.stop()
  assert.equal((await running).reason, 'cancelled')
  const after = bot.log.length
  release()
  await new Promise((r) => setTimeout(r, 50))
  assert.equal(bot.log.length, after)
})

test('low health ends the job and the bot goes back to the owner', async () => {
  const { bot } = world()
  const walked = []
  bot.pathfinder.setGoal = (goal) => goal && walked.push(goal)
  const { tasks } = make(bot, { home: farHome })
  bot.craft = () => new Promise(() => {})
  const running = tasks.goal('stone_pickaxe')
  await new Promise((r) => setTimeout(r, 100))
  bot.health = 15
  tasks.hurt()
  assert.equal(tasks.status().task, 'goal')
  bot.health = 9
  tasks.hurt()
  assert.equal((await running).reason, 'low_health')
  assert.equal(walked.length, 1)
})

test('an unknown goal is refused, an unreachable one names what is missing, and nothing is started', async () => {
  const { bot } = world()
  const { tasks, progress } = make(bot)
  await assert.rejects(tasks.goal('nonsense'), /unknown_goal/)
  await assert.rejects(tasks.goal('stick', 0), /bad_count/)
  assert.deepEqual(await tasks.goal('diamond_sword'), { done: false, item: 'diamond_sword', count: 1, reason: 'missing:diamond' })
  assert.equal(bot.log.length, 0)
  assert.deepEqual(progress, [])
})

const ores = () => {
  const blocks = {}
  for (let x = -6; x <= 140; x++) for (let z = -6; z <= 6; z++) blocks[`${x},-1,0`] = 'grass_block'
  for (let x = 100; x < 108; x++) Object.assign(blocks, { [`${x},0,0`]: 'oak_log', [`${x},1,0`]: 'oak_leaves' })
  for (let x = 110; x < 122; x++) blocks[`${x},0,0`] = 'stone'
  for (let x = 130; x < 134; x++) blocks[`${x},0,0`] = 'iron_ore'
  return blocks
}

test('from nothing to an iron pickaxe: ore, furnace, fuel and all', async () => {
  const { bot, pool } = world({ blocks: ores() })
  const { tasks, progress } = make(bot, { home: farHome })
  const result = await tasks.goal('iron_pickaxe')
  assert.deepEqual(result, { done: true, item: 'iron_pickaxe', count: 1, reason: 'done' })
  assert.equal(pool.iron_pickaxe, 1)
  assert.ok(bot.log.includes('smelted iron_ingot') && bot.log.includes('close'))
  assert.ok(progress.some((s) => s.do === 'smelt') && progress.some((s) => s.item === 'raw_iron'))
})

test('several of a thing are made when asked', async () => {
  const { bot, pool } = world({ blocks: ores() })
  assert.equal((await make(bot, { home: farHome }).tasks.goal('chest', 2)).done, true)
  assert.ok(pool.chest >= 2)
})

// The furnace at 1,0,0 holds somebody's food; any other is empty
function taken(bot) {
  const open = bot.openFurnace
  const opened = []
  bot.openFurnace = async (block) => {
    const furnace = await open()
    opened.push(key(block.position))
    if (key(block.position) === '1,0,0') furnace.slots[2] = { name: 'cooked_beef', count: 3 }
    return furnace
  }
  return opened
}

test('a furnace somebody is using is left alone and another one is made', async () => {
  const { bot, pool, map } = world({ held: { raw_iron: 1, oak_planks: 4, cobblestone: 8, crafting_table: 1 }, blocks: ores() })
  map['1,0,0'] = 'furnace'
  const opened = taken(bot)
  const result = await make(bot).tasks.goal('iron_ingot')
  assert.equal(result.done, true, result.reason)
  assert.equal(pool.cooked_beef, undefined)
  assert.equal(opened[0], '1,0,0')
  assert.ok(opened.length === 2 && opened[1] !== '1,0,0', opened.join(' '))
  assert.equal(Object.values(map).filter((name) => name === 'furnace').length, 2)
})

test('a taken furnace and no way to make another ends the goal, taking nothing', async () => {
  const { bot, pool, map } = world({ held: { raw_iron: 1, oak_planks: 4 }, blocks: ores() })
  map['1,0,0'] = 'furnace'
  const opened = taken(bot)
  const result = await make(bot).tasks.goal('iron_ingot')
  assert.equal(result.reason, 'need_home')
  assert.deepEqual(opened, ['1,0,0'])
  assert.equal(pool.cooked_beef, undefined)
  assert.equal(pool.raw_iron, 1)
})

test('stop while the furnace works closes it and takes nothing', async () => {
  const { bot, pool, map } = world({ held: { raw_iron: 1, oak_planks: 4 }, blocks: ores() })
  map['1,0,0'] = 'furnace'
  const open = bot.openFurnace
  bot.openFurnace = async () => {
    const furnace = await open()
    furnace.putInput = async () => {}
    return furnace
  }
  const { tasks } = make(bot)
  const running = tasks.goal('iron_ingot')
  await new Promise((r) => setTimeout(r, 100))
  tasks.stop()
  assert.equal((await running).reason, 'cancelled')
  assert.ok(bot.log.includes('close'))
  assert.equal(pool.iron_ingot, undefined)
})

test('no work is started while health is low', async () => {
  const { bot } = world()
  bot.health = 6
  const { tasks, progress } = make(bot, { home: farHome })
  assert.deepEqual(await tasks.goal('stone_pickaxe'), { done: false, item: 'stone_pickaxe', count: 1, reason: 'low_health' })
  assert.deepEqual(await tasks.collectWood(1), { collected: 0, wanted: 1, reason: 'low_health' })
  assert.equal(bot.log.length, 0)
  assert.deepEqual(progress, [])
})

test('a log whose wood would land close by is taken before a nearer one high up', async () => {
  const blocks = {}
  for (let x = -6; x <= 120; x++) blocks[`${x},-1,0`] = 'grass_block'
  Object.assign(blocks, { '101,8,0': 'oak_log', '101,9,0': 'oak_leaves', '105,0,0': 'oak_log', '105,1,0': 'oak_leaves' })
  const { bot } = world({ blocks })
  assert.equal((await make(bot).tasks.collectWood(1)).collected, 1)
  assert.equal(bot.log.find((l) => l.startsWith('dig')), 'dig oak_log 105,0,0')
})

test('wood that fell far below is still picked up', async () => {
  const { bot, pool, map } = world()
  bot.dig = async (block) => {
    delete map[key(block.position)]
    const p = block.position.offset(1, -9, 0)
    bot.entities.drop = { name: 'item', position: p }
  }
  const walk = bot.pathfinder.goto
  bot.pathfinder.goto = async (goal) => {
    await walk(goal)
    if (bot.entities.drop && key(goal.pos) === key(bot.entities.drop.position)) {
      delete bot.entities.drop
      pool.oak_log = (pool.oak_log ?? 0) + 1
    }
  }
  assert.deepEqual(await make(bot).tasks.collectWood(1), { collected: 1, wanted: 1, reason: 'done' })
})

test('where digging is allowed an unfinished path search is still walked', async () => {
  const { bot } = world()
  bot.pathfinder.getPathTo = () => ({ status: 'partial' })
  bot.pathfinder.movements = { canDig: false }
  assert.equal((await make(bot).tasks.collectWood(1)).collected, 0)
  bot.pathfinder.movements = { canDig: true }
  assert.equal((await make(bot).tasks.collectWood(1)).collected, 1)
})

test('being stopped by the home radius is said, not "no tree"', async () => {
  const inside = make(world().bot, { home: { x: 100, y: 0, z: 0 } }).tasks
  assert.equal((await inside.collectWood(1)).reason, 'in_home')
  assert.equal((await inside.goal('wooden_pickaxe')).reason, 'in_home')
  // The bot stands at home and finds nothing it can use outside it
  const standing = make(world({ blocks: {} }).bot, { home: { x: 0, y: 0, z: 0 } }).tasks
  assert.equal((await standing.collectWood(1)).reason, 'in_home')
  // Far from home, nothing around is just that
  const away = make(world({ blocks: {} }).bot, { home: farHome }).tasks
  assert.equal((await away.collectWood(1)).reason, 'no_tree')
})

const up = vec(2, 6, 0)
const roomy = { follow: 4000, come: 4000, perLog: 4000, perTry: 200, collect: 4000, goal: 4000 }
const dug = (bot) => bot.log.filter((l) => l.startsWith('dig grass_block')).length

test('before climbing to the owner it fetches dirt to stand on', async () => {
  const { bot, pool } = world({ owner: up })
  const { tasks, progress } = make(bot, { home: farHome, limits: roomy })
  await tasks.come()
  assert.ok(pool.grass_block >= 7, String(pool.grass_block))
  assert.deepEqual(progress[0], { do: 'gather', item: 'filler', count: 8 })
  assert.equal(tasks.status().task, null)
})

test('no dirt is dug without a home, with enough held, or on the level', async () => {
  for (const [options, extra] of [
    [{ owner: up }, {}],
    [{ owner: up, held: { dirt: 20 } }, { home: farHome }],
    [{}, { home: farHome }],
  ]) {
    const { bot } = world(options)
    await make(bot, extra).tasks.come()
    assert.equal(dug(bot), 0)
  }
})

test('following keeps watching: when the owner climbs, dirt is fetched and following goes on', async () => {
  const { bot, pool } = world()
  const walked = []
  bot.pathfinder.setGoal = (goal) => {
    walked.push(goal?.entity ? 'follow' : 'none')
    if (goal?.entity) bot.entity.position = goal.entity.position.offset(-2, 0, 0)
  }
  const { tasks } = make(bot, { home: farHome, limits: roomy })
  assert.equal((await tasks.follow()).arrived, true)
  assert.equal(dug(bot), 0)
  bot.players.Me.entity.position = vec(2, 12, 0)
  for (let i = 0; i < 300 && !(pool.grass_block > 0 && walked.at(-1) === 'follow'); i++)
    await new Promise((r) => setTimeout(r, 10))
  assert.ok(pool.grass_block > 0)
  assert.equal(walked.at(-1), 'follow')
  assert.equal(tasks.status().task, 'follow')
  tasks.stop()
  const after = bot.log.length
  await new Promise((r) => setTimeout(r, 50))
  assert.equal(bot.log.length, after)
})

test('its own interrupted smelting is taken back, not mistaken for somebody else', async () => {
  const { bot, pool, map } = world({ held: { raw_iron: 1, oak_planks: 4 }, blocks: ores() })
  map['1,0,0'] = 'furnace'
  const slots = [null, null, null] // The furnace keeps its contents between visits
  let finish = false
  const open = bot.openFurnace
  bot.openFurnace = async () => {
    const furnace = await open()
    furnace.slots = slots
    furnace.putInput = async (name, meta, count) => {
      pool[name] -= count
      slots[0] = { name, count }
      if (finish) slots.splice(0, 3, null, null, { name: 'iron_ingot', count })
    }
    for (const [method, index] of [['takeInput', 0], ['takeFuel', 1], ['takeOutput', 2]])
      furnace[method] = async () => {
        pool[slots[index].name] = (pool[slots[index].name] ?? 0) + slots[index].count
        slots[index] = null
      }
    return furnace
  }
  const { tasks } = make(bot)
  const running = tasks.goal('iron_ingot')
  await new Promise((r) => setTimeout(r, 100))
  tasks.stop()
  assert.equal((await running).reason, 'cancelled')
  assert.equal(slots[0].name, 'raw_iron')
  finish = true
  assert.equal((await tasks.goal('iron_ingot')).done, true)
  assert.equal(pool.iron_ingot, 1)
  assert.deepEqual(slots, [null, null, null])
})

test('asked for an oak door with jungle wood, a jungle door is made', async () => {
  const { bot, pool } = world({ held: { jungle_planks: 8, crafting_table: 1 } })
  const result = await make(bot).tasks.goal('oak_door')
  assert.deepEqual([result.done, result.item], [true, 'wooden_door'], result.reason)
  assert.ok(pool.jungle_door >= 1 && !pool.oak_door)
  const made = pool.jungle_door
  bot.lookAt = async () => {}
  bot.toss = async (type, meta, count) => (pool[type] -= count)
  bot.inventory.items = () => Object.entries(pool).filter(([, n]) => n > 0).map(([name, count]) => ({ name, count, type: name }))
  const given = await make(bot).tasks.give('oak_door')
  assert.deepEqual([given.item, given.given], ['wooden_door', made])
})

test('a door needs one kind of wood: more of that kind is fetched when it is mixed', async () => {
  const { bot, pool } = world({ held: { jungle_planks: 4, oak_planks: 4, crafting_table: 1 } })
  const result = await make(bot).tasks.goal('wooden_door')
  assert.equal(result.done, true, result.reason)
  assert.ok(bot.log.some((l) => l.startsWith('dig oak_log')), bot.log.join(' | '))
  assert.ok(pool.oak_door >= 1)
})
