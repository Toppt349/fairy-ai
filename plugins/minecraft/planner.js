// What has to happen, in order, to end up with an item. Pure: it looks only at what is held and at the recipes.

// shortcut: smelting and gathering are written out, as the game data has neither in a usable form
const SMELT = {
  iron_ingot: 'raw_iron', copper_ingot: 'raw_copper', gold_ingot: 'raw_gold', charcoal: 'log', glass: 'sand',
  stone: 'cobblestone', smooth_stone: 'stone', cooked_beef: 'beef', cooked_porkchop: 'porkchop',
  cooked_chicken: 'chicken', cooked_mutton: 'mutton',
}
// Items the bot can fetch from the world: which blocks give them, and the weakest pickaxe that gets anything
const GATHER = {
  log: {},
  cobblestone: { blocks: ['stone'], tool: 'wooden' },
  dirt: { blocks: ['dirt', 'grass_block'] },
  sand: { blocks: ['sand'] },
  bamboo: { blocks: ['bamboo'], asked: true }, // Only when asked for: not every land has it, wood does
  coal: { blocks: ['coal_ore', 'deepslate_coal_ore'], tool: 'wooden' },
  raw_copper: { blocks: ['copper_ore', 'deepslate_copper_ore'], tool: 'stone' },
  raw_iron: { blocks: ['iron_ore', 'deepslate_iron_ore'], tool: 'stone' },
}
const PICKAXES = { wooden: 1, golden: 1, stone: 2, copper: 2, iron: 3, diamond: 4, netherite: 5 }
const MAX_STEPS = 200

// Every kind of wood is as good as another, and so is what is made from it
const WOODEN = /^(?:oak|spruce|birch|jungle|acacia|dark_oak|mangrove|cherry|pale_oak)_(door|trapdoor|fence|fence_gate|stairs|slab|button|pressure_plate|sign|boat)$/
const isWoodMade = (name) => /^wooden_(door|trapdoor|fence|fence_gate|stairs|slab|button|pressure_plate|sign|boat)$/.test(name)
const kind = (name) =>
  /_log$/.test(name) ? 'log' : /_planks$/.test(name) ? 'planks' : name.replace(WOODEN, 'wooden_$1')

// The game's recipes by item name: { name: [{ gives, needs: {part: count}, table }] }
function book(data) {
  const result = {}
  for (const [id, recipes] of Object.entries(data.recipes)) {
    const name = kind(data.items[id].name)
    result[name] ??= []
    for (const recipe of recipes) {
      const shape = recipe.inShape
      const parts = (shape ? shape.flat() : recipe.ingredients).map((p) => p?.id ?? p).filter((p) => p != null && p >= 0)
      const needs = {}
      for (const part of parts) {
        const ingredient = kind(data.items[part].name)
        needs[ingredient] = (needs[ingredient] ?? 0) + 1
      }
      const table = shape ? shape.length > 2 || shape.some((row) => row.length > 2) : parts.length > 4
      const entry = { gives: recipe.result.count, needs, table }
      if (!result[name].some((other) => JSON.stringify(other) === JSON.stringify(entry))) result[name].push(entry)
    }
  }
  return result
}

class Missing extends Error {
  constructor(item) {
    super('missing:' + item)
    this.item = item
  }
}

function plan(goal, held, { book: recipes, count = 1, crafting_table = false, furnace = false } = {}) {
  recipes ??= book(require('minecraft-data')('26.1'))
  goal = kind(goal)
  const known = (name) => Object.hasOwn(recipes, name) || Object.hasOwn(SMELT, name) || Object.hasOwn(GATHER, name)
  if (!known(goal)) throw new Error('unknown_goal')
  const start = { pool: {}, steps: [], around: { crafting_table, furnace }, logs: 0 }
  for (const [name, n] of Object.entries(held)) start.pool[kind(name)] = (start.pool[kind(name)] ?? 0) + n
  const have = (state, item) => state.pool[item] ?? 0
  const pickaxe = (state) =>
    Math.max(0, ...Object.entries(PICKAXES).map(([tier, rank]) => (have(state, tier + '_pickaxe') > 0 ? rank : 0)))
  const copy = (state) => ({ pool: { ...state.pool }, steps: [...state.steps], around: { ...state.around }, logs: state.logs })

  // Gets `count` of an item out of the pool, adding whatever steps that takes. Returns the new state.
  function need(state, item, wanted, making) {
    const used = Math.min(have(state, item), wanted)
    state.pool[item] = have(state, item) - used
    let missing = wanted - used
    if (!missing) return state
    if (state.steps.length > MAX_STEPS) throw new Missing(item)
    if (Object.hasOwn(GATHER, item)) {
      const { tool, asked } = GATHER[item]
      if (asked && making.size) throw new Missing(item)
      if (tool && pickaxe(state) < PICKAXES[tool]) {
        state = need(state, tool + '_pickaxe', 1, making)
        state.pool[tool + '_pickaxe'] = 1 // A tool is kept, not used up
      }
      if (item === 'log') state.logs += missing
      else state.steps.push({ do: 'gather', item, count: missing })
      return state
    }
    if (making.has(item)) throw new Missing(item) // Going in circles
    const within = new Set([...making, item])
    const ways = []
    if (Object.hasOwn(SMELT, item)) ways.push((s) => smelt(s, item, missing, within))
    // Recipes using what is already held come first
    const options = [...(recipes[item] ?? [])].sort((a, b) => lacking(state, a) - lacking(state, b))
    for (const recipe of options) ways.push((s) => craft(s, item, recipe, missing, within))
    let first = null
    for (const way of ways) {
      try {
        return way(copy(state))
      } catch (error) {
        if (!(error instanceof Missing)) throw error
        first ??= error
      }
    }
    throw first ?? new Missing(item)
  }

  const lacking = (state, recipe) =>
    Object.entries(recipe.needs).reduce((sum, [part, n]) => sum + Math.max(0, n - have(state, part)) * (GATHER[part] ? 1 : 4), 0)

  function station(state, name, making) {
    if (state.around[name]) return state
    state = need(state, name, 1, making)
    state.steps.push({ do: 'place', item: name })
    state.around[name] = true
    return state
  }

  function craft(state, item, recipe, missing, making) {
    const times = Math.ceil(missing / recipe.gives)
    for (const [part, n] of Object.entries(recipe.needs)) state = need(state, part, n * times, making)
    if (recipe.table) state = station(state, 'crafting_table', making)
    state.steps.push({ do: 'craft', item, times, gives: recipe.gives, needs: recipe.needs, table: recipe.table })
    state.pool[item] = have(state, item) + times * recipe.gives - missing
    return state
  }

  function smelt(state, item, count, making) {
    const input = SMELT[item]
    state = need(state, input, count, making)
    // One coal burns long enough for eight; planks for one and a half
    const coal = ['coal', 'charcoal'].find((name) => have(state, name) >= Math.ceil(count / 8))
    const fuel = coal ?? 'planks'
    const burn = coal ? Math.ceil(count / 8) : Math.ceil(count / 1.5)
    state = need(state, fuel, burn, making)
    state = station(state, 'furnace', making)
    state.steps.push({ do: 'smelt', item, count, input, fuel, burn })
    return state
  }

  if (have(start, goal) >= count) return []
  // The goal must be made on top of what is held, not taken out of it
  const lacked = count - have(start, goal)
  start.pool[goal] = 0
  const done = need(start, goal, lacked, new Set())
  // Wood needs nothing first, so it is fetched in one go
  if (done.logs) done.steps.unshift({ do: 'gather', item: 'log', count: done.logs })
  return done.steps
}

module.exports = { plan, book, kind, isWoodMade, SMELT, GATHER, PICKAXES }
