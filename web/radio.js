import { $, put, read, save, label, pressed } from './ui.js'
import { indexCalls, describe } from './commentary.js'

const locales = { en:'en-IN', ta:'ta-IN', hi:'hi-IN' }
const languageNames = { en:'English', ta:'Tamil', hi:'Hindi' }
const stored = read('krik-language')
let lang = Object.hasOwn(locales, stored) ? stored : 'en'
// Classic play-by-play is the clearest first experience. Comedy stays available.
let comedy = read('krik-comedy') === true
let match, lastSeq, context = new Map()
let listening = false, suspended = false, active, pending, timeout
let controller, media, mediaUrl, audioContext
const synth = window.speechSynthesis
const listen = $('listen')
const synthesisAvailable = !!synth && 'SpeechSynthesisUtterance' in window

const voiceConfig = fetch('/api/tts', {cache:'no-store'})
  .then(response => response.ok ? response.json() : {})
  .catch(() => ({}))

export function lineFor(b, funny = comedy) {
  return describe(b, lang, funny, context.get(b.seq))
}

export function drawRadio(data) {
  if (data !== match || data.latest.seq !== lastSeq) {
    context = indexCalls(data)
    lastSeq = data.latest.seq
  }
  match = data
  const line = lineFor(match.latest)
  $('radio-caption').lang = lang
  put('radio-call', line.heading)
  put('punchline', line.text)
}

function controls() {
  for (const btn of $('languages').children) pressed(btn, btn.dataset.lang === lang)
  pressed($('comedy'), comedy)
  pressed(listen, listening)
  label(listen, (listening ? 'Mute' : 'Listen to') + ' live commentary in ' + languageNames[lang])
  put('listen-text', listening ? 'Mute' : 'Listen')
}

export function chooseVoice(voices, language) {
  const tag = voice => voice.lang.replaceAll('_', '-').toLowerCase()
  const exact = code => voices.find(v => tag(v) === locales[code].toLowerCase())
  const related = code => voices.find(v => tag(v).split('-')[0] === code)
  const native = exact(language) || related(language)
  if (native) return {voice:native, phonetic:false}
  if (language === 'hi') {
    const voice = exact('en') || related('en')
    return {voice, phonetic:!!voice}
  }
  return {voice:null, phonetic:false}
}

function unlockAudio() {
  const Context = window.AudioContext || window.webkitAudioContext
  if (!Context) return
  try {
    audioContext ??= new Context()
    audioContext.resume().catch(() => {})
  } catch { /* Device speech remains available when Web Audio is blocked. */ }
}

function clearMedia() {
  if (!media) return
  const playing = media
  media = null
  playing.onended = null
  playing.onerror = null
  if (playing.pause) {
    playing.pause()
    playing.removeAttribute('src')
    playing.load()
  } else {
    try { playing.stop() } catch { /* It may have ended already. */ }
    playing.disconnect()
  }
  if (mediaUrl) URL.revokeObjectURL(mediaUrl)
  mediaUrl = null
}

export function resetAudio() {
  clearTimeout(timeout)
  controller?.abort()
  controller = null
  active = pending = null
  clearMedia()
  synth?.cancel()
  put('voice-note', '')
}

function finish(token, message = '') {
  if (active !== token) return
  clearTimeout(timeout)
  controller = null
  clearMedia()
  active = null
  put('voice-note', message)
  const next = pending
  pending = null
  if (next) speak(next.ball, performance.now() - next.received)
}

function stop(message = '') {
  listening = false
  resetAudio()
  controls()
  put('voice-note', message)
}

export function suspendRadio(value) {
  suspended = value
  if (value) resetAudio()
}

function playDeviceVoice(token, line) {
  const {voice, phonetic} = synthesisAvailable
    ? chooseVoice(synth.getVoices(), lang)
    : {voice:null, phonetic:false}
  if (!voice) {
    finish(token, languageNames[lang] + ' voice is not available on this device. Text commentary is still live.')
    return
  }
  put('voice-note', phonetic ? 'Hindi read phonetically with an English voice.'
    : lang === 'ta' ? 'Using the device Tamil voice.' : '')
  const utterance = new SpeechSynthesisUtterance(phonetic ? line.phonetic : line.spoken)
  utterance.voice = voice
  utterance.lang = voice.lang
  utterance.pitch = ['4', '6', 'W'].includes(line.rawResult) ? 1.06 : 1
  utterance.rate = 1
  utterance.onend = () => finish(token)
  utterance.onerror = () => finish(token, 'Voice unavailable. Check your browser speech settings.')
  timeout = setTimeout(() => stop('Speech stalled. Tap Listen to try again.'), 18000)
  try { synth.speak(utterance) }
  catch { finish(token, 'Speech unavailable. Text commentary is still live.') }
}

async function playTamilModel(token, line) {
  controller = new AbortController()
  try {
    const response = await fetch('/api/tts', {
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({text:line.spoken}),
      signal:controller.signal
    })
    if (!response.ok) throw new Error('Tamil voice request failed')
    const blob = await response.blob()
    if (active !== token) return
    put('voice-note', 'Tamil voice by Sarvam Bulbul.')
    timeout = setTimeout(() => stop('Speech stalled. Tap Listen to try again.'), 18000)
    if (audioContext) {
      await audioContext.resume()
      const samples = await blob.arrayBuffer()
      const buffer = await audioContext.decodeAudioData(samples)
      if (active !== token) return
      media = audioContext.createBufferSource()
      media.buffer = buffer
      media.connect(audioContext.destination)
      media.onended = () => finish(token)
      media.start()
    } else {
      mediaUrl = URL.createObjectURL(blob)
      media = new Audio(mediaUrl)
      media.onended = () => finish(token)
      media.onerror = () => finish(token, 'Tamil audio could not be played. Text commentary is still live.')
      await media.play()
    }
  } catch (error) {
    if (active !== token || error.name === 'AbortError') return
    controller = null
    if (synthesisAvailable && chooseVoice(synth.getVoices(), 'ta').voice) {
      put('voice-note', 'Sarvam is unavailable. Using the device Tamil voice.')
      playDeviceVoice(token, line)
    } else {
      finish(token, 'Tamil speech is unavailable right now. Text commentary is still live.')
    }
  }
}

export async function speak(b, delay = 0) {
  if (!listening || !b || suspended) return
  // Keep the newest delivery while an earlier line is being generated or played.
  if (active) {
    pending = {ball:b, received:performance.now()}
    return
  }
  const token = {}
  active = token
  const excited = ['4', '6', 'W'].includes(b.result)
  const brief = delay > 1000 && !excited && !b.done
  const line = {...lineFor(b, comedy && !brief), rawResult:b.result}
  timeout = setTimeout(() => stop('Speech stalled. Tap Listen to try again.'), 18000)
  const settings = await voiceConfig
  if (active !== token) return
  if (lang === 'ta' && settings.tamil) {
    await playTamilModel(token, line)
    return
  }
  playDeviceVoice(token, line)
}

function switchStation() {
  resetAudio()
  if (listening && lang === 'ta') unlockAudio()
  save('krik-language', lang)
  save('krik-comedy', comedy)
  controls()
  window.dispatchEvent(new Event('commentarychange'))
  speak(match?.latest)
}

for (const btn of $('languages').children) {
  btn.onclick = () => {
    if (lang === btn.dataset.lang) return
    lang = btn.dataset.lang
    switchStation()
  }
}
$('comedy').onclick = () => {
  comedy = !comedy
  switchStation()
}

listen.hidden = !synthesisAvailable
voiceConfig.then(settings => {
  if (settings.tamil) listen.hidden = false
  if (listening && lang === 'ta' && match?.latest && !active) speak(match.latest)
})
if (synthesisAvailable) {
  synth.getVoices()
}
listen.onclick = () => {
  if (listening) return stop()
  listening = true
  if (lang === 'ta') unlockAudio()
  controls()
  speak(match?.latest)
}
window.addEventListener('pagehide', () => stop())
controls()
