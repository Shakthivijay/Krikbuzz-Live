import { $, put, read, save, toast } from './ui.js'

export const state = {
  session: read('krik-session', sessionStorage),
  match: read('krik-demo-v3'),
  online: false
}
export const fan = () => state.session?.user

export function session(data) {
  state.session = data
  save('krik-session', data, sessionStorage)
  window.dispatchEvent(new Event('sessionchange'))
}

export async function api(path, data, authenticated = false) {
  const headers = {}
  const token = state.session?.token
  if (authenticated && token) headers.Authorization = 'Bearer ' + token
  if (data) headers['Content-Type'] = 'application/json'
  const url = path.startsWith('/') ? path : '/api/matches/demo/' + path
  let response, body
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 12000)
  try {
    response = await fetch(url, {
      method:data ? 'POST' : 'GET', headers,
      body:data ? JSON.stringify(data) : undefined, signal:controller.signal
    })
    body = await response.json()
  } catch {
    throw Error('Could not reach the match. Please try again.')
  } finally {
    clearTimeout(timer)
  }
  if (!response.ok) {
    if (response.status === 401 && authenticated && token && token === state.session?.token) {
      session(null)
      $('modal').close()
      toast('Session expired. Please sign in again.')
    }
    const error = Error(body.error || 'Request failed')
    error.status = response.status
    throw error
  }
  return body
}

export let dialog
export function show(id, title, ...nodes) {
  dialog = id
  put('modal-heading', title)
  $('auth').hidden = id !== 'auth'
  $('details').replaceChildren(...nodes)
  if (!$('modal').open) $('modal').showModal()
  $('modal').scrollTop = 0
}

$('modal').onclose = () => {
  dialog = null
  $('auth').reset()
  for (const link of document.querySelectorAll('nav a')) {
    if (link.hash === '#live') link.setAttribute('aria-current', 'page')
    else link.removeAttribute('aria-current')
  }
}
$('close').onclick = () => $('modal').close()
$('modal').onclick = e => {
  if (e.target === $('modal')) {
    const r = $('modal').getBoundingClientRect()
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) $('modal').close()
  }
}
