import { useState, useRef, useEffect, FormEvent } from 'react'
import { askQuestion } from './api'
import type { Citation } from './api'
import { ChatMessage } from './components/ChatMessage'
import { CitationList } from './components/CitationList'

interface Message {
  id: number
  role: 'user' | 'assistant'
  text: string
  citations?: Citation[]
}

let _id = 0
const nextId = () => ++_id

export default function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  // Scroll to bottom whenever messages change
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const question = input.trim()
    if (!question || loading) return

    setInput('')
    setError(null)

    const userMsg: Message = { id: nextId(), role: 'user', text: question }
    setMessages((prev) => [...prev, userMsg])
    setLoading(true)

    try {
      const res = await askQuestion(question)
      const assistantMsg: Message = {
        id: nextId(),
        role: 'assistant',
        text: res.answer,
        citations: res.citations,
      }
      setMessages((prev) => [...prev, assistantMsg])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }

  // Latest assistant message citations (shown in sidebar)
  const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant')

  return (
    <div className="layout">
      {/* ── Header ── */}
      <header className="header">
        <span className="header__logo">⚡</span>
        <span className="header__title">eClever AI Troubleshooter</span>
        <span className="header__badge">PoC · EU-only · self-hosted</span>
      </header>

      <div className="body">
        {/* ── Chat panel ── */}
        <main className="chat">
          <div className="chat__messages">
            {messages.length === 0 && (
              <div className="chat__empty">
                <p>Ask anything about the eClever codebase.</p>
                <p className="chat__empty-hint">
                  Answers are grounded in your indexed repo and cite specific
                  file lines. Source code never leaves the EU boundary.
                </p>
              </div>
            )}

            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                role={msg.role}
                text={msg.text}
                citations={msg.citations}
              />
            ))}

            {loading && (
              <div className="message message--assistant">
                <div className="message__bubble message__bubble--loading">
                  <span className="dot" /><span className="dot" /><span className="dot" />
                </div>
              </div>
            )}

            {error && (
              <div className="error-banner">
                <strong>Error:</strong> {error}
              </div>
            )}

            <div ref={bottomRef} />
          </div>

          {/* ── Input bar ── */}
          <form className="chat__form" onSubmit={handleSubmit}>
            <input
              className="chat__input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about the codebase…"
              disabled={loading}
              autoFocus
            />
            <button
              className="chat__send"
              type="submit"
              disabled={loading || !input.trim()}
            >
              {loading ? '…' : 'Send'}
            </button>
          </form>
        </main>

        {/* ── Citation sidebar ── */}
        {lastAssistant?.citations && lastAssistant.citations.length > 0 && (
          <CitationList citations={lastAssistant.citations} />
        )}
      </div>
    </div>
  )
}
