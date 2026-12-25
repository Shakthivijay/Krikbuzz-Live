import { $, put, save, read, el, button, pressed, icon, label, toast } from './ui.js'
import { api, fan, state, show } from './client.js'
import { signIn } from './fans.js'
import { suspendRadio } from './radio.js'
import { watching } from './playback.js'

function theme(value) {
  document.documentElement.dataset.theme = value
  const light = value === 'light'
  label($('theme'), 'Switch to ' + (light ? 'dark' : 'light') + ' mode')
  $('theme').replaceChildren(icon(light ? 'moon' : 'sun'))
  document.querySelector('meta[name="theme-color"]').content = light ? '#f2f3f7' : '#08090c'
}
theme(read('krik-theme') || 'dark')
$('theme').onclick = () => {
  const value = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'
  save('krik-theme', value)
  theme(value)
}

$('share').onclick = async () => {
  const match = watching()
  const b = match?.latest
  if (!b) return
  const url = location.origin + '/'
  const prefix = match === state.match ? '' : 'Delayed score · '
  const text = prefix + b.team + ' ' + b.runs + '/' + b.wickets + ' (' + b.overs + ' ov) · Krikbuzz Live'
  try {
    if (navigator.share) return await navigator.share({title:'Krikbuzz Live', text, url})
    await navigator.clipboard.writeText(text + ' ' + url)
    toast('Score and match link copied')
  } catch (e) {
    if (e.name !== 'AbortError') show('share', 'Share match', el('p', text), el('p', url))
  }
}

const question = $('ask').querySelector('input')
let query = 0
function answer(prompt, content) {
  $('response').hidden = false
  put('asked', prompt)
  put('answer', content)
  put('source', '')
}
$('clear-answer').onclick = () => {
  query++
  $('response').hidden = true
  question.focus()
}
for (const node of $('quick').children) {
  node.onclick = () => {
    question.value = node.dataset.q
    $('ask').requestSubmit()
  }
}
$('ask').onsubmit = async e => {
  e.preventDefault()
  const prompt = question.value.trim()
  if (!prompt) return
  const request = ++query
  answer(prompt, 'Checking the scorecard…')
  question.value = ''
  try {
    const result = await api('ask', {question:prompt})
    if (request !== query) return
    answer(prompt, result.answer)
    if (result.seq) put('source', result.team + ' · ' + result.overs + ' overs · Ball #' + result.seq)
  } catch (e) {
    if (request === query) answer(prompt, e.message)
  }
}

const Speech = window.SpeechRecognition || window.webkitSpeechRecognition
let mic
if (Speech) {
  $('voice').hidden = false
  $('voice').onclick = () => {
    if (mic) return mic.stop()
    const failed = () => answer('Voice input', 'Microphone unavailable. Try typing your question.')
    try {
      mic = new Speech()
      mic.lang = 'en-IN'
      mic.onresult = e => {
        question.value = e.results[0][0].transcript
        $('ask').requestSubmit()
      }
      mic.onend = () => {
        mic = null
        suspendRadio(false)
        $('voice').classList.remove('listening')
        label($('voice'), 'Ask by voice')
      }
      mic.onerror = failed
      suspendRadio(true)
      mic.start()
      $('voice').classList.add('listening')
      label($('voice'), 'Stop listening')
    } catch {
      mic = null
      suspendRadio(false)
      failed()
    }
  }
}

let installPrompt
window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault()
  installPrompt = e
  $('install').hidden = false
})
$('install').onclick = async () => {
  $('install').hidden = true
  if (installPrompt) await installPrompt.prompt()
  installPrompt = null
}

const alerts = $('alerts')
let registration
function alertStatus(active) {
  pressed(alerts, active)
  alerts.classList.toggle('enabled', active)
  label(alerts, active ? 'Manage wicket alerts' : 'Get wicket alerts')
}

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').then(() => navigator.serviceWorker.ready).then(async reg => {
    registration = reg
    alertStatus(!!(await reg.pushManager?.getSubscription()))
  }).catch(() => { alerts.title = 'Push notifications unavailable' })
}

async function configureAlerts() {
  if (!registration?.pushManager || !window.Notification) {
    return show('alerts','Wicket alerts', el('p', 'Use a browser with Web Push on HTTPS or localhost. On iPhone, first add this app to the Home Screen.'))
  }
  if (!fan()) return signIn(configureAlerts)
  const sub = await registration.pushManager.getSubscription()
  const note = el('p', sub ?
    'Alerts are on for this device. They continue after sign-out until you turn them off.' :
    'Get a notification for each wicket, even with the app closed. Alerts stay on for this browser until you switch them off.')
  const error = el('p', '', 'error')
  const toggle = button(sub ? 'Turn off alerts' : 'Enable alerts', async () => {
    toggle.disabled = true
    try {
      if (sub) {
        await api('push', {unsubscribe:sub.endpoint}, true)
        await sub.unsubscribe()
      } else {
        if (await Notification.requestPermission() !== 'granted') {
          throw Error('Allow notifications in browser settings to receive alerts.')
        }
        const { publicKey } = await api('push', null, true)
        const raw = atob(publicKey.replace(/-/g, '+').replace(/_/g, '/'))
        const subscription = await registration.pushManager.subscribe({
          userVisibleOnly:true, applicationServerKey:Uint8Array.from(raw, c => c.charCodeAt(0))
        })
        try { await api('push', {subscription:subscription.toJSON()}, true) }
        catch (e) { await subscription.unsubscribe(); throw e }
      }
      alertStatus(!sub)
      $('modal').close()
      toast(sub ? 'Wicket alerts off' : 'Wicket alerts enabled')
    } catch (e) {
      error.textContent = e.message
      toggle.disabled = false
    }
  }, 'primary')
  show('alerts', 'Wicket alerts', note, error, toggle)
}
alerts.onclick = () => configureAlerts().catch(() => toast('Could not read notification settings.'))
