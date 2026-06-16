import { useState, useRef, useEffect, FormEvent } from 'react'
import { askQuestion, runAgent } from './api'
import type { Citation, TraceStep } from './api'
import { ChatMessage } from './components/ChatMessage'
import { CitationList } from './components/CitationList'

type Mode = 'ask' | 'investigate' | 'diagnose'

interface Message {
  id: number
  role: 'user' | 'assistant'
  text: string
  citations?: Citation[]
  trace?: TraceStep[]
}

const MODES: { id: Mode; label: string; hint: string }[] = [
  { id: 'ask', label: '💬 Ask', hint: 'Fast single-pass RAG answer' },
  { id: 'investigate', label: '🧠 Investigate', hint: 'Agent explores the code with tools' },
  { id: 'diagnose', label: '🐞 Diagnose', hint: 'Find a bug, root cause, and propose a fix' },
]

const PLACEHOLDER: Record<Mode, string> = {
  ask: 'Ask about the codebase…',
  investigate: 'What should the agent investigate?',
  diagnose: 'Describe a bug, symptom, or paste a stack trace…',
}

let _id = 0
const nextId = () => ++_id

export default function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [mode, setMode] = useState<Mode>('diagnose')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    const question = input.trim()
    if (!question || loading) return

    setInput('')
    setError(null)
    setMessages((prev) => [...prev, { id: nextId(), role: 'user', text: question }])
    setLoading(true)

    try {
      if (mode === 'ask') {
        const res = await askQuestion(question)
        setMessages((prev) => [
          ...prev,
          { id: nextId(), role: 'assistant', text: res.answer, citations: res.citations },
        ])
      } else {
        const res = await runAgent(question, mode)
        setMessages((prev) => [
          ...prev,
          {
            id: nextId(),
            role: 'assistant',
            text: res.answer,
            citations: res.citations,
            trace: res.trace,
          },
        ])
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.')
    } finally {
      setLoading(false)
    }
  }

  const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant')
  const activeMode = MODES.find((m) => m.id === mode)!

  return (
    <div className="layout">
      <header className="header">
        <span className="header__logo">⚡</span>
        <span className="header__title">Agentic AI Troubleshooter</span>
        <span className="header__badge">EU-only · self-hosted</span>
      </header>

      <div className="body">
        <main className="chat">
          <div className="chat__messages">
            {messages.length === 0 && (
              <div className="chat__empty">
                <p>Investigate the codebase like a senior engineer.</p>
                <p className="chat__empty-hint">
                  Pick a mode below. In <strong>Diagnose</strong> mode the agent searches,
                  greps, and reads files to find a bug's root cause and propose a fix —
                  all while source code stays inside the boundary.
                </p>
                <div className="examples">
                  <span className="examples__title">Try:</span>
                  <button
                    className="examples__chip"
                    onClick={() =>
                      setInput('Find a security vulnerability in the auth or payment service.')
                    }
                  >
                    Find a security vulnerability
                  </button>
                  <button
                    className="examples__chip"
                    onClick={() => setInput('Why might orders be processed twice?')}
                  >
                    Why might orders process twice?
                  </button>
                  <button
                    className="examples__chip"
                    onClick={() => setInput('How does JWT authentication work here?')}
                  >
                    How does JWT auth work?
                  </button>
                </div>
              </div>
            )}

            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                role={msg.role}
                text={msg.text}
                citations={msg.citations}
                trace={msg.trace}
              />
            ))}

            {loading && (
              <div className="message message--assistant">
                <div className="message__bubble message__bubble--loading">
                  <span className="loading-text">
                    {mode === 'ask' ? 'Thinking' : 'Investigating'}
                  </span>
                  <span className="dot" />
                  <span className="dot" />
                  <span className="dot" />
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

          {/* Mode selector */}
          <div className="modes">
            {MODES.map((m) => (
              <button
                key={m.id}
                className={`mode-btn ${mode === m.id ? 'mode-btn--active' : ''}`}
                onClick={() => setMode(m.id)}
                title={m.hint}
                type="button"
              >
                {m.label}
              </button>
            ))}
            <span className="modes__hint">{activeMode.hint}</span>
          </div>

          <form className="chat__form" onSubmit={handleSubmit}>
            <input
              className="chat__input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={PLACEHOLDER[mode]}
              disabled={loading}
              autoFocus
            />
            <button className="chat__send" type="submit" disabled={loading || !input.trim()}>
              {loading ? '…' : 'Send'}
            </button>
          </form>
        </main>

        {lastAssistant?.citations && lastAssistant.citations.length > 0 && (
          <CitationList citations={lastAssistant.citations} />
        )}
      </div>
    </div>
  )
}
