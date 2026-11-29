// The plugin process. JSON lines on stdin and stdout, with the method names MCP uses.
// It never calls a model: Fairy turns words into commands.
const { ownerCommand } = require('./commands')

const VERSION = '26.1.2'
const text = (description) => ({ type: 'string', description })
const whole = (minimum, maximum) => ({ type: 'integer', minimum, maximum })
const tool = (name, properties = {}) => ({
  name,
  inputSchema: { type: 'object', properties, required: Object.keys(properties) },
})
const TOOLS = [
  {
    name: 'join',
    inputSchema: {
      type: 'object',
      properties: {
        port: whole(1, 65535),
        owner: text('The only player the bot listens to'),
        home: { type: 'object', description: 'x, y, z: nothing is dug or placed around it' },
      },
      required: ['port', 'owner'],
    },
  },
  tool('status'),
  tool('follow'),
  tool('come'),
  tool('collect_wood', { count: whole(1, 64) }),
  {
    name: 'goal',
    inputSchema: {
      type: 'object',
      properties: { item: text('The game name of the item to end up with'), count: whole(1, 64) },
      required: ['item'],
    },
  },
  tool('set_home'),
  ...['give', 'chest_take'].map((name) => ({
    name,
    inputSchema: { type: 'object', properties: { item: text('Game item name'), count: whole(1, 2304) }, required: ['item'] },
  })),
  tool('chest_look'),
  tool('inventory'),
  tool('recover'),
  tool('mark'),
  tool('goto', { x: { type: 'number' }, y: { type: 'number' }, z: { type: 'number' } }),
  tool('explore', { direction: { type: 'string', enum: ['north', 'south', 'east', 'west'] } }),
  tool('say', { text: text('One chat line') }),
  tool('stop'),
]

// Put back this often within this long, without getting anywhere: what the bot believes about the blocks is wrong
const PUT_BACK = 20
const WITHIN = 10000

function createServer({ createBot, write, load, joinMs = 30000, tickMs = 1000, respawnMs = 3000 }) {
  let rejoinedAt = 0
  let session = null // { bot, tasks } once joined
  let joining = null
  const send = (message) => write(JSON.stringify({ jsonrpc: '2.0', ...message }))
  const notify = (name, params) => send({ method: 'notifications/' + name, params })

  function join({ port, owner, home = null }) {
    if (session || joining) throw new Error('already_joined')
    if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('bad_port')
    // A Java player name, and never the bot itself
    if (!/^\w{1,16}$/.test(owner ?? '') || owner.toLowerCase() === 'fairy') throw new Error('bad_owner')
    if (home !== null && !['x', 'y', 'z'].every((axis) => Number.isFinite(home?.[axis]))) throw new Error('bad_home')
    // The server does not check accounts, so the bot only ever talks to this computer
    const bot = createBot({ host: '127.0.0.1', port, username: 'Fairy', auth: 'offline', version: VERSION })
    joining = bot
    return new Promise((resolve, reject) => {
      let tasks = null
      let failed = false
      const give = (reason) => {
        // quit() reports "end" at once, so a failure is only handled the first time
        if (tasks || failed) return
        failed = true
        clearTimeout(timer)
        if (joining === bot) joining = null
        bot.quit()
        reject(new Error('join_failed: ' + reason))
      }
      const timer = setTimeout(() => give('timeout'), joinMs)
      bot.on('error', (error) => give(error.message))
      bot.on('kicked', (reason) => give('kicked ' + JSON.stringify(reason)))
      let beat = null
      let dragged = [] // When, and from where, the server last put the bot back
      bot.on('forcedMove', () => {
        if (!tasks || !bot.entity || session?.bot !== bot) return
        const now = Date.now()
        dragged = dragged.filter((d) => now - d.at < WITHIN)
        dragged.push({ at: now, from: bot.entity.position.clone() })
        if (dragged.length < PUT_BACK || bot.entity.position.distanceTo(dragged[0].from) > 1) return
        if (now - rejoinedAt < 60000) return
        // Coming in afresh makes the server send the world again
        rejoinedAt = now
        dragged = []
        tasks.stop()
        session = null
        notify('progress', { do: 'rejoin' })
        bot.quit()
        join({ port, owner, home: tasks.home?.() ?? home }).catch((error) => notify('bot_end', { reason: error.message }))
      })
      bot.on('end', (reason) => {
        clearInterval(beat)
        if (!tasks) return give(String(reason))
        if (session?.bot !== bot) return
        session = null
        tasks.stop()
        notify('bot_end', { reason: String(reason) })
      })
      let dead = false
      bot.on('death', () => {
        if (!tasks) return
        if (!tasks.died) return tasks.stop()
        dead = true
        notify('death', tasks.died())
      })
      // Alive again after a death: fetch what was dropped. A change of world also "spawns", and is not one.
      bot.on('spawn', () => {
        if (!tasks || !dead) return
        dead = false
        setTimeout(async () => {
          if (session?.bot !== bot) return
          try {
            const result = await tasks.recover()
            if (result.reason !== 'no_death') notify('recovered', result)
          } catch (error) {
            console.error(error.message)
          }
        }, respawnMs)
      })
      bot.on('health', () => tasks?.hurt())
      bot.on('chat', (username, message) => {
        if (!tasks || username === bot.username || username.toLowerCase() !== owner.toLowerCase()) return
        // "stop" is obeyed here and now, without waiting for anyone
        const stopped = ownerCommand(username, owner, message) === 'stop'
        if (stopped) tasks.stop()
        notify('owner_chat', { message, stopped })
      })
      bot.once('spawn', () => {
        clearTimeout(timer)
        tasks = load(bot, owner, { home, progress: (step) => notify('progress', step) })
        joining = null
        session = { bot, tasks }
        // Eating, putting on armour and getting away from danger do not wait for an order
        if (tasks.tick) beat = setInterval(() => tasks.tick().catch((error) => console.error(error.message)), tickMs)
        resolve({ joined: true })
      })
    })
  }

  async function run(name, args) {
    if (name === 'join') return join(args)
    if (!TOOLS.some((t) => t.name === name)) throw new Error('unknown_command')
    if (!session) throw new Error('not_joined')
    const { tasks } = session
    if (name === 'collect_wood') return tasks.collectWood(args.count)
    if (name === 'say') return tasks.say(args.text ?? '')
    if (name === 'goal') return tasks.goal(String(args.item ?? ''), args.count ?? 1)
    if (name === 'set_home') return tasks.setHome()
    if (name === 'give') return tasks.give(String(args.item ?? ''), args.count)
    if (name === 'chest_take') return tasks.chestTake(String(args.item ?? ''), args.count)
    if (name === 'chest_look') return tasks.chestLook()
    if (name === 'goto') return tasks.goto(args)
    if (name === 'explore') return tasks.explore(String(args.direction ?? ''))
    return tasks[name]()
  }

  async function answer({ id, method, params }) {
    if (method === 'initialize')
      return send({
        id,
        result: {
          protocolVersion: '2025-11-25',
          capabilities: { tools: {} },
          serverInfo: { name: 'fairy-minecraft', version: '0.1.0' },
        },
      })
    if (method === 'tools/list') return send({ id, result: { tools: TOOLS } })
    if (method !== 'tools/call') return send({ id, error: { code: -32601, message: 'unknown method' } })
    let data
    let isError = false
    try {
      data = await run(params?.name, params?.arguments ?? {})
    } catch (error) {
      data = { error: error.message }
      isError = true
    }
    send({ id, result: { content: [{ type: 'text', text: JSON.stringify(data) }], structuredContent: data, isError } })
  }

  return {
    handle(line) {
      let message
      try {
        message = JSON.parse(line)
      } catch {
        return
      }
      if (message?.id !== undefined && typeof message.method === 'string') answer(message)
    },
    close() {
      session?.bot.quit()
      joining?.quit()
    },
  }
}

function main() {
  const mineflayer = require('mineflayer')
  const { pathfinder, Movements, goals } = require('mineflayer-pathfinder')
  const { createTasks } = require('./tasks')
  const { travel } = require('./movements')
  // stdout carries the protocol only; anything a library prints goes to stderr
  console.log = console.info = console.warn = console.error
  const server = createServer({
    write: (line) => process.stdout.write(line + '\n'),
    createBot: (options) => {
      const bot = mineflayer.createBot(options)
      bot.loadPlugin(pathfinder)
      return bot
    },
    load: (bot, owner, { home, progress }) => {
      // The ways of getting about change the moment a home is known
      const use = (place) => bot.pathfinder.setMovements(travel(bot, Movements, place))
      use(home)
      const tasks = createTasks(bot, { owner, goals, home, progress })
      const setHome = tasks.setHome
      tasks.setHome = () => {
        const result = setHome()
        use(result.home)
        return result
      }
      return tasks
    },
  })
  const lines = require('node:readline').createInterface({ input: process.stdin })
  lines.on('line', server.handle)
  // Fairy closed or died: leave the world and end
  lines.on('close', () => {
    server.close()
    setTimeout(() => process.exit(0), 500)
  })
}

module.exports = { createServer }
if (require.main === module) main()
