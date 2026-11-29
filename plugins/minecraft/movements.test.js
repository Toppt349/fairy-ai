const test = require('node:test')
const assert = require('node:assert')
const { Movements } = require('mineflayer-pathfinder')
const { travel, FILLER, NATURAL } = require('./movements')

const registry = require('minecraft-data')('26.1')
const bot = { registry, version: '26.1.2', pathfinder: {}, supportFeature: () => false, game: {}, entity: {}, inventory: { items: () => [] } }
const at = (x, z) => ({ position: { x, y: 64, z } })
const cost = (areas, block) => areas.reduce((sum, area) => sum + area(block), 0)

test('without a home nothing is dug or placed to get somewhere', () => {
  const moves = travel(bot, Movements, null)
  assert.equal(moves.canDig, false)
  assert.equal(moves.allow1by1towers, false)
  assert.deepEqual(moves.scafoldingBlocks, [])
})

test('with a home: natural ground may be dug and filler placed, never around the home', () => {
  const moves = travel(bot, Movements, { x: 0, y: 64, z: 0 })
  assert.equal(moves.canDig, true)
  assert.equal(moves.allow1by1towers, true)
  assert.deepEqual(moves.scafoldingBlocks, FILLER.map((n) => registry.itemsByName[n].id))
  for (const name of ['chest', 'oak_planks', 'cobblestone', 'oak_log', 'crafting_table', 'furnace', 'torch', 'glass', 'oak_door', 'white_bed'])
    assert.ok(moves.blocksCantBreak.has(registry.blocksByName[name].id), name)
  for (const name of ['dirt', 'stone', 'oak_leaves'])
    assert.ok(!moves.blocksCantBreak.has(registry.blocksByName[name].id), name)
  for (const areas of [moves.exclusionAreasBreak, moves.exclusionAreasPlace]) {
    assert.ok(cost(areas, at(30, 0)) >= 1000)
    assert.ok(cost(areas, at(33, 0)) >= 1000, 'one block of margin')
    assert.equal(cost(areas, at(40, 0)), 0)
  }
})

test('what the goals need is never used up as filler, and it never digs straight down', () => {
  for (const kept of ['cobblestone', 'oak_planks', 'oak_log', 'crafting_table']) assert.ok(!FILLER.includes(kept))
  const moves = travel(bot, Movements, { x: 0, y: 64, z: 0 })
  const neighbors = []
  moves.getMoveDown({ x: 100, y: 64, z: 100 }, neighbors)
  assert.deepEqual(neighbors, [])
  assert.ok(NATURAL.test('stone') && !NATURAL.test('stone_bricks'))
})

const home = { x: 0, y: 64, z: 0 }
const named = (name, x, properties = {}) => ({ ...at(x, 0), name, getProperties: () => properties })
const allowed = (moves, name, x, properties) =>
  !moves.blocksCantBreak.has(registry.blocksByName[name].id) && cost(moves.exclusionAreasBreak, named(name, x, properties)) < 100

test('fences and half slabs may be broken away from home only', () => {
  const moves = travel(bot, Movements, home)
  for (const name of ['oak_fence', 'nether_brick_fence', 'oak_slab', 'stone_brick_slab', 'bamboo', 'pointed_dripstone', 'azalea']) {
    assert.ok(allowed(moves, name, 100, { type: 'bottom' }), name)
    assert.ok(!allowed(moves, name, 10, { type: 'bottom' }), name + ' near home')
  }
  assert.ok(!allowed(moves, 'oak_slab', 100, { type: 'double' }), 'a double slab is a whole block')
  for (const name of ['oak_fence_gate', 'oak_stairs', 'cobblestone_wall', 'glass_pane', 'chest'])
    assert.ok(!allowed(moves, name, 100), name)
})

test('thin blocks are never taken for ground to stand on, slabs still are', () => {
  const { Vec3 } = require('vec3')
  for (const place of [null, home]) {
    for (const [name, standable] of [['bamboo', false], ['pointed_dripstone', false], ['oak_slab', true], ['stone', true]]) {
      const data = registry.blocksByName[name]
      const world = { ...bot, blockAt: (position) => ({ name, type: data.id, boundingBox: data.boundingBox, shapes: [[0, 0, 0, 1, 1, 1]], position }) }
      const block = travel(world, Movements, place).getBlock(new Vec3(100, 64, 100), 0, 0, 0)
      assert.equal(block.physical, standable, name)
      assert.equal(block.safe, false, name + ' is never walked through')
    }
  }
})
