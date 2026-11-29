const test = require('node:test')
const assert = require('node:assert')
const { plan, book, kind, SMELT, GATHER } = require('./planner')

const real = book(require('minecraft-data')('26.1'))
const short = (steps) => steps.map((s) => (s.do === 'place' ? `place ${s.item}` : `${s.do} ${s.item} ${s.count ?? s.times}`))

// Walks a plan through: nothing may be used that is not there, and the goal must be held at the end
function carryOut(goal, held, around = {}, count = 1) {
  const pool = {}
  const add = (name, n) => (pool[name] = (pool[name] ?? 0) + n)
  for (const [name, n] of Object.entries(held)) add(kind(name), n)
  const placed = { ...around }
  const steps = plan(goal, held, { ...around, count, book: real })
  for (const step of steps) {
    if (step.do === 'gather') {
      const tool = GATHER[step.item].tool
      if (tool) assert.ok(Object.keys(pool).some((n) => n.endsWith('_pickaxe') && pool[n] > 0), `${goal}: no pickaxe for ${step.item}`)
      add(step.item, step.count)
    } else if (step.do === 'place') {
      add(step.item, -1)
      placed[step.item] = true
    } else if (step.do === 'smelt') {
      assert.ok(placed.furnace, `${goal}: no furnace`)
      add(step.input, -step.count)
      add(step.fuel, -step.burn)
      add(step.item, step.count)
    } else {
      if (step.table) assert.ok(placed.crafting_table, `${goal}: no table for ${step.item}`)
      for (const [part, n] of Object.entries(step.needs)) add(part, -n * step.times)
      add(step.item, step.gives * step.times)
    }
    for (const [name, n] of Object.entries(pool)) assert.ok(n >= 0, `${goal}: ${name} went to ${n}`)
  }
  assert.ok(pool[goal] >= count, `${goal}: ended with ${pool[goal]}`)
  return steps
}

test('a stone pickaxe from nothing, wood first', () => {
  const steps = carryOut('stone_pickaxe', {})
  assert.equal(steps[0].item, 'log')
  assert.deepEqual(
    short(steps).filter((s) => !s.includes('planks') && !s.includes('log')),
    ['craft stick 1', 'craft crafting_table 1', 'place crafting_table', 'craft wooden_pickaxe 1', 'gather cobblestone 3', 'craft stone_pickaxe 1'],
  )
})

test('iron tools go through ore, furnace and fuel', () => {
  const steps = carryOut('iron_pickaxe', {})
  const text = short(steps)
  for (const wanted of ['gather raw_iron 3', 'place furnace', 'smelt iron_ingot 3', 'craft iron_pickaxe 1'])
    assert.ok(text.includes(wanted), `${wanted} in ${text.join(' | ')}`)
  assert.ok(text.indexOf('craft stone_pickaxe 1') < text.indexOf('gather raw_iron 3'), 'iron needs a stone pickaxe')
})

test('many different things can be planned from the real recipes, every one workable', () => {
  for (const goal of ['chest', 'furnace', 'stone_sword', 'stone_axe', 'wooden_shovel', 'torch', 'iron_helmet', 'iron_chestplate', 'shield', 'ladder', 'bowl', 'glass', 'charcoal', 'copper_ingot', 'bucket'])
    for (const held of [{}, { oak_log: 5 }, { stone_pickaxe: 1, cobblestone: 20 }])
      carryOut(goal, held)
  carryOut('torch', {}, {}, 8)
  carryOut('chest', {}, { crafting_table: true }, 2)
})

test('what is held is used first, and having it already means nothing to do', () => {
  assert.deepEqual(plan('iron_pickaxe', { iron_pickaxe: 1 }, { book: real }), [])
  assert.deepEqual(short(plan('iron_pickaxe', { iron_ingot: 3, stick: 2 }, { book: real, crafting_table: true })), ['craft iron_pickaxe 1'])
  const sticks = short(plan('stick', { bamboo: 2 }, { book: real }))
  assert.deepEqual(sticks, ['craft stick 1'])
  assert.ok(!short(carryOut('torch', { coal: 1 })).some((s) => s.includes('smelt')))
})

test('an iron pickaxe mines iron; a wooden or golden one is not enough', () => {
  const need = (held) => short(plan('raw_iron', held, { book: real, crafting_table: true }))
  assert.deepEqual(need({ iron_pickaxe: 1 }), ['gather raw_iron 1'])
  assert.ok(need({ wooden_pickaxe: 1, stick: 2, cobblestone: 3 }).includes('craft stone_pickaxe 1'))
  assert.ok(need({ golden_pickaxe: 1, stick: 2, cobblestone: 3 }).some((s) => s.startsWith('craft stone_pickaxe')))
})

test('circles are not followed for ever, and the missing thing is named', () => {
  const loop = {
    ingot: [{ gives: 9, needs: { block: 1 }, table: false }],
    block: [{ gives: 1, needs: { ingot: 9 }, table: true }],
  }
  assert.throws(() => plan('ingot', {}, { book: loop }), /missing:(ingot|block)/)
  assert.throws(() => plan('diamond_pickaxe', {}, { book: real }), /missing:diamond/)
  assert.throws(() => plan('bread', {}, { book: real }), /missing:wheat/)
  assert.throws(() => plan('white_bed', {}, { book: real }), /missing:/)
})

test('an unknown goal is refused', () => {
  for (const goal of ['nonsense', 'constructor', ''])
    assert.throws(() => plan(goal, {}, { book: real }), /unknown_goal|missing/)
})

test('everything the lists name exists in the game', () => {
  const { itemsByName, blocksByName } = require('minecraft-data')('26.1')
  for (const [out, input] of Object.entries(SMELT)) {
    assert.ok(itemsByName[out], out)
    assert.ok(input === 'log' || itemsByName[input], input)
  }
  for (const [item, source] of Object.entries(GATHER)) {
    assert.ok(item === 'log' || itemsByName[item], item)
    for (const block of source.blocks ?? []) assert.ok(blocksByName[block], block)
  }
})

test('a wooden thing is made from whatever wood there is', () => {
  for (const goal of ['oak_door', 'birch_fence', 'wooden_door']) {
    const steps = plan(goal, { jungle_log: 4 }, { book: real, crafting_table: true })
    assert.deepEqual(short(steps).at(-1).split(' ').slice(0, 2), ['craft', kind(goal)], goal)
  }
  assert.equal(kind('jungle_door'), 'wooden_door')
  assert.equal(kind('iron_door'), 'iron_door')
  assert.equal(kind('oak_fence_gate'), 'wooden_fence_gate')
  assert.deepEqual(plan('oak_door', { spruce_door: 1 }, { book: real }), [])
  carryOut('wooden_door', {})
  carryOut('wooden_stairs', { oak_planks: 2 })
})

test('bamboo can be fetched', () => {
  assert.deepEqual(short(plan('bamboo', {}, { book: real, count: 10 })), ['gather bamboo 10'])
})
