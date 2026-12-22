const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));

async function sendMember(payload,token,post,pause){
  for(let attempt=1;attempt<=3;attempt++){
    let code='network', wait=attempt*2000, retry=true;
    try {
      const res=await post('https://api.telegram.org/bot'+token+'/sendMessage',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(payload),signal:AbortSignal.timeout(15000)
      });
      const body=await res.json().catch(()=>null);
      if(body?.ok && body.result?.message_id) return true;
      code=Number(body?.error_code || res.status);
      retry=code===429 || code===408 || (code>=500 && code<600);
      if(code===429) wait=(Number(body?.parameters?.retry_after ?? 5)+1)*1000;
      if(code===200) code='missing_receipt';
    } catch(err) {
      if(err?.name==='TimeoutError') code='timeout';
    }
    const again=retry && attempt<3 && wait>0 && wait<=60000;
    console.warn('[Members] delivery error',{code,attempt,retryMs:again?wait:0});
    if(!again) return false;
    await pause(wait);
  }
}

exports.broadcast=async function(payload,token,post=fetch,pause=sleep){
  const ids=new Set(JSON.parse(process.env.TEST_BOT_MEMBERS || '[]').map(String));
  ids.delete(String(payload.chat_id));
  let sent=0,failed=0;
  for(const id of ids){
    if(!/^\d+$/.test(id)) continue;
    if(await sendMember({...payload,chat_id:id,reply_markup:undefined},token,post,pause)) sent++;
    else failed++;
  }
  if(sent||failed) console.log('[Members]',{sent,failed});
  if(failed) console.warn('::warning::Some subscriber notifications failed');
  return {sent,failed};
};
