// Recipient IDs are available only to the Telegram delivery steps.
exports.broadcast = async function(payload,token,post=fetch) {
  const ids=new Set(JSON.parse(process.env.TEST_BOT_MEMBERS || '[]').map(String));
  ids.delete(String(payload.chat_id));
  let sent=0,failed=0;
  for(const id of ids){
    if(!/^\d+$/.test(id)) continue;
    try {
      const res=await post('https://api.telegram.org/bot'+token+'/sendMessage',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({...payload,chat_id:id,reply_markup:undefined}),
        signal:AbortSignal.timeout(15000)
      });
      if((await res.json()).ok) sent++; else failed++;
    } catch { failed++; }
  }
  if(sent||failed) console.log('[Members]',{sent,failed});
  if(failed) console.warn('::warning::Some subscriber notifications failed');
  return {sent,failed};
};
