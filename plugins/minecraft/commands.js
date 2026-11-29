// A whole message must be the order, so "อย่าตามมา" is not "ตามมา"
const ORDERS = new Map([
  ['ตามมา', 'follow'],
  ['follow', 'follow'],
  ['หยุด', 'stop'],
  ['stop', 'stop'],
])

function ownerCommand(sender, owner, message) {
  if (sender.toLowerCase() !== owner.toLowerCase()) return null
  return ORDERS.get(message.trim().toLowerCase()) ?? null
}

module.exports = { ownerCommand }
