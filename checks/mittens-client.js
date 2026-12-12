// Include in the local game bundle. Supply the key from private local settings.
const TattooCamera = (() => {
  const base = 'http://127.0.0.1:18766/v1/'
  const hex = bytes => Array.from(bytes, n => n.toString(16).padStart(2,'0')).join('')
  const options = signal => ({signal, credentials:'omit', cache:'no-store', redirect:'error'})
  async function available(signal = AbortSignal.timeout(1200)) {
    try {
      const response = await fetch(base+'status', options(signal))
      return response.ok && await response.text() === 'ChessKingTattoo/1'
    } catch { return false }
  }
  async function connect(secret) {
    if (!/^[0-9a-f]{64}$/.test(secret)) throw Error('Pair ChessKingTattoo first')
    const raw = Uint8Array.from(secret.match(/../g), b => parseInt(b,16))
    const key = await crypto.subtle.importKey('raw',raw,{name:'HMAC',hash:'SHA-256'},false,['sign'])
    return async function frame(signal) {
      const tag = Date.now()+':'+hex(crypto.getRandomValues(new Uint8Array(16)))
      const bytes = new TextEncoder().encode('/v1/frame:'+tag)
      const signature = await crypto.subtle.sign('HMAC',key,bytes)
      const response = await fetch(base+'frame',{...options(signal),
        headers:{'X-Mittens':tag+':'+hex(new Uint8Array(signature))}})
      if (response.status === 204) return null
      if (response.status === 403) throw Error('Pair ChessKingTattoo again')
      if (response.status !== 200 || response.headers.get('Content-Type') !== 'image/jpeg')
        throw Error('Camera unavailable')
      return createImageBitmap(await response.blob())
    }
  }
  return {available,connect}
})()
