// What the bot can do. One task at a time, and every result is measured from the game, never assumed.
const { plan, book, kind, GATHER, PICKAXES } = require('./planner')
const { HOME_RADIUS, FILLER } = require('./movements')
const { bestFood, hungry, starving, armorToWear, threat } = require('./survival')

// shortcut: a build made of logs right beside a tree would still be taken for a tree; the home radius is the
// owner's protection against that
const isLog = (name) => name.endsWith('_log') && !name.startsWith('stripped_')
const LOW_HEALTH = 10
// What it fetches when it has to build its way up, and how much
const SOIL = ['dirt', 'coarse_dirt', 'grass_block', 'andesite', 'diorite', 'granite', 'tuff']
const STOCK = 8
const DANGER = 8 // Blocks: a hostile creature this close is a reason to leave
const LIMITS = { follow: 60000, come: 120000, perLog: 45000, perTry: 20000, collect: 600000, goal: 600000 }
const GONE = new Error('task ended')
const key = (p) => `${p.x},${p.y},${p.z}`

function createTasks(bot, {
  owner,
  goals,
  home = null,
  sleep = (ms = 250) => new Promise((r) => setTimeout(r, ms)),
  limits = LIMITS,
  progress = () => {},
  recipes = null, // The game's recipes by name; read from the bot's data when first needed
}) {
  let job = null
  let eating = null // The bite being taken, so there is only ever one
  let fledAt = 0
  let left = null // What this bot put in a furnace and has not taken out: { at, names }
  const taken = new Set() // Furnaces found holding somebody else's things

  const ownerEntity = () =>
    Object.values(bot.players).find((p) => p.username.toLowerCase() === owner.toLowerCase())?.entity
  const distance = (target) => +bot.entity.position.distanceTo(target.position).toFixed(1)
  const logs = () =>
    bot.inventory.items().reduce((sum, item) => sum + (isLog(item.name) ? item.count : 0), 0)
  const protectedAt = (p) => Boolean(home) && Math.hypot(p.x - home.x, p.z - home.z) <= HOME_RADIUS

  function held() {
    const counts = {}
    for (const item of bot.inventory.items()) counts[item.name] = (counts[item.name] ?? 0) + item.count
    return counts
  }
  const amount = (wanted) =>
    Object.entries(held()).reduce((sum, [name, count]) => sum + (kind(name) === wanted ? count : 0), 0)

  function halt() {
    bot.pathfinder.setGoal(null)
    bot.stopDigging()
    bot.clearControlStates()
    if (bot.currentWindow) bot.closeWindow(bot.currentWindow)
  }
  function end(reason) {
    if (!job) return
    const old = job
    job = null
    old.reason = reason
    old.release()
    halt()
  }
  // Starts a task. `wait` gives up as soon as the task is over, so nothing is done after a stop.
  function start(name, ms) {
    end('cancelled')
    const mine = { name, reason: null, nextStock: 0 }
    const gone = new Promise((resolve) => (mine.release = resolve))
    mine.timer = setTimeout(() => job === mine && end('timeout'), ms)
    mine.wait = async (promise) => {
      try {
        return await Promise.race([promise, gone])
      } finally {
        if (mine.reason) throw GONE
      }
    }
    job = mine
    return mine
  }
  function finish(mine) {
    clearTimeout(mine.timer)
    if (job === mine) job = null
  }

  function seen() {
    const target = ownerEntity()
    if (!target) throw new Error('owner_unseen')
    return target
  }

  async function follow() {
    const target = seen()
    const mine = start('follow', limits.follow)
    const chase = () => bot.pathfinder.setGoal(new goals.GoalFollow(target, 3), true)
    chase()
    try {
      while (distance(target) > 4) {
        if (await restock(mine, target)) chase()
        await mine.wait(sleep())
      }
    } catch (error) {
      if (error !== GONE) throw error
      return { arrived: false, distance: distance(target), reason: mine.reason }
    }
    // Arrived: the following goes on until another order, so only the time limit is dropped
    clearTimeout(mine.timer)
    keepUp(mine, target, chase)
    return { arrived: true, distance: distance(target) }
  }

  // While following goes on: if the owner climbs and there is nothing to build with, fetch it and carry on
  async function keepUp(mine, target, chase) {
    try {
      while (job === mine) {
        await mine.wait(sleep(1000))
        if (await restock(mine, target)) chase()
      }
    } catch (error) {
      if (error !== GONE) console.error(error)
    }
  }

  // Fetches filler blocks when the target is higher than the held ones can reach. True when it went to fetch.
  async function restock(mine, target) {
    const rise = target.position.y - bot.entity.position.y
    const have = () => FILLER.reduce((sum, name) => sum + (held()[name] ?? 0), 0)
    if (!home || rise < 2 || have() >= Math.ceil(rise) + 1 || Date.now() < mine.nextStock) return false
    mine.nextStock = Date.now() + 30000 // Not again and again where there is nothing to fetch
    const count = Math.max(STOCK, Math.ceil(rise) + 1) - have()
    progress({ do: 'gather', item: 'filler', count })
    bot.pathfinder.setGoal(null)
    const before = have()
    await harvest(mine, {
      count,
      wanted: (name) => SOIL.includes(name),
      allowed: (p) => !underFeet(p),
      gained: () => have() - before,
      none: 'no_soil',
    })
    return true
  }

  function underFeet(p) {
    const feet = bot.entity.position.floored()
    return p.x === feet.x && p.z === feet.z && p.y < feet.y
  }

  async function come() {
    const target = seen()
    const mine = start('come', limits.come)
    try {
      await restock(mine, target)
      const p = target.position
      await mine.wait(bot.pathfinder.goto(new goals.GoalNear(p.x, p.y, p.z, 2)))
    } catch (error) {
      if (mine.reason) return { arrived: false, distance: distance(target), reason: mine.reason }
      // The path finder gave up; the distance below says how it went
    }
    finish(mine)
    return { arrived: distance(target) <= 4, distance: distance(target) }
  }

  function inTree(pos) {
    for (let dy = -1; dy <= 12; dy++)
      for (let dx = -3; dx <= 3; dx++)
        for (let dz = -3; dz <= 3; dz++)
          if (bot.blockAt(pos.offset(dx, dy, dz))?.name.endsWith('_leaves')) return true
    return false
  }

  async function eat() {
    const food = hungry(bot) && bot.registry?.foodsByName && bestFood(bot.inventory.items(), bot.registry.foodsByName)
    if (!food) return
    eating ??= (async () => {
      try {
        await bot.equip(food, 'hand')
        await bot.consume()
      } catch {
        // Interrupted; the next quiet moment tries again
      } finally {
        eating = null
      }
    })()
    await eating
  }

  async function dress() {
    if (!bot.getEquipmentDestSlot) return
    const worn = Object.fromEntries(
      ['head', 'torso', 'legs', 'feet'].map((slot) => [slot, bot.inventory.slots[bot.getEquipmentDestSlot(slot)]]),
    )
    for (const { item, slot } of armorToWear(bot.inventory.items(), worn))
      await bot.equip(item, slot).catch(() => {})
  }

  // Towards the owner when they can be seen, otherwise just away
  function retreat(from) {
    const target = ownerEntity()
    const p = (target ?? from).position
    const goal = new goals.GoalNear(p.x, p.y, p.z, target ? 2 : 16)
    bot.pathfinder.setGoal(target ? goal : new goals.GoalInvert(goal))
  }

  // Called every second: the things a player does without being told
  async function tick() {
    const working = ['goal', 'collect_wood'].includes(job?.name)
    const danger = threat(bot, DANGER)
    // Following or coming already leads to the owner, so only work and standing about are broken off
    if (danger && (working || !job) && Date.now() - fledAt > 10000) {
      fledAt = Date.now()
      if (working) end('danger')
      else progress({ do: 'flee', item: danger.name })
      retreat(danger)
      return
    }
    const busy = bot.pathfinder.isMoving?.() || Boolean(bot.targetDigBlock)
    if (!busy && (!job || job.name === 'follow')) {
      await eat()
      await dress()
    }
  }

  // Asked before walking: the path finder can wander a long time towards a block it will never reach
  function reachable(goal) {
    if (!bot.pathfinder.getPathTo) return true
    const { movements } = bot.pathfinder
    const { status } = bot.pathfinder.getPathTo(movements, goal, 200)
    // Where digging is allowed the search is much bigger, and "not finished yet" is worth walking
    return status === 'success' || Boolean(movements?.canDig && status !== 'noPath')
  }

  function within(ms, promise) {
    let timer
    const late = new Promise((_, reject) => (timer = setTimeout(() => reject(new Error('too long')), ms)))
    return Promise.race([promise, late]).finally(() => clearTimeout(timer))
  }

  // A try that may fail without ending the task; the task ending still does
  async function attempt(mine, promise, ms = limits.perTry) {
    try {
      await mine.wait(within(ms, promise))
      return true
    } catch (error) {
      if (error === GONE) throw error
      bot.pathfinder.setGoal(null)
      return false
    }
  }

  // How far what a block drops would fall before it lands
  function fall(pos) {
    for (let d = 1; d <= 4; d++) {
      const below = bot.blockAt(pos.offset(0, -d, 0))
      if (below?.boundingBox === 'block' && !isLog(below.name) && !below.name.endsWith('_leaves')) return d
    }
    return Infinity
  }

  // What a dug block drops can land far below it
  async function pickUp(mine, near) {
    const drops = Object.values(bot.entities).filter(
      (e) =>
        e.name === 'item' &&
        Math.hypot(e.position.x - near.x, e.position.z - near.z) <= 6 &&
        near.y - e.position.y >= -3 &&
        near.y - e.position.y <= 24,
    )
    for (const { position: p } of drops)
      await attempt(mine, bot.pathfinder.goto(new goals.GoalNear(p.x, p.y, p.z, 0)))
  }

  // Digs blocks that `wanted` names until `gained` reaches the count. Returns why it ended.
  async function harvest(mine, { count, wanted, allowed, gained, tool, none, order = (found) => found }) {
    const skipped = new Set()
    while (gained() < count) {
      if (starving(bot)) await mine.wait(eat())
      const found = bot.findBlocks({ matching: (b) => Boolean(b) && wanted(b.name), maxDistance: 32, count: 256 })
      const pos = order(found).find((p) => !skipped.has(key(p)) && !protectedAt(p) && allowed(p))
      if (!pos) {
        // Say so when it is the home rule that stands in the way
        const kept = !skipped.size && found.some((p) => protectedAt(p) && allowed(p))
        return kept || protectedAt(bot.entity.position) ? 'in_home' : none
      }
      // One try a block: reached or not, it is not chosen again
      skipped.add(key(pos))
      const goal = new goals.GoalLookAtBlock(pos, bot.world)
      await mine.wait(sleep(0)) // Lets a "stop" in between two path questions
      if (!reachable(goal)) continue
      if (!(await attempt(mine, bot.pathfinder.goto(goal)))) continue
      const item = tool?.()
      if (item && !(await attempt(mine, bot.equip(item, 'hand')))) continue
      const block = bot.blockAt(pos)
      if (!block || !wanted(block.name) || !allowed(pos) || !bot.canDigBlock(block)) continue
      if (!(await attempt(mine, bot.dig(block)))) continue
      await mine.wait(sleep(600))
      const had = gained()
      await pickUp(mine, pos)
      if (gained() === had) {
        await mine.wait(sleep(1000)) // Still falling
        await pickUp(mine, pos)
      }
    }
    return 'done'
  }

  function chop(mine, count) {
    const before = logs()
    return harvest(mine, {
      count, wanted: isLog, allowed: inTree, gained: () => logs() - before, none: 'no_tree',
      // Nearest first, but wood that lands close by before wood that drops out of reach
      order: (found) => {
        const low = found.filter((p) => fall(p) <= 3)
        return [...low, ...found.filter((p) => !low.includes(p))]
      },
    })
  }

  const known = () => (recipes ??= book(bot.registry))
  // The best pickaxe held that is strong enough
  const pickaxe = (needed) =>
    bot.inventory
      .items()
      .filter((i) => i.name.endsWith('_pickaxe') && PICKAXES[i.name.split('_')[0]] >= PICKAXES[needed])
      .sort((a, b) => PICKAXES[b.name.split('_')[0]] - PICKAXES[a.name.split('_')[0]])[0]

  async function dig(mine, { item, count }) {
    // Digging into the ground is only allowed once the owner has said where home is
    if (!home) return 'need_home'
    const { blocks, tool } = GATHER[item]
    if (tool && !pickaxe(tool)) return 'stuck'
    const before = amount(item)
    return harvest(mine, {
      count,
      wanted: (name) => blocks.includes(name),
      allowed: (p) => !underFeet(p),
      gained: () => amount(item) - before,
      tool: tool ? () => pickaxe(tool) : undefined,
      none: item === 'cobblestone' ? 'no_stone' : 'not_found:' + item,
    })
  }

  // The nearest one that can be used
  function find(name) {
    const pos = bot
      .findBlocks({ matching: (b) => b?.name === name, maxDistance: 32, count: 16 })
      .find((p) => !taken.has(key(p)))
    return pos ? bot.blockAt(pos) : null
  }

  const walkTo = (mine, { position: p }) => attempt(mine, bot.pathfinder.goto(new goals.GoalNear(p.x, p.y, p.z, 2)))
  // Which item to use where any of a kind will do: the one held most
  const actual = (name) =>
    Object.entries(held()).filter(([n]) => kind(n) === name).sort((a, b) => b[1] - a[1])[0]?.[0]

  async function craft(mine, step) {
    const table = step.table ? find('crafting_table') : null
    if (step.table && (!table || !(await walkTo(mine, table)))) return 'no_table'
    // One at a time with a pause: several in a row leave the library's picture of the inventory wrong on 26.1
    for (let i = 0; i < step.times; i++) {
      let name = step.item
      if (name === 'planks') name = actual('log')?.replace(/_log$/, '_planks')
      const recipe = name && bot.recipesFor(bot.registry.itemsByName[name]?.id, null, 1, table)[0]
      if (!recipe || !(await attempt(mine, bot.craft(recipe, 1, table), 30000))) return 'craft_failed'
      await mine.wait(sleep(1000))
    }
    return null
  }

  async function place(mine, wanted) {
    const item = bot.inventory.items().find((i) => i.name === wanted)
    if (!item) return 'craft_failed'
    const feet = bot.entity.position.floored()
    const up = feet.offset(0, 1, 0).minus(feet)
    for (const dy of [0, 1, -1])
      for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [2, 0], [0, 2]]) {
        const at = feet.offset(dx, dy, dz)
        const under = bot.blockAt(at.offset(0, -1, 0))
        if (protectedAt(at) || under?.boundingBox !== 'block' || bot.blockAt(at)?.boundingBox !== 'empty') continue
        if (!(await attempt(mine, bot.equip(item, 'hand')))) continue
        await attempt(mine, bot.placeBlock(under, up), 10000)
        await mine.wait(sleep(600))
        if (find(wanted)) return null
      }
    return 'no_spot'
  }

  const contents = (furnace) => [furnace.inputItem(), furnace.fuelItem(), furnace.outputItem()]
  const ours = (block, furnace) =>
    left?.at === key(block.position) && contents(furnace).every((i) => !i || left.names.includes(i.name))

  async function empty(mine, furnace) {
    const [input, fuel, output] = contents(furnace)
    for (const [there, take] of [[output, 'takeOutput'], [input, 'takeInput'], [fuel, 'takeFuel']])
      if (there) await mine.wait(within(10000, furnace[take]()))
    await mine.wait(sleep(600))
    left = null
  }

  // Before planning anew, fetch back what an interrupted smelting left in its furnace
  async function reclaim(mine) {
    const block = left && find('furnace')
    if (!block || key(block.position) !== left.at || !(await walkTo(mine, block))) return
    const opening = bot.openFurnace(block)
    opening.then((window) => job !== mine && bot.closeWindow(window)).catch(() => {})
    const furnace = await mine.wait(within(10000, opening))
    try {
      if (contents(furnace).some(Boolean) && ours(block, furnace)) await empty(mine, furnace)
      else left = null
    } catch (error) {
      if (error === GONE) throw error
    } finally {
      if (job === mine) bot.closeWindow(furnace)
    }
  }

  async function smelt(mine, { item, count, input, fuel, burn }) {
    const block = find('furnace')
    if (!block || !(await walkTo(mine, block))) return 'no_furnace'
    const opening = bot.openFurnace(block)
    // A stop while it opens must still close it
    opening.then((window) => job !== mine && bot.closeWindow(window)).catch(() => {})
    const furnace = await mine.wait(within(10000, opening))
    try {
      const inside = [furnace.inputItem(), furnace.fuelItem(), furnace.outputItem()]
      if (inside.some(Boolean)) {
        // Whatever is in there is somebody's, unless it is what this bot left behind when it had to stop
        if (!ours(block, furnace)) {
          taken.add(key(block.position)) // Not looked at again: the next plan makes or finds another
          return 'furnace_busy'
        }
        await empty(mine, furnace)
        return 'reclaimed'
      }
      const names = { input: actual(input), fuel: actual(fuel) }
      const id = (name) => bot.registry.itemsByName[name]?.id
      left = { at: key(block.position), names: [names.input, names.fuel, item] }
      await mine.wait(within(10000, furnace.putFuel(id(names.fuel), null, burn)))
      await mine.wait(within(10000, furnace.putInput(id(names.input), null, count)))
      const until = Date.now() + 20000 + count * 12000
      while ((furnace.outputItem()?.count ?? 0) < count) {
        if (Date.now() > until) return 'smelt_failed'
        await mine.wait(sleep(1000))
      }
      await mine.wait(within(10000, furnace.takeOutput()))
      await mine.wait(sleep(600))
      // Fuel left over stays ours until it is used or taken
      if (!furnace.fuelItem()) left = null
      return null
    } catch (error) {
      if (error === GONE) throw error
      return 'smelt_failed'
    } finally {
      // A stop has closed it already
      if (job === mine) bot.closeWindow(furnace)
    }
  }

  async function collectWood(count) {
    if (!Number.isInteger(count) || count < 1 || count > 64) throw new Error('bad_count')
    if (bot.health <= LOW_HEALTH) return { collected: 0, wanted: count, reason: 'low_health' }
    const mine = start('collect_wood', Math.min(limits.collect, limits.perLog * count))
    const before = logs()
    let reason
    try {
      reason = await chop(mine, count)
    } catch (error) {
      if (error !== GONE) throw error
      reason = mine.reason
    }
    finish(mine)
    return { collected: Math.max(0, logs() - before), wanted: count, reason }
  }

  // Works towards holding `item`: plan from what is held, do the first step, look again. So what is already
  // there is skipped, and an order given again carries on.
  async function goal(item, count = 1) {
    if (!Number.isInteger(count) || count < 1 || count > 64) throw new Error('bad_count')
    const done = () => amount(item) >= count
    const result = (reason) => ({ done: done(), item, count, reason })
    const next = () =>
      plan(item, held(), {
        book: known(),
        count,
        crafting_table: Boolean(find('crafting_table')),
        furnace: Boolean(find('furnace')),
      })[0]
    // Said before anything is started: an unknown item, or one there is no way to get
    try {
      if (!done()) next()
    } catch (error) {
      if (!error.message.startsWith('missing:')) throw error
      return result(error.message)
    }
    if (bot.health <= LOW_HEALTH) return result('low_health')
    const mine = start('goal', Math.max(limits.goal, count * 60000))
    const measure = (step) => (step.do === 'place' ? Number(Boolean(find(step.item))) : amount(step.item))
    let reason = 'stuck'
    let failures = 0
    let last = ''
    try {
      await reclaim(mine).catch((error) => {
        if (error === GONE) throw error
      })
      for (let turn = 0; turn < 80; turn++) {
        if (done()) {
          reason = 'done'
          break
        }
        await mine.wait(eat().then(dress))
        const step = next()
        const name = `${step.do} ${step.item}`
        if (name !== last) progress(step)
        last = name
        const before = measure(step)
        const trouble =
          step.do === 'craft'
            ? await craft(mine, step)
            : step.do === 'place'
              ? await place(mine, step.item)
              : step.do === 'smelt'
                ? await smelt(mine, step)
                : step.item === 'log'
                  ? await chop(mine, step.count)
                  : await dig(mine, step)
        // Learning that a furnace is taken is a step forward too: it is not chosen again
        if (measure(step) > before || ['reclaimed', 'furnace_busy'].includes(trouble)) failures = 0
        else if (trouble === 'need_home' || ++failures >= 2) {
          reason = trouble && trouble !== 'done' ? trouble : 'stuck'
          break
        }
        await mine.wait(sleep(0))
      }
    } catch (error) {
      if (error === GONE) reason = mine.reason
      else if (error.message.startsWith('missing:')) reason = error.message
      else throw error
    }
    finish(mine)
    return result(reason)
  }

  function setHome() {
    const { x, y, z } = seen().position.floored()
    home = { x, y, z }
    return { home }
  }

  // Called when health changes: working stops while there is still time to get away
  function hurt() {
    if (!['goal', 'collect_wood'].includes(job?.name) || bot.health > LOW_HEALTH) return
    end('low_health')
    const target = ownerEntity()
    if (target) {
      const p = target.position
      bot.pathfinder.setGoal(new goals.GoalNear(p.x, p.y, p.z, 2))
    }
  }

  function stop() {
    const task = job?.name ?? null
    if (job) end('cancelled')
    else halt()
    return { stopped: true, task }
  }

  function status() {
    const p = bot.entity.position
    const target = ownerEntity()
    return {
      position: { x: +p.x.toFixed(1), y: +p.y.toFixed(1), z: +p.z.toFixed(1) },
      health: bot.health,
      food: bot.food,
      logs: logs(),
      task: job?.name ?? null,
      ownerDistance: target ? distance(target) : null,
      home: Boolean(home),
    }
  }

  function say(text) {
    // One line and no leading slash: chat must never become a server command
    const line = String(text).replace(/\s+/g, ' ').trim().replace(/^[/\s]+/, '').slice(0, 200)
    if (!line) throw new Error('empty')
    bot.chat(line)
    return { sent: line }
  }

  return { status, follow, come, collectWood, goal, setHome, hurt, tick, stop, say }
}

module.exports = { createTasks }
