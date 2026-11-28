
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

// Start research using the FastAPI backend
export async function startResearch(question) {
  const response = await fetch(`${API_BASE_URL}/api/research`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      query: question.trim(),
    }),
  })

  let data

  try {
    data = await response.json()
  } catch {
    throw new Error('The server returned an invalid response.')
  }

  if (!response.ok) {
    const message = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg).join(', ')
      : data.detail

    throw new Error(message || 'Unable to start research.')
  }

  const research = {
    id: data.session_id,
    sessionId: data.session_id,
    title: data.query,
    status: data.status || 'Completed',
    plan: data.research_plan || '',
    findings: data.findings || [],
    iteration: data.iteration || 0,
    researchComplete: data.research_complete ?? false,
    selectedTools: data.selected_tools || [],
    factChecks: data.fact_check_results || [],
    report: data.final_report || '',
    evaluationReasoning: data.evaluation_reasoning || '',
    missingInformation: data.missing_information || '',
  }

  // Save the complete response for other pages
  sessionStorage.setItem(
    `research:${research.id}`,
    JSON.stringify(research)
  )

  return research
}

// Retrieve a completed research session from browser storage
export async function getResearch(id) {
  if (!id) {
    throw new Error('Research session ID is missing.')
  }

  const savedResearch = sessionStorage.getItem(`research:${id}`)

  if (!savedResearch) {
    throw new Error(
      'Research session not found. Please start a new research session.'
    )
  }

  return JSON.parse(savedResearch)
}

// Retrieve research findings
export async function getResearchFindings(id) {
  const research = await getResearch(id)
  return research.findings
}

// Retrieve fact-check results
export async function getFactChecks(id) {
  const research = await getResearch(id)
  return research.factChecks
}

// Download the actual generated report
export function createReportDownload(report) {
  const blob = new Blob(
    [report || 'No report available.'],
    { type: 'text/markdown;charset=utf-8' }
  )

  return URL.createObjectURL(blob)
}

// Download actual research findings as CSV
export function createSourcesDownload(findings = []) {
  const rows = [
    ['Title', 'URL', 'Content'],
    ...findings.map((item) => [
      item.title || '',
      item.url || '',
      item.content || item.raw_content || '',
    ]),
  ]

  const csv = rows
    .map((row) =>
      row
        .map((value) =>
          `"${String(value).replaceAll('"', '""')}"`
        )
        .join(',')
    )
    .join('\r\n')

  const blob = new Blob(
    [csv],
    { type: 'text/csv;charset=utf-8' }
  )

  return URL.createObjectURL(blob)
}
