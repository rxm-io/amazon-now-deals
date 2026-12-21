const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const pin = JSON.parse(fs.readFileSync('upstream.json','utf8'));
const sha = s => {
  if (!/^[0-9a-f]{40}$/.test(s)) throw Error('Expected a full lowercase Git commit SHA');
  return s;
};
const output = (key,value) => fs.appendFileSync(process.env.GITHUB_OUTPUT,key+'='+value+'\n');
const git = (...args) => execFileSync('git',['-C','source',...args],{encoding:'utf8'}).trim();
const project = 'https://github.com/jairaj26/amazon-now-deals';
function merge() {
  const target=sha(process.env.TARGET);
  if(pin.current!==process.env.EXPECTED || sha(git('rev-parse','HEAD'))!==target) throw Error('Stale source');
  const args=['diff','--no-renames',pin.current,target,'--','bot'];
  const names=git(...args.slice(0,4),'--name-only','--','bot').split('\n').filter(Boolean);
  if(names.some(n=>!/^bot\/[a-zA-Z0-9_]+\.py$/.test(n))) throw Error('Dependency or layout change requires manual review');
  if(!names.length) return;
  const patch=execFileSync('git',['-C','source',...args]);
  execFileSync('git',['apply','--index','--whitespace=nowarn','-'],{input:patch});
  for(const file of names) if(!fs.existsSync(file)||!fs.lstatSync(file).isFile()) throw Error('Unexpected bot file change');
}
function plan() {
  const mode = process.env.MODE;
  if (!['check','preview','approve','dismiss','rollback'].includes(mode)) throw Error('Unknown mode');
  const head = sha(git('rev-parse','HEAD'));
  const target = mode==='rollback' ? sha(pin.previous) : head;
  if (['approve','dismiss','rollback'].includes(mode) && (sha(process.env.REQUESTED)!==target || target===pin.current)) throw Error('Version mismatch or no change. Check again.');
  output('target',target);
  output('changed',target!==pin.current && (mode!=='check' || target!==pin.dismissed));
  const range = pin.current+'..'+target;
  const titles = git('log','--no-merges','-5','--format=%h %s',range)
    .split('\n').filter(Boolean).map(t=>'• '+t.replace(/[\p{Cf}\p{Cc}]/gu,' ').slice(0,140));
  const files = git('diff','--name-only',pin.current,target).split('\n').filter(Boolean);
  const areas = [
    [/scraper/,'price collection'],[/config/,'filters'],[/main.py/,'deal rules'],[/telegram/,'Telegram'],
    [/requirements/,'dependencies'],[/workflows/,'source workflows'],[/bookmarklet|\.js$/,'browser tool']
  ].filter(([pattern])=>files.some(f=>pattern.test(f))).map(([,label])=>label);
  const stats='Only bot Python changes are applied. Local history, scheduling and alerts stay separate.';
  const summary=[files.length+' files changed',areas.join(', '),stats,...titles].filter(Boolean).join('\n');
  output('summary',Buffer.from(summary).toString('base64'));
  fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY,'Current '+pin.current+' → '+target+'\n\n'+stats+'\n\n[Compare source]('+project+'/compare/'+pin.current+'...'+target+')\n');
}
async function notify() {
  const {MODE,TARGET,RESULT,SUMMARY,TELEGRAM_BOT_TOKEN,TELEGRAM_CHAT_ID,GITHUB_RUN_ID}=process.env;
  const target=sha(TARGET);
  const base='https://github.com/rxm-io/amazon-now-deals/actions';
  const changed=target!==pin.current;
  const text=[changed?'🔔 Amazon Now upstream update':'✅ Amazon Now update monitor test',
    'Live: '+pin.current.slice(0,7),changed?'Candidate: '+target:'Already on latest version.',
    changed ? 'What changed?\n'+Buffer.from(SUMMARY,'base64').toString() : 'No pending changes.',
    RESULT==='success'?'✅ Merge, syntax and offline alert tests passed.':'❌ Compatibility check failed. Do not deploy.',
    'Live scanner unchanged. No live scan or security audit.',
    changed?project+'/compare/'+pin.current+'...'+target:null,
    base+'/runs/'+GITHUB_RUN_ID,
    changed ? 'Owner review • GitHub → Run workflow → main\n'+
      (RESULT==='success'?'approve = install this version\n':'')+
      'dismiss = skip this version\nPaste the full candidate SHA into sha. No action keeps the live version.' : null
  ].filter(Boolean).join('\n\n');
  const keyboard=changed?{inline_keyboard:[
    [{text:'View changes',url:project+'/compare/'+pin.current+'...'+target}],
    [{text:RESULT==='success'?'Review • Approve / Dismiss':'Review • Dismiss',url:base+'/workflows/upstream.yml'}]
  ]}:undefined;
  const payload={chat_id:TELEGRAM_CHAT_ID,text,reply_markup:keyboard,disable_web_page_preview:true};
  // Only GitHub verifies the owner and records an approval.

  const res=await fetch('https://api.telegram.org/bot'+TELEGRAM_BOT_TOKEN+'/sendMessage',{
    method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(payload),signal:AbortSignal.timeout(15000)
  }).catch(()=>{throw Error('Telegram connection failed')});
  if(!res.ok || !(await res.json()).ok) throw Error('Telegram send failed: '+res.status);
  await require('./members.cjs').broadcast(payload,TELEGRAM_BOT_TOKEN);
  console.log('Telegram accepted the update summary');
}
sha(pin.current);
switch(process.argv[2]){
  case 'merge': merge();break;
  case 'pin': output('current',pin.current);break;
  case 'plan': plan();break;
  case 'notify': notify().catch(e=>{console.error(e.message);process.exitCode=1});break;
  case 'apply': {
    const next=sha(process.env.TARGET);
    if(pin.current!==process.env.EXPECTED || next!==sha(process.env.REQUESTED) || next===pin.current) throw Error('Stale approval');
    if(process.env.MODE==='rollback' && next!==pin.previous) throw Error('Not previous pin');
    if(!['approve','rollback','dismiss'].includes(process.env.MODE)) throw Error('Invalid decision');
    const decision=process.env.MODE==='dismiss'?{...pin,dismissed:next}:{current:next,previous:pin.current};
    fs.writeFileSync('upstream.json',JSON.stringify(decision,null,2)+'\n');
    break;
  }
  default: throw Error('Unknown operation');
}
