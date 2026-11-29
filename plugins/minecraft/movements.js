// How the bot may get from place to place. Until the owner has said where home is, it changes nothing in the world.
// After that, away from home, it may dig natural ground and place cheap filler blocks to get through.
const HOME_RADIUS = 32
// What the path finder may dig through: natural ground and plants, and, because the owner asked for it, fences
// and half slabs. Those two are usually somebody's work; away from home the bot may break them anyway.
const NATURAL = /^(dirt|coarse_dirt|rooted_dirt|grass_block|podzol|mud|sand|gravel|clay|stone|andesite|diorite|granite|tuff|short_grass|tall_grass|fern|large_fern|vine|bamboo|pointed_dripstone|azalea|flowering_azalea)$|_leaves$/
const IN_THE_WAY = /_(fence|slab)$/
// Too thin to stand on. The path finder takes them for whole blocks and walks into them for ever.
const THIN = /^(bamboo|pointed_dripstone)$/
// What it may build steps and bridges from. Wood and cobblestone are kept for making things.
const FILLER = ['dirt', 'coarse_dirt', 'rooted_dirt', 'grass_block', 'andesite', 'diorite', 'granite', 'tuff', 'netherrack']

function travel(bot, Movements, home) {
  const moves = new Movements(bot)
  const look = moves.getBlock.bind(moves)
  moves.getBlock = (...where) => {
    const block = look(...where)
    if (THIN.test(block.name)) block.physical = false
    return block
  }
  if (!home) {
    moves.canDig = false
    moves.allow1by1towers = false
    moves.scafoldingBlocks = []
    return moves
  }
  moves.allow1by1towers = true
  moves.scafoldingBlocks = FILLER.map((name) => bot.registry.itemsByName[name].id)
  for (const block of bot.registry.blocksArray) if (!NATURAL.test(block.name) && !IN_THE_WAY.test(block.name)) moves.blocksCantBreak.add(block.id)
  moves.getMoveDown = () => {} // Never straight down under its own feet
  // One block wider than the radius: a block is placed against the one that was asked about
  const nearHome = ({ position }) =>
    Math.hypot(position.x - home.x, position.z - home.z) <= HOME_RADIUS + 1 ? 1000 : 0
  moves.exclusionAreasBreak.push(nearHome)
  // A double slab is a whole block, not a half one
  moves.exclusionAreasBreak.push((block) =>
    block.name?.endsWith('_slab') && block.getProperties?.().type === 'double' ? 1000 : 0,
  )
  moves.exclusionAreasPlace.push(nearHome)
  return moves
}

module.exports = { travel, HOME_RADIUS, NATURAL, FILLER }
