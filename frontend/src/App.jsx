import { useState, useRef, useEffect } from 'react'
import './App.css'

function ToolCallBlock({ event }) {
  const [open, setOpen] = useState(false)
  const isCall = event.type === 'tool_call'

  return (
    <div className={`tool-block ${isCall ? 'tool-call' : 'tool-result'}`}>
      <button className="tool-header" onClick={() => setOpen(o => !o)}>
        <span className="tool-icon">{isCall ? '⚙️' : '📄'}</span>
        <span className="tool-name">
          {isCall ? `Querying OSTI: ${event.tool}` : `Result: ${event.tool}`}
        </span>
        <span className="tool-toggle">{open ? '▲' : '▼'}</span>
      </button>
      {open && (
        <pre className="tool-detail">
          {isCall
            ? JSON.stringify(event.input, null, 2)
            : event.result}
        </pre>
      )}
    </div>
  )
}

function Message({ msg }) {
  if (msg.role === 'user') {
    return <div className="message user"><p>{msg.content}</p></div>
  }

  return (
    <div className="message assistant">
      {msg.events.map((ev, i) => {
        if (ev.type === 'text') {
          return <p key={i} className="response-text">{ev.content}</p>
        }
        if (ev.type === 'tool_call' || ev.type === 'tool_result') {
          return <ToolCallBlock key={i} event={ev} />
        }
        return null
      })}
    </div>
  )
}

const SUGGESTIONS = [
  "What is ORNL researching in artificial intelligence?",
  "Show me recent fusion energy publications from DOE",
  "What battery storage research has Argonne published?",
  "Find ORNL publications on neutron scattering",
]

export default function App() {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function sendMessage(text) {
    const userText = text || input.trim()
    if (!userText || loading) return

    setInput('')
    setLoading(true)

    const userMsg = { role: 'user', content: userText }
    setMessages(prev => [...prev, userMsg])

    const history = messages.flatMap(m => {
      if (m.role === 'user') return [{ role: 'user', content: m.content }]
      const text = m.events.filter(e => e.type === 'text').map(e => e.content).join('\n')
      return text ? [{ role: 'assistant', content: text }] : []
    })

    setMessages(prev => [...prev, { role: 'assistant', events: [] }])

    try {
      const res = await fetch('http://localhost:8000/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userText, history }),
      })

      const reader = res.body.getReader()
      const decoder = new TextDecoder()

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        const chunk = decoder.decode(value)
        const lines = chunk.split('\n').filter(l => l.startsWith('data: '))

        for (const line of lines) {
          const event = JSON.parse(line.slice(6))
          if (event.type === 'done' || event.type === 'start') continue

          setMessages(prev => {
            const updated = [...prev]
            const last = updated[updated.length - 1]
            if (last.role !== 'assistant') return prev

            const events = [...last.events]
            if (event.type === 'text' && events.length > 0 && events[events.length - 1].type === 'text') {
              events[events.length - 1] = {
                type: 'text',
                content: events[events.length - 1].content + event.content
              }
            } else {
              events.push(event)
            }

            return [...updated.slice(0, -1), { ...last, events }]
          })
        }
      }
    } catch (err) {
      setMessages(prev => {
        const updated = [...prev]
        const last = updated[updated.length - 1]
        if (last.role === 'assistant') {
          return [...updated.slice(0, -1), {
            ...last,
            events: [{ type: 'text', content: 'Error connecting to backend. Is it running on port 8000?' }]
          }]
        }
        return prev
      })
    }

    setLoading(false)
  }

  function handleKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage()
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <div className="logo">
            <span className="logo-icon">⚛️</span>
            <div>
              <h1>DOE Science Explorer</h1>
              <p>Agentic AI search across DOE national laboratory research</p>
            </div>
          </div>
          <div className="powered-by">Powered by Claude + OSTI</div>
        </div>
      </header>

      <main className="chat-area">
        {messages.length === 0 && (
          <div className="empty-state">
            <p className="empty-label">Try asking about DOE research</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s, i) => (
                <button key={i} className="suggestion" onClick={() => sendMessage(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <Message key={i} msg={msg} />
        ))}

        {loading && (
          <div className="message assistant">
            <div className="thinking">
              <span></span><span></span><span></span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </main>

      <footer className="input-area">
        <div className="input-row">
          <textarea
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKey}
            placeholder="Ask about DOE research, national lab publications, energy science..."
            rows={2}
            disabled={loading}
          />
          <button
            onClick={() => sendMessage()}
            disabled={loading || !input.trim()}
            className="send-btn"
          >
            {loading ? '...' : 'Send'}
          </button>
        </div>
        <p className="input-hint">Data sourced live from DOE OSTI public database</p>
      </footer>
    </div>
  )
}
