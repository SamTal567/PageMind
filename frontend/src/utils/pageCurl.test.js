import test from 'node:test'
import assert from 'node:assert/strict'
import { curlGeometry, canCurl } from './pageCurl.js'

test('paper stays connected and retains its length through the turn',()=>{
  for(const t of [0,.2,.5,.9,1]){
    const strips=curlGeometry(960,t,32)
    strips.forEach(({x,z,angle},i)=>{
      if(t===0) assert.deepEqual([x,z,angle],[30*i,0,0])
      if(t===1) assert.ok(Math.abs(x)<1e-9)
      if(i>0)assert.ok(Math.abs(Math.hypot(x-strips[i-1].x,z-strips[i-1].z)-30)<1e-9)
    })
  }
})
test('motion is limited to adjacent fit-width pages',()=>{
  const state={motion:true,reduced:false,from:3,to:4,zoom:1,width:980,height:1480}
  assert.equal(canCurl(state),true)
  assert.equal(canCurl({...state,to:2}),true)
  for(const guard of [{motion:false},{reduced:true},{to:5},{zoom:2},{width:0},{height:9000}])
    assert.equal(canCurl({...state,...guard}),false)
})
