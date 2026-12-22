const assert=require('node:assert/strict');
const test=require('node:test');
const {broadcast}=require('./members.cjs');
// Mock failures must not generate real GitHub Actions warnings.
test.beforeEach(t=>{t.mock.method(console,'warn',()=>{});});
test('Only retry the affected recipient and never forward owner controls',async()=>{
  process.env.TEST_BOT_MEMBERS='["1","2","2","3"]';
  const calls=[],waits=[];
  const result=await broadcast({chat_id:'1',reply_markup:{}},'mock',async(_,opts)=>{
    const p=JSON.parse(opts.body);
    calls.push(p.chat_id);
    assert.equal(p.reply_markup,undefined);
    const body=[{ok:true,result:{message_id:1}},{error_code:429,parameters:{retry_after:3}},{error_code:503},{ok:true,result:{message_id:2}}][calls.length-1];
    return {json:async()=>body};
  },ms=>waits.push(ms));
  assert.deepEqual(calls,['2','3','3','3']);
  assert.deepEqual(waits,[4000,4000]);
  assert.deepEqual(result,{sent:2,failed:0});
});
test('Bound retries and stop on permanent errors',async()=>{
  process.env.TEST_BOT_MEMBERS='["2"]';
  for(const [code,expected] of [[403,1],[400,1],[429,1],[503,3],[0,3]]){
    let calls=0;
    const result=await broadcast({chat_id:'1'},'mock',async()=>{
      calls++;
      if(!code) throw Error('offline');
      return {json:async()=>({error_code:code,parameters:{retry_after:120}})};
    },async()=>{});
    assert.equal(calls,expected);
    assert.equal(result.failed,1);
  }
});
