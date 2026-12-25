import { $, put, button, count, el, icon, pressed, toast } from './ui.js'
import { show, state } from './client.js'
import { renderMatch } from './match.js'
import { resetAudio, speak } from './radio.js'

let seconds = 0
let delayed = null
let timer
const queue = []

// The live match remains the only cursor for persistence, picks and reconnects.
// A slower viewer has a separate scoreboard plus the not-yet-shown deliveries.
export const watching = () => delayed ?? state.match

export function appendBall(match, b) {
  if (match.latest.game !== b.game) match.feed = []
  if (b.done) match.completed.unshift(b)
  match.completed = match.completed.filter(end => end.game >= b.game - 1)
  match.latest = b
  const {seq, innings, runs, wickets, overs, result, commentary, bowler, batter, over, legal} = b
  match.feed.push({seq, innings, runs, wickets, overs, result, commentary, bowler, batter, over, legal})
}

export function refine(event) {
  function edit(item) {
    if (item?.seq !== event.seq) return
    if (event.type === 'commentary') item.commentary = event.text
    else item.summary = event.summary
  }
  for (const match of [state.match, delayed]) {
    if (!match) continue
    edit(match.latest)
    match.completed.forEach(edit)
    edit(match.feed.find(b => b.seq === event.seq))
  }
  edit(queue.find(b => b.seq === event.seq))
}

function reportLag() {
  put('lag', seconds + 's per ball · ' + count(queue.length, 'ball') + ' behind')
}

function next() {
  if (!delayed) return
  if (queue.length) {
    const ball = queue.shift()
    appendBall(delayed, ball)
    renderMatch(delayed)
    speak(ball)
    reportLag()
  }
  timer = setTimeout(next, seconds * 1000)
}

function selectSpeed(value) {
  if (value === seconds) return
  clearTimeout(timer)
  seconds = value
  $('delay').hidden = !value
  $('live-slot').hidden = !value
  $('status').classList.toggle('delayed', !!value)
  $('mini').classList.toggle('delayed', !!value)
  put('pace-label', value ? value + 's' : 'Pace')
  if (state.online) put('status', value ? 'Delayed' : 'Live')
  if (value) {
    delayed ??= structuredClone(state.match)
    reportLag()
    timer = setTimeout(next, seconds * 1000)
  } else {
    delayed = null
    queue.length = 0
    resetAudio()
    renderMatch(state.match)
  }
}

export function live() {
  selectSpeed(0)
}

export function play(b) {
  if (!delayed) return speak(b)
  queue.push(b)
  reportLag()
  if (queue.length > 256) {
    live()
    toast('Back to live after a long delay. Earlier balls are in Commentary.')
  }
}

$('jump-live').onclick = () => {
  live()
  $('pace').focus({preventScroll:true})
}
$('pace').onclick = () => {
  const choices = [
    [0, 'Live', 'Follow every ball as it arrives'],
    [5, 'Relaxed', '5 seconds per ball'],
    [8, 'Slow', '8 seconds per ball']
  ].map(([value, title, description]) => {
    const option = button('', () => {
      $('modal').close()
      if (state.online) selectSpeed(value)
    }, 'speed-option')
    option.dataset.seconds = value
    pressed(option, value === seconds)
    const text = el('span')
    text.append(el('b', title), el('small', description))
    option.append(icon(value ? 'speed' : 'live'), text)
    if (value === seconds) option.append(icon('check'))
    return option
  })
  show('pace', 'Playback speed', ...choices, el('p',
    'Slower playback delays your score and commentary. Predictions, chat and Ask stay live. Tap Go live or reconnect to catch up.'))
}
