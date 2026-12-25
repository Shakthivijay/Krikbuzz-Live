export const $ = id => document.getElementById(id)
export function put(id, value) {
  const node = $(id)
  if (node.textContent !== String(value)) node.textContent = value
}
export function el(tag, text = '', cls = '') {
  const node = document.createElement(tag)
  node.className = cls
  node.textContent = text
  return node
}
export function group(cls, ...children) {
  const row = el('div', '', cls)
  row.append(...children)
  return row
}
export function button(text, click, cls = '') {
  const node = el('button', text, cls)
  node.type = 'button'
  node.onclick = click
  return node
}
export function icon(name) {
  const ns = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(ns, 'svg')
  const use = document.createElementNS(ns, 'use')
  svg.setAttribute('class', 'icon')
  svg.setAttribute('aria-hidden', 'true')
  use.setAttribute('href', '/icons.svg#' + name)
  svg.append(use)
  return svg
}
export function pressed(node, active) {
  node.setAttribute('aria-pressed', active)
}
export function label(node, text) {
  node.title = text
  node.setAttribute('aria-label', text)
}
export function read(key, storage = localStorage) {
  try { return JSON.parse(storage.getItem(key)) } catch { return null }
}
export function save(key, data, storage = localStorage) {
  try {
    if (data == null) storage.removeItem(key)
    else storage.setItem(key, JSON.stringify(data))
  } catch { /* Private browsing may disable persistence. Keep live updates running. */ }
}
let timeout
export function toast(message) {
  put('toast', message)
  $('toast').hidden = false
  clearTimeout(timeout)
  timeout = setTimeout(() => { $('toast').hidden = true }, 3800)
}
export const empty = text => el('p', text, 'empty')
export function chip(result) {
  const badge = el('span', result, 'chip ' + (result ? 'c' + result : 'pending'))
  badge.title = ({ Wd: 'Wide', W: 'Wicket', 0: 'Dot ball', '': 'Yet to bowl' })[result] ||
    result + (result === '1' ? ' run' : ' runs')
  badge.setAttribute('aria-label', badge.title)
  return badge
}
export const score = b => b.runs + '/' + b.wickets
export const overs = n => Math.floor(n / 6) + '.' + n % 6
export const count = (n, unit) => n + ' ' + unit + (n === 1 ? '' : 's')
export const innings = i => (i === 1 ? '1st' : '2nd') + ' innings'
export const formatBucket = bucket => bucket.replace('-', '–')
export const percent = (n, d) => d ? Math.round(100 * n / d) : 0
export const sideName = i => ['Chennai', 'Mumbai'][i - 1]
export const slotKey = ({ game, innings, over }) => [game, innings, over].join('-')
export function nextSlot(b) {
  return b.done ? { game: b.game + Number(b.innings === 2), innings: 3 - b.innings, over: 1 }
    : { game: b.game, innings: b.innings, over: b.over + 1 }
}
