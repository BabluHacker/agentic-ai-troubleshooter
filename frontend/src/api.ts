export interface Citation {
  n: number
  path: string
  start_line: number
  end_line: number
  commit_sha: string
  url: string
}

export interface AskResponse {
  answer: string
  citations: Citation[]
}

export async function askQuestion(question: string): Promise<AskResponse> {
  const res = await fetch('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })

  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = body.detail ?? detail
    } catch {
      // use statusText fallback
    }
    throw new Error(detail)
  }

  return res.json() as Promise<AskResponse>
}
