import type { TraceStep } from '../api'

interface Props {
  trace: TraceStep[]
}

const TOOL_ICON: Record<string, string> = {
  search_code: '🔍',
  grep: '🔡',
  read_file: '📄',
  list_directory: '📁',
}

const TOOL_LABEL: Record<string, string> = {
  search_code: 'Searched',
  grep: 'Grepped',
  read_file: 'Read',
  list_directory: 'Listed',
}

export function AgentTrace({ trace }: Props) {
  if (trace.length === 0) return null

  return (
    <details className="trace" open>
      <summary className="trace__summary">
        🧠 Investigation trace · {trace.length} tool calls
      </summary>
      <ol className="trace__list">
        {trace.map((t, i) => (
          <li key={i} className="trace__item">
            <span className="trace__icon">{TOOL_ICON[t.tool] ?? '⚙️'}</span>
            <div className="trace__body">
              <div className="trace__head">
                <span className="trace__label">{TOOL_LABEL[t.tool] ?? t.tool}</span>
                <code className="trace__input">{t.input}</code>
              </div>
              <pre className="trace__preview">{t.preview}</pre>
            </div>
          </li>
        ))}
      </ol>
    </details>
  )
}
