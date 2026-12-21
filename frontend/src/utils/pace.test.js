import test from 'node:test'
import assert from 'node:assert/strict'
import {groupWords,paceAfter} from './pace.js'

test('phrases stop at punctuation and cap at three words',()=>{
  const words='Take care, we will meet tomorrow.'.split(' ')
  assert.deepEqual(groupWords(words,0,true),['Take','care,'])
  assert.deepEqual(groupWords(words,2,true),['we','will','meet'])
  assert.deepEqual(groupWords(words,2,false),['we'])
})
test('ambiguous recall keeps pace and limits apply',()=>{
  assert.equal(paceAfter(300,'Retry. Try again.'),270)
  assert.equal(paceAfter(790,'Correct'),800)
  assert.equal(paceAfter(300,'Unclear'),300)
})