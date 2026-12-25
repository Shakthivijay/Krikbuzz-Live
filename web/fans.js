import {
  $, put, el, group, icon, button, empty, pressed, count, percent, sideName,
  slotKey, nextSlot, formatBucket, toast
} from './ui.js'
import { state, session, fan, show, dialog, api } from './client.js'

let predictions = []
let rankings = []
let votes
let saving = false
let myVersion = 0
let rankingVersion = 0
let pendingAction
let mineError = ''
let rankError = ''
let submitting = false

function avatar(person) {
  const letters = person.name.trim().split(/\s+/u).slice(0, 2).map(word => Array.from(word)[0]).join('')
  return el('span', letters.toUpperCase(), 'avatar a' + ((person.uid || person.id) % 4))
}

export function signIn(after) {
  pendingAction = after
  changeAuth(false)
  show('auth', 'Sign in')
  $('email').focus()
}

function changeAuth(signup) {
  put('modal-heading', signup ? 'Create account' : 'Sign in')
  put('submit-auth', signup ? 'Create account' : 'Sign in')
  put('toggle', signup ? 'Already a fan? Sign in' : 'New here? Create account')
  put('intro', signup ? 'Join the match to chat, predict and compete.' : 'Sign in to predict, chat and track your points.')
  $('name-label').hidden = !signup
  $('name').required = signup
  $('password').autocomplete = signup ? 'new-password' : 'current-password'
  put('issue', '')
}

$('toggle').onclick = () => {
  changeAuth($('name-label').hidden)
  $($('name').required ? 'name' : 'email').focus()
}
$('auth').onsubmit = async e => {
  e.preventDefault()
  if (submitting) return
  submitting = $('submit-auth').disabled = $('toggle').disabled = true
  const signup = $('name').required
  const action = signup ? 'signup' : 'login'
  put('submit-auth', signup ? 'Creating account…' : 'Signing in…')
  put('issue', '')
  try {
    const data = await api('/api/auth/' + action, {
      email:$('email').value.trim(), password:$('password').value, name:$('name').value.trim()
    })
    session(data)
    $('modal').close()
    toast('Welcome, ' + data.user.name + '!')
    if (pendingAction) $('modal').addEventListener('close', pendingAction, {once:true})
  } catch (e) {
    put('issue', e.message)
  } finally {
    submitting = $('submit-auth').disabled = $('toggle').disabled = false
    put('submit-auth', signup ? 'Create account' : 'Sign in')
  }
}

function profile() {
  const me = fan()
  if (!me) return signIn()
  const info = group('identity', avatar(me), group('', el('b', me.name), el('p', me.email)))
  const issue = el('p', '', 'error')
  const signout = button('Sign out', async () => {
    signout.disabled = true
    try {
      await api('/api/auth/logout', {}, true)
      session(null)
      $('modal').close()
      toast('Signed out')
    } catch (e) {
      issue.textContent = e.message
      signout.disabled = false
    }
  }, 'primary')
  show('profile', 'Your account', info, button('View my picks', myPicks, 'more'), issue, signout)
  if (me.role === 'admin') {
    const simulate = button('Simulate one ball', async () => {
      simulate.disabled = true
      try {
        await api('simulate', {}, true)
        $('modal').close()
      } catch (e) {
        issue.textContent = e.message
      } finally { simulate.disabled = false }
    }, 'more')
    signout.before(simulate)
  }
}
$('account').onclick = profile

function account() {
  myVersion++
  predictions = []
  mineError = ''
  const me = fan()
  $('account').replaceChildren(...(me ? [el('span', me.name), icon('down')] : ['Sign in', icon('arrow')]))
  $('account').title = me ? 'Your account' : 'Sign in'
  put('warning', '')
  put('notice', '')
  refreshPicks()
  drawPicks()
  drawLeaders()
}
window.addEventListener('sessionchange', account)

function drawLeaders() {
  const leaders = $('leaders')
  const rows = rankings.map((person, i) => {
    const name = el('span')
    name.append(el('b', person.name), el('small', person.exact + ' exact · ' + count(person.played, 'pick')))
    return group('list-item' + (person.id === fan()?.id ? ' me' : ''),
      el('span', '#' + (i + 1)), avatar(person), name, el('strong', person.points + ' pts'))
  })
  const none = () => empty(rankError || 'Make a pick to join the board when the over ends.')
  if (dialog === 'ranks') {
    $('details').replaceChildren(el('p', 'Match #' + (state.match?.latest.game || '–') + ' · Rankings reset every match.'),
      ...(rows.length ? rows : [none()]))
  }
  leaders.replaceChildren(...(rows.length ? rows.slice(0, 3).map(row => row.cloneNode(true)) : [none()]))
}

function leaderboard() {
  show('ranks', 'Leaderboard')
  drawLeaders()
  refreshLeaders()
}
$('all-ranks').onclick = leaderboard

function history() {
  if (dialog !== 'mine') return
  const played = predictions.filter(p => p.points != null && p.game === state.match?.latest.game)
  const points = played.reduce((n, p) => n + p.points, 0)
  const exact = played.filter(p => p.points === 10).length
  const head = el('p', 'This match · ' + points + ' pts · ' + exact + ' exact from ' + count(played.length, 'pick'))
  const rows = predictions.map(p => {
    const desc = el('span')
    desc.append(el('b', sideName(p.innings) + ' · Over ' + p.over),
      el('small', 'Match #' + p.game + ' · Picked ' + formatBucket(p.bucket) +
        (p.runs == null ? '' : ' · ' + count(p.runs, 'run'))))
    return group('list-item' + (p.points === 10 ? ' me' : ''), desc,
      el('strong', p.points == null ? 'Locked' : '+' + p.points + ' pts'))
  })
  $('details').replaceChildren(head, ...(rows.length ? rows : [empty(mineError || 'Your predictions will appear here.')]))
}

function myPicks() {
  if (!fan()) return signIn(myPicks)
  show('mine', 'My picks')
  history()
  refreshPicks()
}

async function refreshPicks() {
  if (!fan() || !state.online) return
  const version = ++myVersion
  try {
    const result = await api('predictions', null, true)
    if (version !== myVersion) return
    mineError = ''
    predictions = result.predictions
    if (fan().role !== result.user.role) state.session.user = result.user
    history()
    drawPicks()
  } catch (e) {
    if (version !== myVersion) return
    mineError = e.message
    history()
  }
}

async function refreshLeaders() {
  if (!state.online) return
  const version = ++rankingVersion
  try {
    const data = await api('leaderboard')
    if (version === rankingVersion) onRanking(data)
  } catch (e) {
    if (version !== rankingVersion) return
    rankError = e.message
    drawLeaders()
  }
}

export function onRanking(event) {
  if (event.game !== state.match.latest.game) return
  rankingVersion++
  rankings = event.leaderboard
  rankError = ''
  drawLeaders()
}

export function onPoll(event) {
  if (!state.match || slotKey(event) !== slotKey(nextSlot(state.match.latest))) return
  // Counts for one open over only ever increase, even across Redis workers.
  if (votes && slotKey(votes) === slotKey(event)) {
    for (const key of Object.keys(event.counts)) event.counts[key] = Math.max(event.counts[key], votes.counts[key])
  }
  votes = event
  drawPicks()
}

let openSlot
export function drawPicks() {
  const b = state.match?.latest
  if (!b) return
  const slot = nextSlot(b)
  const key = slotKey(slot)
  const pick = predictions.find(p => slotKey(p) === key)
  const closed = slot.over > 20
  const changed = openSlot !== key
  openSlot = key
  if (changed) put('notice', '')
  put('live-slot', 'Live match #' + slot.game + ' · ' + sideName(slot.innings) + ' innings')
  put('round', closed ? 'Final over' : 'Over ' + slot.over)
  put('prompt', closed ? 'Picks reopen at the innings break.' :
    pick ? 'Your pick is locked for ' + sideName(slot.innings) + '.' :
    'How many runs in the next over?')
  const poll = $('poll')
  const counts = pick && votes && slotKey(votes) === key ? votes.counts : null
  const total = counts ? Object.values(counts).reduce((a, b) => a + b, 0) : 0
  for (const node of $('picks').children) {
    const bucket = node.dataset.bucket
    node.disabled = !state.online || saving || closed || !!pick
    node.classList.toggle('chosen', bucket === pick?.bucket)
    pressed(node, bucket === pick?.bucket)
    const children = [formatBucket(bucket)]
    if (total > 0) children.push(el('small', percent(counts[bucket], total) + '%'))
    node.replaceChildren(...children)
  }
  poll.hidden = !total
  if (total) poll.replaceChildren(icon('check'), 'Fan split · ' + count(total, 'pick'))
}

for (const btn of $('picks').children) {
  btn.onclick = async () => {
    if (!fan()) return signIn(() => {
      $('prediction').scrollIntoView({block:'center'})
      toast('Choose a bucket to lock your pick.')
    })
    if (saving) return
    const slot = nextSlot(state.match.latest)
    const me = fan()
    saving = true
    drawPicks()
    put('notice', 'Saving pick…')
    try {
      const pick = await api('predictions', {...slot, bucket:btn.dataset.bucket}, true)
      if (fan() !== me) return
      myVersion++
      predictions = [{...pick, points:null}, ...predictions.filter(p => slotKey(p) !== slotKey(pick))]
      put('notice', '')
      toast('Locked in ' + formatBucket(pick.bucket) + ' for over ' + pick.over)
      refreshPicks()
    } catch (e) {
      put('notice', e.message)
      refreshPicks()
    } finally {
      saving = false
      drawPicks()
    }
  }
}

$('rules').onclick = () => show('rules', 'How to play',
  el('p', 'Choose one runs range for the next over. Your choice is final. The first delivery, even a wide, closes that over.'),
  el('p', 'Earn 10 points for the right range, 3 for the neighbouring range and 0 otherwise. Wides count towards the total.'),
  el('p', 'An unfinished final over still scores. If the innings ends before your over begins, the pick is cancelled. Ties favour more exact picks.'))

for (const link of document.querySelectorAll('nav a')) {
  link.onclick = event => {
    for (const item of document.querySelectorAll('nav a')) item.removeAttribute('aria-current')
    link.setAttribute('aria-current', 'page')
    if (link.hash === '#ranks' || link.hash === '#mine') {
      event.preventDefault()
      if (link.hash === '#ranks') leaderboard()
      else myPicks()
    }
  }
}

const clock = new Intl.DateTimeFormat([], {hour:'2-digit', minute:'2-digit'})
const messages = new Map()
const log = $('messages')
function messageNode(message) {
  const head = el('div')
  head.append(el('b', message.name), el('small', clock.format(message.ts)), el('p', message.text))
  return group('message', avatar(message), head)
}
function showMessages() {
  const ordered = [...messages.values()].sort((a, b) => a.id - b.id)
  for (const m of ordered.splice(0, Math.max(0, ordered.length - 50))) messages.delete(m.id)
  const blank = group('empty', icon('chat'), 'Be the first to cheer for your team.')
  log.replaceChildren(...(ordered.length ? ordered.map(messageNode) : [blank]))
  log.scrollTop = log.scrollHeight
}
export function chatEvent(event) {
  if (messages.has(event.id)) return
  const scroll = log.scrollHeight - log.scrollTop - log.clientHeight < 42 || event.uid === fan()?.id
  if (!messages.size) log.replaceChildren()
  messages.set(event.id, event)
  log.append(messageNode(event))
  if (messages.size > 50) {
    log.firstChild.remove()
    messages.delete(Math.min(...messages.keys()))
  }
  if (scroll) log.scrollTop = log.scrollHeight
}

const input = $('chat').querySelector('input')
for (const emoji of $('emoji').children) {
  emoji.onclick = () => {
    if (input.value.length + emoji.textContent.length <= input.maxLength) {
      input.setRangeText(emoji.textContent, input.selectionStart, input.selectionEnd, 'end')
      input.focus()
    }
  }
}
$('chat').onsubmit = async event => {
  event.preventDefault()
  if (!fan()) return signIn(() => input.focus())
  const text = input.value
  const send = $('chat').querySelector('button')
  if (!text.trim() || send.disabled) return
  send.disabled = true
  put('warning', '')
  try {
    chatEvent(await api('chat', {text}, true))
    if (text === input.value) input.value = ''
  } catch (e) {
    put('warning', e.message)
  } finally {
    send.disabled = !state.online
  }
}

export function settle(b, nextGame) {
  if (nextGame) {
    rankings = []
    drawLeaders()
    refreshLeaders()
  }
  if (b.done || !b.started) {
    const mine = predictions.find(p => slotKey(p) === slotKey(b))
    if (mine) {
      const idx = ['0-5','6-10','11+'].indexOf(mine.bucket)
      const actual = b.overRuns <= 5 ? 0 : b.overRuns <= 10 ? 1 : 2
      toast('Over ' + b.over + ' · ' + count(b.overRuns, 'run') + ' · +' + [10,3,0][Math.abs(actual - idx)] + ' pts')
    }
    if (mine || b.done) refreshPicks()
    if (dialog === 'ranks') refreshLeaders()
  }
}

let chatRequest = 0
export function loadFans(reset) {
  if (reset) {
    messages.clear()
    rankings = []
    predictions = []
    votes = null
    showMessages()
    drawLeaders()
  }
  const version = ++chatRequest
  api('chat').then(data => {
    if (version !== chatRequest) return
    for (const m of data.messages) messages.set(m.id, m)
    showMessages()
  }).catch(() => {
    if (!messages.size) log.replaceChildren(empty('Chat unavailable. Reconnect to retry.'))
  })
  if (state.match.epoch !== 'legacy') api('poll').then(onPoll).catch(() => {})
  refreshPicks()
  refreshLeaders()
}
account()
