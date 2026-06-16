import ReactMarkdown from 'react-markdown'
import type { Citation } from '../api'

interface Props {
  role: 'user' | 'assistant'
  text: string
  citations?: Citation[]
}

export function ChatMessage({ role, text, citations }: Props) {
  const isUser = role === 'user'

  return (
    <div className={`message ${isUser ? 'message--user' : 'message--assistant'}`}>
      <div className="message__bubble">
        {isUser ? (
          <p>{text}</p>
        ) : (
          <ReactMarkdown>{text}</ReactMarkdown>
        )}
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
              [{c.n}] {c.path.split('/').pop()}:{c.start_line}
            </a>
          ))}
        </div>
      )}
    </div>
  )
}
