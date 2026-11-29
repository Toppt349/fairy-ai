// What keeping alive means, decided from what the game says. No model is asked: these cannot wait.

// Food that hurts, and food too precious to eat without being asked
const NOT_FOOD = new Set([
  'rotten_flesh', 'spider_eye', 'poisonous_potato', 'pufferfish', 'chicken', 'chorus_fruit', 'suspicious_stew',
  'golden_apple', 'enchanted_golden_apple', 'golden_carrot',
])
const SLOTS = { _helmet: 'head', _chestplate: 'torso', _leggings: 'legs', _boots: 'feet' }
const TIERS = ['leather', 'golden', 'chainmail', 'copper', 'iron', 'diamond', 'netherite']
// These leave a player alone until it bothers them
const CALM = new Set(['enderman', 'zombified_piglin'])

function bestFood(items, foods) {
  const edible = items.filter((i) => Object.hasOwn(foods, i.name) && !NOT_FOOD.has(i.name) && !i.name.endsWith('_bucket'))
  edible.sort((a, b) => foods[b.name].effectiveQuality - foods[a.name].effectiveQuality)
  return edible[0] ?? null
}

// Health only comes back while food is high
const hungry = ({ food, health }) => food <= 14 || (health < 20 && food < 18)
const starving = ({ food, health }) => food <= 6 || (health <= 10 && food < 18)

const rank = (item) => (item ? TIERS.findIndex((tier) => item.name.startsWith(tier + '_')) : -1)

// The pieces held that are better than what is worn: [{ item, slot }]
function armorToWear(items, worn) {
  return Object.entries(SLOTS).flatMap(([ending, slot]) => {
    const best = items.filter((i) => i.name.endsWith(ending)).sort((a, b) => rank(b) - rank(a))[0]
    return best && rank(best) > rank(worn[slot]) ? [{ item: best, slot }] : []
  })
}

function threat(bot, within) {
  const here = bot.entity.position
  return (
    Object.values(bot.entities)
      .filter((e) => e.kind === 'Hostile mobs' && !CALM.has(e.name) && e.position.distanceTo(here) <= within)
      .sort((a, b) => a.position.distanceTo(here) - b.position.distanceTo(here))[0] ?? null
  )
}

module.exports = { bestFood, hungry, starving, armorToWear, threat }
