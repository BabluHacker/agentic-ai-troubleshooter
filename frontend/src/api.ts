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

export interface TraceStep {
  step: number
  tool: string
  input: string
  preview: string
}

export interface AgentResponse {
  answer: string
  trace: TraceStep[]
  citations: Citation[]
  steps: number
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

export async function runAgent(
  question: string,
  mode: 'investigate' | 'diagnose',
): Promise<AgentResponse> {
  const res = await fetch('/api/agent', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, mode }),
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

  return res.json() as Promise<AgentResponse>
}
