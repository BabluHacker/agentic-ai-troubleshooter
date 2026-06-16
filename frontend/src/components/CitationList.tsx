import type { Citation } from '../api'

interface Props {
  citations: Citation[]
}

export function CitationList({ citations }: Props) {
  if (citations.length === 0) return null

  return (
    <aside className="citation-list">
      <h3 className="citation-list__heading">Sources</h3>
      <ol className="citation-list__items">
        {citations.map((c) => (
          <li key={c.n} className="citation-list__item">
            <span className="citation-list__index">[{c.n}]</span>
            <a
              href={c.url}
              target="_blank"
              rel="noopener noreferrer"
              className="citation-list__link"
            >
              {c.path}
              <span className="citation-list__lines">
                &nbsp;lines {c.start_line}–{c.end_line}
              </span>
            </a>
            <span className="citation-list__sha">{c.commit_sha.slice(0, 8)}</span>
          </li>
        ))}
      </ol>
    </aside>
  )
}
