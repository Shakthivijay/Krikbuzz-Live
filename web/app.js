import { $, put, el, count, save } from './ui.js'
import { state, api, show } from './client.js'
import { renderMatch, delivery } from './match.js'
import { drawPicks, loadFans, settle, chatEvent, onPoll, onRanking } from './fans.js'
import './extras.js'
import { appendBall, live, play, refine, watching } from './playback.js'

const cacheKey = 'krik-demo-v3'
let generation = 0
let socket, timer, watchdog
let failures = 0
let lastSignal = Date.now()

function status(online, text = '') {
  if (!online) live()
  $('pace').disabled = !online
  state.online = online
  const syncing = !online && (!text || text.startsWith('Sync') || text.startsWith('Catching'))
  put('status', online ? 'Live' : syncing ? 'Syncing' : 'Offline')
  put('chat-status', online ? 'Live' : syncing ? 'Connecting' : 'Offline')
  for (const id of ['status','chat-status']) $(id).classList.toggle('online', online)
  $('network').hidden = online || !text
  put('connection', text)
  $('retry').hidden = syncing
  for (const node of document.querySelectorAll('#chat button,#ask button,#quick button,#emoji button')) node.disabled = !online
  drawPicks()
}

function draw(changedSeq) {
  const match = state.match
  if (!match) return
  put('mode', match.ai ? 'AI assisted' : 'Scorecard')
  $('mode').title = match.ai ? 'AI with verified current innings stats' : 'Using local scorecard answers for this innings'
  const view = watching()
  if (changedSeq == null || changedSeq <= view.latest.seq) renderMatch(view)
  drawPicks()
  save(cacheKey, match)
}

// Keep just one full snapshot per innings. Feed rows need only display fields.
function applyBall(b) {
  const m = state.match
  const nextGame = m.latest.game !== b.game
  if (nextGame) $('catchup').hidden = true
  appendBall(m, b)
  draw(b.seq)
  settle(b, nextGame)
  play(b)
}

function update(event) {
  if (event.type === 'chat') chatEvent(event)
  if (event.type === 'poll') onPoll(event)
  if (event.type === 'leaderboard') onRanking(event)
  if (event.type === 'commentary' || event.type === 'summary') {
    refine(event)
    draw(event.seq)
  }
}

function showRecap(missed) {
  const title = (missed.total === 1 ? '1 delivery' : missed.total + ' deliveries') + ' while you were away'
  put('missed', title + ' · View recap')
  $('catchup').hidden = false
  $('missed').onclick = () => show('catchup', 'While you were away',
    el('p', title + ' · ' + count(missed.runs, 'run') + ' · ' + count(missed.wickets, 'wicket') +
      (missed.total > missed.balls.length ? '. Showing the latest ' + missed.balls.length + '.' : '.')),
    ...missed.balls.slice().reverse().map(delivery))
}
$('dismiss').onclick = () => { $('catchup').hidden = true }

function disconnect() {
  generation++
  clearTimeout(timer)
  clearInterval(watchdog)
  socket?.close()
  socket = null
}
function retry() {
  disconnect()
  status(false, state.match ? 'Offline · Showing the last saved score. Retrying…' : 'Match unavailable. Retrying…')
  const delay = Math.min(10000, 700 * 2 ** failures++)
  timer = setTimeout(connect, delay + Math.random() * 350)
}

async function connect() {
  disconnect()
  const version = generation
  status(false, state.match ? 'Syncing the latest score…' : '')
  try {
    const snapshot = (await api('/api/matches?include=feed')).matches.find(m => m.id === 'demo')
    // An older worker may still be serving /matches during a rolling update.
    if (!snapshot.feed) {
      snapshot.epoch = 'legacy'
      const history = await api('balls?since=' + Math.max(0, snapshot.latest.seq - 300))
      snapshot.feed = history.balls.filter(b => b.game === snapshot.latest.game && b.seq <= snapshot.latest.seq)
    }
    if (generation !== version) return
    const high = snapshot.latest.seq
    const reset = !state.match?.latest || state.match.epoch !== snapshot.epoch || state.match.latest.seq > high
    let cursor = reset ? high : state.match.latest.seq
    const gap = high - cursor
    const missed = {total:0, runs:0, wickets:0, balls:[]}
    function ready() {
      state.match = snapshot
      failures = 0
      draw()
      status(true)
      loadFans(reset)
      if (missed.total) showRecap(missed)
    }
    if (!gap) {
      state.match = snapshot
      draw()
    } else status(false, 'Catching up on ' + gap + ' missed ' + (gap === 1 ? 'delivery' : 'deliveries') + '…')
    const url = new URL('/ws', location.href)
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
    url.search = new URLSearchParams({matchId:'demo', since:cursor})
    socket = new WebSocket(url)
    lastSignal = Date.now()
    watchdog = setInterval(() => {
      if (Date.now() - lastSignal > 9500) retry()
    }, 3000)
    socket.onopen = () => {
      if (generation === version && !gap) ready()
    }
    socket.onmessage = e => {
      if (version !== generation) return
      const event = JSON.parse(e.data)
      if (event.type !== 'ball') {
        if (cursor >= high) update(event)
        return
      }
      lastSignal = Date.now()
      if (event.seq !== cursor + 1) return retry()
      cursor = event.seq
      if (cursor > high) {
        applyBall(event)
        return
      }
      // Validate every missed sequence. Paint once at the snapshot boundary
      // instead of animating old balls through a stale scorecard.
      missed.total++
      missed.runs += event.result === 'Wd' ? 1 : Number(event.result) || 0
      missed.wickets += Number(event.result === 'W')
      missed.balls.push(event)
      if (missed.balls.length > 60) missed.balls.shift()
      if (cursor === high) ready()
    }
    socket.onclose = () => { if (generation === version) retry() }
  } catch {
    if (generation === version) retry()
  }
}
$('retry').onclick = connect
window.addEventListener('commentarychange', () => {
  if (state.match) renderMatch(watching())
})
window.addEventListener('online', connect)
window.addEventListener('offline', retry)
window.addEventListener('pagehide', disconnect)
window.addEventListener('pageshow', e => { if (e.persisted) connect() })
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && (!state.online || Date.now() - lastSignal > 9000)) connect()
})
draw()
connect()
