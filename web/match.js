import {
  $, put, group, el, icon, button, label, pressed, chip, score, overs, count,
  empty, innings, sideName, percent
} from './ui.js'
import { drawRadio, lineFor } from './radio.js'

let panel = 'feed'
let cardSide, pausedAt, selectedOver, analysisSide
let limit = 12
let view
const events = {W:'Wicket', 4:'Four', 6:'Six'}

new IntersectionObserver(([entry]) => {
  $('mini').hidden = entry.boundingClientRect.bottom > 0 || !view
}, {threshold:0}).observe($('scoreboard'))

function celebrate(b) {
  const text = events[b.result]
  const node = $('moment')
  // Commentary and language changes can redraw the same ball many times.
  // Only an actual delivery change should replay the entrance animation.
  if (node.dataset.seq === String(b.seq)) return
  node.dataset.seq = b.seq
  node.hidden = !text
  node.dataset.event = text?.toLowerCase() || ''
  if (!text) return node.replaceChildren()
  const [runs, balls] = b.bat[b.batter]
  const detail = b.batter + (b.result === 'W' ? ' out' : '') + ' · ' + runs + ' (' + balls + ')'
  node.replaceChildren(
    group('event-art'),
    group('event-title', el('span', text + '!'), el('small', detail)))
}

function hero(b) {
  celebrate(b)
  put('innings', innings(b.innings))
  for (const [id, i] of [['team', b.innings], ['rival', 3 - b.innings]]) {
    const name = sideName(i)
    const logo = $(id).querySelector('img')
    if ($(id).lastElementChild.textContent !== name) {
      logo.src = '/' + name.toLowerCase() + '.svg'
      $(id).lastElementChild.textContent = name
    }
  }
  put('score', score(b))
  put('mini-score', b.team + ' ' + score(b) + ' (' + b.overs + ')')
  put('mini-over', b.done ? 'Innings over' : b.target ? b.need + ' off ' + b.remaining : 'CRR ' + b.rate.toFixed(2))
  put('overs', b.overs + ' ov')
  put('rate', b.rate.toFixed(2))
  $('rrwrap').hidden = b.requiredRate == null
  put('rr', b.requiredRate?.toFixed(2) ?? '–')
  put('targetlabel', b.target ? 'Target' : b.done ? 'Set to win' : 'Projected')
  put('target', b.target ?? (b.done ? b.runs + 1 : b.legal ? Math.round(b.runs * 120 / b.legal) : '–'))
  const phase = b.legal < 36 ? 'Powerplay' : b.legal < 90 ? 'Middle overs' : 'Death overs'
  const [runs, balls] = b.partnership
  put('situation', b.resultText || (b.done ? 'Mumbai need ' + (b.runs + 1) + ' to win'
    : b.target ? b.team + ' need ' + count(b.need, 'run') + ' from ' + count(b.remaining, 'ball')
    : phase + '  ·  Partnership ' + runs + ' (' + balls + ')'))
  put('over-label', 'Over ' + b.over)
  put('total', count(b.overRuns, 'run'))
  const remaining = b.done ? 0 : Math.max(0, 6 - b.recent.filter(r => r !== 'Wd').length)
  $('recent').replaceChildren(...[...b.recent, ...Array(remaining).fill('')].map(chip))
  $('recent').setAttribute('aria-label', 'Over ' + b.over + ', ' + b.recent.join(', '))
  put('game', 'Match #' + b.game)
}

function onField(b) {
  const field = $('onfield')
  if (b.done) {
    field.replaceChildren(group('player', icon('trophy'), el('b', b.resultText || 'Innings complete')))
    return
  }
  const batters = b.crease.map((name, i) => {
    const [runs, balls] = b.bat[name]
    const player = el('b', name)
    if (!i) {
      player.append(el('em', '*'))
      player.title = 'On strike'
    }
    return group('player', icon('bat'), player, runs + ' (' + balls + ')')
  })
  const [balls, runs, wickets] = b.bowl[b.nextBowler] || [0, 0, 0]
  field.replaceChildren(...batters, group('player', icon('ball'), el('b', b.nextBowler),
    wickets + '/' + runs + ' (' + overs(balls) + ')'))
}

export function delivery(b) {
  const {matchup, result, text, lang} = lineFor(b)
  const headline = el('b', matchup)
  headline.append(el('span', '  ·  ' + result, 'call r' + b.result))
  const line = text.replace(matchup + '. ', '').replace(' ' + matchup + '.', '')
  const clean = line.startsWith(result + ' ') ? line.slice(result.length + 1) : line
  const copy = group('copy', headline, el('p', clean))
  copy.lang = lang
  const position = el('small', b.overs || overs(b.legal))
  position.title = innings(b.innings) + ' · Ball #' + b.seq
  return group('delivery', position, chip(b.result), copy, el('strong', score(b)))
}

function renderFeed() {
  const { latest: b, feed } = view
  onField(b)
  const filter = $('filter').value
  const display = feed.filter(event => (!pausedAt || event.seq <= pausedAt) &&
    (filter === 'all' || (filter === 'big' ? ['4','6'].includes(event.result) : event.result === 'W')))
  if (pausedAt) {
    const extra = b.seq - pausedAt
    $('pause').replaceChildren(icon('play'), extra ? extra + ' new' : 'Resume')
  }
  const nodes = []
  let side = b.innings
  for (const event of display.slice(-limit).reverse()) {
    if (event.innings !== side) {
      side = event.innings
      nodes.push(el('h3', sideName(side) + ' · ' + innings(side), 'separator'))
    }
    nodes.push(delivery(event))
  }
  $('deliveries').replaceChildren(...(nodes.length ? nodes :
    [empty(filter === 'big' ? 'No boundaries yet.' : filter === 'wicket' ? 'No wickets yet.' : 'Waiting for the first ball…')]))
  $('more').hidden = display.length <= limit
}

function table(title, headings, rows) {
  const node = el('table')
  node.setAttribute('aria-label', title)
  const header = node.createTHead().insertRow()
  for (const heading of headings) {
    const th = el('th', heading)
    th.scope = 'col'
    header.append(th)
  }
  const body = node.createTBody()
  for (const row of rows) {
    const tr = body.insertRow()
    for (const value of row) tr.insertCell().append(value)
  }
  return node
}

function stats(...items) {
  return group('statline', ...items.map(([title, value]) => {
    const node = el('span', title)
    node.append(el('b', value))
    return node
  }))
}

function summary(b) {
  const list = el('ul')
  for (const line of b.summary || [b.team + ' ' + score(b) + ' in ' + b.overs + ' overs.']) {
    list.append(el('li', line))
  }
  return group('summary', el('b', 'Match #' + b.game + ' · ' + b.team + ' · ' + innings(b.innings)), list)
}

function card(i) {
  const { latest, completed } = view
  return i === latest.innings ? latest : completed.find(b => b.game === latest.game && b.innings === i)
}

function renderCard() {
  const side = cardSide ?? view.latest.innings
  for (const option of $('sides').children) pressed(option, +option.dataset.side === side)
  const b = card(side)
  if (!b) {
    $('stats').replaceChildren(empty(sideName(side) + ' have yet to bat.'))
    return
  }
  const batting = Object.entries(b.bat).map(([name, [r, n, fours, sixes]]) => {
    const out = b.fall.some(w => w[2] === name)
    const batter = el('span', name + (b.crease[0] === name ? '*' : ''))
    batter.append(el('small', out ? 'out' : 'not out', out ? '' : 'in'))
    return [batter, el('b', r), n, fours, sixes, n ? (100 * r / n).toFixed(1) : '–']
  })
  const bowling = Object.entries(b.bowl).map(([name, [n, r, w, dots]]) =>
    [name, overs(n), r, el('b', w), dots, n ? (6 * r / n).toFixed(2) : '–'])
  $('stats').replaceChildren(
    stats(['Total', score(b)], ['Overs', b.overs], ['Run rate', b.rate.toFixed(2)]),
    table('Batting', ['Batter', 'R', 'B', '4s', '6s', 'SR'], batting),
    stats(['Extras', count(b.extras, 'wide')], ['Partnership', b.partnership.join(' off ')]),
    el('h3', sideName(3 - side) + ' bowling'),
    table('Bowling', ['Bowler', 'O', 'R', 'W', 'Dots', 'Econ'], bowling),
    el('h3', 'Fall of wickets'),
    el('p', b.fall.map(([runs, over, name], index) =>
      (index + 1) + '–' + runs + ' (' + name + ', ' + over + ')').join('  ·  ') || 'No wickets lost.'))
  if (b.done) $('stats').append(summary(b))
}

// Compare both teams at the same number of legal balls, including partial overs.
function comparison() {
  const ns = 'http://www.w3.org/2000/svg'
  function shape(tag, attrs) {
    const node = document.createElementNS(ns, tag)
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value)
    return node
  }
  const svg = shape('svg', {viewBox:'0 0 500 172', role:'img', 'aria-label':'Cumulative runs by over'})
  const max = Math.max(20, Math.ceil(Math.max(card(1).runs, card(2).runs) / 20) * 20)
  const y = runs => 145 - (runs * 134 / max)
  for (let i = 0; i <= 4; i++) {
    const runs = i * max / 4
    svg.append(shape('line', {x1:38, x2:486, y1:y(runs), y2:y(runs), stroke:'var(--border)'}))
    for (const [value, x, top] of [[runs, 0, y(runs) + 4], [5 * i, 34 + i * 112, 166]]) {
      const text = shape('text', {x, y:top, fill:'var(--muted)', 'font-size':13})
      text.textContent = value
      svg.append(text)
    }
  }
  for (const i of [1, 2]) {
    const b = card(i)
    let sum = 0
    const points = b.overTotals.map((runs, idx) => {
      sum += runs
      return [38 + 448 * Math.min((idx + 1) * 6, b.legal) / 120, y(sum)]
    })
    const color = i === 1 ? 'var(--orange)' : 'var(--lilac)'
    svg.append(shape('polyline', {points:'38,145 ' + points.join(' '), stroke:color,
      'stroke-width':3, fill:'none', 'stroke-linejoin':'round'}))
    const [cx, cy] = points.at(-1)
    svg.append(shape('circle', {cx, cy, r:4, fill:color}))
  }
  return group('comparison', el('h3', 'Run chase'),
    stats(['Chennai', score(card(1))], ['Mumbai', score(card(2))]), svg)
}

function renderAnalysis() {
  const container = $('analysis')
  const restore = container.contains(document.activeElement) ? document.activeElement.dataset.over : null
  const b = card(analysisSide) || view.latest
  const chart = group('chart')
  const max = Math.max(...b.overTotals, 6)
  const selected = selectedOver ?? b.over
  const values = Object.values(b.bat)
  const fours = values.reduce((n, stats) => n + stats[2], 0)
  const sixes = values.reduce((n, stats) => n + stats[3], 0)
  const dots = Object.values(b.bowl).reduce((n, stats) => n + stats[3], 0)
  const row = group('between', el('h3', 'Runs per over'))
  if (card(1) && card(2)) {
    const sides = group('subtabs row')
    for (const i of [1, 2]) {
      const choice = button(sideName(i), () => {
        analysisSide = i
        selectedOver = null
        renderAnalysis()
        container.querySelector('[data-over="side' + i + '"]').focus()
      })
      choice.dataset.over = 'side' + i
      pressed(choice, b.innings === i)
      sides.append(choice)
    }
    row.append(sides)
  }
  for (let i = 1; i <= 20; i++) {
    const runs = b.overTotals[i - 1]
    const col = button('', () => {
      analysisSide = b.innings
      selectedOver = i === b.over ? null : i
      renderAnalysis()
    }, 'bar-col')
    col.dataset.over = i
    col.disabled = runs == null
    label(col, 'Over ' + i + (runs == null ? ' yet to bowl' : ', ' + count(runs, 'run')))
    pressed(col, i === selected)
    const bar = el('span', '', 'bar-fill')
    bar.style.height = (runs || 0) / max * 70 + '%'
    col.append(el('b', runs ?? ''), bar, String(i))
    chart.append(col)
  }
  const events = view.feed.filter(e => e.innings === b.innings && e.over === selected)
  const detail = group('review', el('b', 'Over ' + selected + '  ·  ' + count(b.overTotals[selected - 1], 'run')),
    group('row', ...events.map(e => chip(e.result))))
  container.replaceChildren(row, chart, detail,
    el('h3', 'Scoring breakdown'),
    stats(['Fours', fours], ['Sixes', sixes], ['Dots', dots], ['Extras', b.extras]),
    el('p', percent(4 * fours + 6 * sixes, b.runs) + '% of runs came from boundaries.'))
  if (card(1) && card(2)) container.append(comparison())
  for (const end of view.completed) container.append(summary(end))
  if (restore) container.querySelector('[data-over="' + restore + '"]')?.focus({preventScroll:true})
}

function drawPanel() {
  if (!view) return
  if (panel === 'feed') renderFeed()
  if (panel === 'card') renderCard()
  if (panel === 'analysis') renderAnalysis()
}

function pause(value) {
  pausedAt = value
  pressed($('pause'), !!value)
  $('pause').replaceChildren(icon('pause'), 'Pause')
  $('pause').title = value ? 'Resume commentary' : 'Pause commentary scrolling'
}
$('pause').onclick = () => {
  if (!view) return
  pause(pausedAt ? null : view.latest.seq)
  renderFeed()
}
$('filter').onchange = () => { limit = 12; drawPanel() }
$('more').onclick = () => {
  limit += 12
  renderFeed()
  $('deliveries').children[limit - 12]?.querySelector('b')?.scrollIntoView({block:'nearest'})
}
for (const tab of document.querySelectorAll('[data-panel]')) {
  tab.onclick = () => {
    panel = tab.dataset.panel
    for (const btn of document.querySelectorAll('[data-panel]')) {
      $(btn.dataset.panel).hidden = btn !== tab
      pressed(btn, btn === tab)
    }
    drawPanel()
  }
}
for (const tab of $('sides').children) {
  tab.onclick = () => { cardSide = +tab.dataset.side; drawPanel() }
}

let tracking
export function renderMatch(match) {
  const b = match.latest
  if (tracking !== b.game) {
    limit = 12
    pause(null)
    cardSide = analysisSide = selectedOver = null
    tracking = b.game
  }
  view = match
  drawRadio(match)
  hero(b)
  drawPanel()
}
