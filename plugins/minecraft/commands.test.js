const test = require('node:test')
const assert = require('node:assert')
const { ownerCommand } = require('./commands')

test('owner orders', () => {
  assert.equal(ownerCommand('Me', 'me', 'ตามมา'), 'follow')
  assert.equal(ownerCommand('me', 'me', ' Follow '), 'follow')
  assert.equal(ownerCommand('me', 'me', 'หยุด'), 'stop')
  assert.equal(ownerCommand('me', 'me', 'stop'), 'stop')
})

test('everything else is ignored', () => {
  assert.equal(ownerCommand('other', 'me', 'ตามมา'), null)
  assert.equal(ownerCommand('me', 'me', 'อย่าตามมา'), null)
  assert.equal(ownerCommand('me', 'me', 'hello'), null)
  assert.equal(ownerCommand('me', 'me', 'constructor'), null)
})
