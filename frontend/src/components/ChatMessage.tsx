import ReactMarkdown from 'react-markdown'
import type { Citation, TraceStep } from '../api'
import { AgentTrace } from './AgentTrace'

interface Props {
  role: 'user' | 'assistant'
  text: string
  citations?: Citation[]
  trace?: TraceStep[]
}

export function ChatMessage({ role, text, citations, trace }: Props) {
  const isUser = role === 'user'

  return (
    <div className={`message ${isUser ? 'message--user' : 'message--assistant'}`}>
      {!isUser && trace && trace.length > 0 && <AgentTrace trace={trace} />}
      <div className="message__bubble">
        {isUser ? <p>{text}</p> : <ReactMarkdown>{text}</ReactMarkdown>}
      </div>
      {!isUser && citations && citations.length > 0 && (
        <div className="message__citations">
          {citations.map((c) => (
            <a
              key={c.n}
              href={c.url}
              target="_blank"
              rel="noopener noreferrer"
              className="citation-chip"
              title={`${c.path} lines ${c.start_line}–${c.end_line}`}
            >
              [{c.n}] {c.path.split('/').pop()}
              {c.start_line > 1 ? `:${c.start_line}` : ''}
            </a>
          ))}
        </div>
      )}
    </div>
  )
}
