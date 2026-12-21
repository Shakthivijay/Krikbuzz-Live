const $=id=>document.getElementById(id), put=(id,t)=>$(id).textContent=t
let user=JSON.parse(sessionStorage.user||'null'), balls=JSON.parse(localStorage.balls||'[]'), slot, online=false
const root='/api/matches/demo/'
async function api(url,data){
 const res=await fetch(url.startsWith('/')?url:root+url,data?{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+user?.token},body:JSON.stringify(data)}:{})
 const json=await res.json()
 if(!res.ok)throw Error(json.error||'Request failed')
 return json
}
function el(tag,text,cls=''){
 const e=document.createElement(tag)
 e.textContent=text;e.className=cls;return e
}
function line(...nodes){
 const e=el('div','','line');e.append(...nodes);return e
}
const chip=r=>el('span',r,'chip c'+r)
function feed(){
 $('feed').replaceChildren(...balls.slice(-16).reverse().map(b=>line(el('small',b.overs),chip(b.result),b.commentary,el('strong',b.runs+'/'+b.wickets))))
}
function render(){
 const b=balls.at(-1)
 if(!b)return
 localStorage.balls=JSON.stringify(balls)
 put('meta','CHENNAI vs MUMBAI · T20 · INNINGS '+b.innings)
 put('team',b.team)
 put('score',b.runs+'/'+b.wickets)
 put('overs',b.overs+' ov')
 put('rate','CRR '+b.rate.toFixed(2)+(b.target?'   ·   Target '+b.target:'')+(b.done?'   ·   Innings complete':''))
 $('recent').replaceChildren(...b.recent.map(chip))
 $('card').replaceChildren(line('Batter',el('strong','Runs (balls)')),...Object.entries(b.bat).map(([name,[r,n]])=>line(name,el('strong',r+' ('+n+')'))),...(b.summary||[]).map(t=>line(t)))
 const next=b.done?{game:b.game+(b.innings===2),innings:3-b.innings,over:1}:{game:b.game,innings:b.innings,over:b.over+1}
 if(JSON.stringify(next)!==JSON.stringify(slot)){
 slot=next
 put('round','INN '+slot.innings+' · OVER '+slot.over)
 put('notice','Exact +10 · Adjacent +3')
 }
 const pick=sessionStorage[user?.user.id+JSON.stringify(slot)]
 for(const btn of $('picks').children){
 btn.disabled=!online||!!pick||slot.over>20
 btn.classList.toggle('chosen',pick===btn.textContent)
 }
 if(slot.over>20)put('notice','Final over in progress')
 else if(pick)put('notice','Prediction saved · '+pick+' runs')
 feed()
}
function leaders(list){
 $('leaders').replaceChildren(...list.map((p,i)=>line('#'+(i+1),p.name,el('strong',p.points+' pts'))))
 if(!list.length)put('leaders','No scores yet. Predict an over to join.')
}
function message(m){
 const box=$('messages')
 if(!box.children.length)box.replaceChildren()
 const p=el('p','');p.append(el('b',m.name+'  '),m.text);box.append(p)
 if(box.children.length>50)box.firstChild.remove()
 box.scrollTop=box.scrollHeight
}
async function connect(){
 try{
 const m=(await api('/api/matches')).matches[0]
 put('mode',m.ai?'AI assisted · Current innings':'Local answers · Current innings')
 if(!balls.length||balls.at(-1).seq>m.latest.seq){
 balls=(await api('balls?since='+Math.max(0,m.latest.seq-16))).balls
 render()
 }
 const ws=new WebSocket((location.protocol==='https:'?'wss':'ws')+'://'+location.host+'/ws?matchId=demo&since='+balls.at(-1).seq)
 ws.onopen=()=>{
 online=true;put('status','● LIVE DEMO');render()
 api('leaderboard').then(d=>leaders(d.leaderboard)).catch(()=>put('leaders','Rankings unavailable'))
 api('chat').then(d=>{put('messages','Start the conversation');d.messages.forEach(message)}).catch(()=>put('messages','Chat unavailable'))
 }
 ws.onmessage=({data})=>{
 const b=JSON.parse(data)
 if(b.type==='ball'){
 if(b.seq!==balls.at(-1).seq+1)return ws.close()
 if(b.game!==balls.at(-1).game)leaders([])
 balls.push(b);balls=balls.slice(-16);render()
 }else if(b.type==='chat')message(b)
 else if(b.type==='leaderboard')leaders(b.leaderboard)
 else if(b.type==='commentary'){
 const ball=balls.find(x=>x.seq===b.seq)
 if(ball){ball.commentary=b.text;feed()}
 }
 }
 ws.onclose=retry
 }catch{retry()}
}
function retry(){online=false;put('status','Offline · Retrying');render();setTimeout(connect,2000)}
for(const btn of document.querySelectorAll('nav button'))btn.onclick=()=>{
 for(const tab of document.querySelectorAll('nav button')){
 $(tab.dataset.panel).hidden=tab!==btn
 tab.classList.toggle('active',tab===btn)
 }
}
const modal=document.querySelector('dialog'),auth=$('auth'),[nameField,email,password]=auth.querySelectorAll('input')
function account(){put('account',user?'Sign out':'Sign in')}
$('account').onclick=()=>{
 if(!user)return modal.showModal()
 user=null;sessionStorage.removeItem('user');account();render()
}
$('close').onclick=()=>modal.close()
$('toggle').onclick=()=>{
 nameField.hidden=!nameField.hidden
 nameField.required=!nameField.hidden
 auth.querySelector('h2').textContent=nameField.hidden?'Sign in':'Create account'
 put('toggle',nameField.hidden?'Create account':'Sign in');put('issue','')
}
auth.onsubmit=async e=>{
 e.preventDefault()
 try{
 user=await api('/api/auth/'+(nameField.hidden?'login':'signup'),{name:nameField.value,email:email.value,password:password.value})
 sessionStorage.user=JSON.stringify(user);account();modal.close();auth.reset();render()
 }catch(err){put('issue',err.message)}
}
for(const btn of $('picks').children)btn.onclick=async()=>{
 if(!user)return modal.showModal()
 const target=slot,bucket=btn.textContent,id=user.user.id
 try{
 await api('predictions',{...target,bucket})
 sessionStorage[id+JSON.stringify(target)]=bucket;render()
 }catch(err){put('notice',err.message)}
}
$('chat').onsubmit=async e=>{
 e.preventDefault()
 if(!user)return modal.showModal()
 const input=e.target.elements[0]
 try{await api('chat',{text:input.value});input.value='';put('warning','')}
 catch(err){put('warning',err.message)}
}
const question=$('ask').elements[0]
$('ask').onsubmit=async e=>{
 e.preventDefault();put('answer','Checking scorecard…')
 try{put('answer',(await api('ask',{question:question.value})).answer)}
 catch(err){put('answer',err.message)}
}
$('quick').onclick=()=>{question.value=$('quick').textContent;$('ask').requestSubmit()}
const Speech=window.SpeechRecognition||window.webkitSpeechRecognition
if(Speech){
 $('voice').hidden=false
 $('voice').onclick=()=>{
 const mic=new Speech();mic.lang='en-IN'
 mic.onresult=e=>{question.value=e.results[0][0].transcript;$('ask').requestSubmit()}
 mic.onerror=()=>put('answer','Voice unavailable. Type your question.')
 mic.start()
 }
}
account();render();connect()
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')
