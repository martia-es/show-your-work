// Single page: links and forms are fetched and only the body is swapped. Without this script the pages still work.
(() => {
  let latest = 0 // only the newest request may paint the page
  let sending = false

  async function show(url, options, push) {
    const mine = ++latest
    const response = await fetch(url, options)
    if (!(response.headers.get('Content-Type') || '').includes('text/html')) return location.assign(url)
    const next = new DOMParser().parseFromString(await response.text(), 'text/html')
    if (mine !== latest) return
    const to = new URL(response.url).pathname + new URL(response.url).search
    if (push && to !== location.pathname + location.search) history.pushState(null, '', to)
    document.title = next.title
    document.body.replaceWith(next.body)
    if (push) scrollTo(0, 0)
    document.querySelector('[autofocus]')?.focus()
  }

  function element(className, text) {
    const node = document.createElement('div')
    node.className = className
    if (text) node.textContent = text
    return node
  }

  // the customer's message appears at once, and dots while the agents answer
  function waiting(message) {
    const talk = document.querySelector('.talk')
    if (!talk) return
    document.querySelector('.chips')?.remove()
    if (message) {
      const mine = element('msg me')
      mine.append(element('bubble me', message), element('face you', 'AT'))
      talk.append(mine)
    }
    const dots = element('msg')
    const bubble = element('bubble them typing')
    bubble.setAttribute('aria-label', 'Writing')
    bubble.append(document.createElement('i'), document.createElement('i'), document.createElement('i'))
    dots.append(document.querySelector('.chathead .face').cloneNode(true), bubble)
    talk.append(dots)
    document.querySelectorAll('.chat button, .chat input').forEach(node => { node.disabled = true })
    const input = document.querySelector('.send input')
    if (input) input.value = ''
  }

  addEventListener('click', event => {
    const link = event.target.closest('a[href]')
    if (!link || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    if (link.origin !== location.origin || link.target || link.pathname === '/benchmark.csv') return
    event.preventDefault()
    show(link.href, undefined, true).catch(() => location.assign(link.href))
  })

  addEventListener('submit', event => {
    const form = event.target
    if (form.method !== 'post') return
    event.preventDefault()
    if (sending) return
    sending = true
    const body = new URLSearchParams(new FormData(form))
    if (event.submitter?.name) body.set(event.submitter.name, event.submitter.value)
    if (body.has('message') || body.has('confirm')) waiting(body.get('message'))
    show(form.action, { method: 'POST', body }, true)
      .catch(() => location.reload())
      .finally(() => { sending = false })
  })

  addEventListener('popstate', () => show(location.href, undefined, false).catch(() => location.reload()))
})()
