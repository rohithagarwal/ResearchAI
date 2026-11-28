export const activeResearch = {
  id: 'grid-storage',
  title: 'How is long-duration energy storage changing the economics of renewable-heavy power grids?',
  createdAt: 'Today, 10:42 AM',
  status: 'Researching',
  iteration: 2,
  maxIterations: 3,
  sourcesFound: 18,
  pagesRead: 14,
  claimsChecked: 6,
  plan: [
    'Map the current long-duration storage landscape and key technologies',
    'Compare cost trajectories against renewable generation and short-duration batteries',
    'Assess grid-level use cases, deployment barriers, and regional differences',
    'Verify market and cost claims against primary research and system operators',
  ],
  tools: [
    { name: 'Web search', icon: 'search' },
    { name: 'Page reader', icon: 'file' },
    { name: 'Fact checker', icon: 'check' },
    { name: 'Academic index', icon: 'book' },
  ],
}

export const historyItems = [
  { id: 'grid-storage', title: activeResearch.title, when: 'Today', status: 'active' },
  { id: 'ai-work', title: 'How are AI copilots changing software engineering teams?', when: 'Yesterday', status: 'complete' },
  { id: 'heat-pumps', title: 'The adoption curve for residential heat pumps in Europe', when: 'Nov 24', status: 'complete' },
]

export const sources = [
  {
    id: 'source-1',
    title: 'Long Duration Energy Storage: 2024 Update',
    domain: 'energy.gov',
    url: 'https://www.energy.gov/oe/long-duration-energy-storage',
    published: 'May 2024',
    type: 'Government report',
    relevance: 96,
    summary: 'A DOE overview of the role, technologies, and deployment priorities for storage systems designed to discharge for 10 or more hours. It frames LDES as a complement to short-duration batteries as variable renewables grow.',
    snippets: [
      '“Long-duration energy storage can support a grid with high levels of variable renewable energy by shifting energy across longer periods.”',
      'The report identifies cost reduction, performance validation, and market design as the central barriers to commercial deployment.',
    ],
  },
  {
    id: 'source-2',
    title: 'The Future of Long Duration Energy Storage',
    domain: 'iea.org',
    url: 'https://www.iea.org/reports/energy-storage',
    published: 'October 2023',
    type: 'Intergovernmental analysis',
    relevance: 92,
    summary: 'The IEA examines storage deployment pathways and emphasizes that technology maturity varies widely. Pumped hydro remains the largest installed source of long-duration capacity, while newer electrochemical and thermal options are at earlier stages.',
    snippets: [
      '“Pumped-storage hydropower accounts for the vast majority of installed energy storage capacity globally.”',
      'Longer duration technologies can provide flexibility across days and seasons, but require different revenue models than fast-response batteries.',
    ],
  },
  {
    id: 'source-3',
    title: 'Grid-scale storage: a critical element in the energy transition',
    domain: 'nature.com',
    url: 'https://www.nature.com/articles/s41560-023-01437-8',
    published: 'February 2024',
    type: 'Peer-reviewed research',
    relevance: 89,
    summary: 'A systems-level review of storage economics that finds there is no single optimal duration. The value of storage depends on the generation mix, transmission constraints, and the mix of flexibility resources already on the grid.',
    snippets: [
      'Storage value is highly system-specific: an asset’s duration and cycling profile must match the temporal structure of residual demand.',
      'The study cautions against comparing technologies on levelized cost alone without accounting for system services and utilization.',
    ],
  },
  {
    id: 'source-4',
    title: 'Global Energy Storage Market Outlook 2024',
    domain: 'bnef.com',
    url: 'https://about.bnef.com/insights/clean-energy/global-energy-storage-market-outlook/',
    published: 'June 2024',
    type: 'Industry analysis',
    relevance: 84,
    summary: 'BloombergNEF’s outlook tracks rapid growth in stationary storage, driven largely by lithium-ion deployments. It notes that most announced capacity is still short-duration, underscoring the gap between near-term buildout and the needs of highly renewable systems.',
    snippets: [
      'Near-term stationary storage growth remains concentrated in lithium-ion systems of four hours or less.',
      'Project announcements are not equivalent to commissioned capacity; pipelines should be interpreted with delivery risk in mind.',
    ],
  },
]

export const claims = [
  {
    id: 'claim-1',
    claim: 'Pumped hydro accounts for the majority of installed long-duration energy storage capacity worldwide.',
    verdict: 'Verified',
    confidence: 97,
    explanation: 'Multiple independent sources agree that pumped-storage hydropower represents the largest share of installed storage capacity by energy. The exact share varies depending on whether behind-the-meter and other storage categories are included.',
    sources: ['source-2', 'source-1'],
  },
  {
    id: 'claim-2',
    claim: 'Long-duration storage is already cheaper than lithium-ion batteries for most grid applications.',
    verdict: 'Contradicted',
    confidence: 91,
    explanation: 'Current deployments and cost benchmarks do not support a broad cost advantage for LDES today. Cost competitiveness is application-specific, and many LDES technologies remain at pilot or early commercial scale.',
    sources: ['source-1', 'source-4'],
  },
  {
    id: 'claim-3',
    claim: 'A storage system’s economic value depends on local grid conditions, not only its levelized cost.',
    verdict: 'Verified',
    confidence: 94,
    explanation: 'Peer-reviewed analysis and agency reports consistently describe storage value as system-dependent, shaped by generation mix, transmission limits, market rules, and the services an asset can provide.',
    sources: ['source-3', 'source-2'],
  },
  {
    id: 'claim-4',
    claim: 'Seasonal storage will be required in every electricity system that reaches net zero.',
    verdict: 'Partially verified',
    confidence: 72,
    explanation: 'Some net-zero pathways rely on seasonal storage, but its need and scale vary substantially by geography, renewable resource profile, transmission, flexible demand, and other firm low-carbon resources.',
    sources: ['source-3', 'source-1'],
  },
  {
    id: 'claim-5',
    claim: 'Four-hour lithium-ion storage currently represents most newly deployed grid battery capacity.',
    verdict: 'Verified',
    confidence: 89,
    explanation: 'Industry reporting and deployment trackers show that current stationary battery installations are concentrated in short-duration, predominantly lithium-ion systems. Reported pipelines and commissioned projects should be kept distinct.',
    sources: ['source-4', 'source-2'],
  },
  {
    id: 'claim-6',
    claim: 'Every long-duration storage technology can provide seasonal energy shifting at commercial scale today.',
    verdict: 'Unverified',
    confidence: 41,
    explanation: 'The available sources do not support this broad claim. Commercial readiness and discharge duration differ significantly by technology, and seasonal-scale operating data is limited.',
    sources: ['source-1', 'source-3'],
  },
]

export const reportSections = [
  { id: 'executive-summary', label: 'Executive summary' },
  { id: 'objective', label: 'Research objective' },
  { id: 'methodology', label: 'Methodology' },
  { id: 'key-findings', label: 'Key findings' },
  { id: 'analysis', label: 'Detailed analysis' },
  { id: 'fact-checking', label: 'Fact-checking' },
  { id: 'implications', label: 'Recommendations' },
  { id: 'limitations', label: 'Limitations' },
  { id: 'conclusion', label: 'Conclusion' },
  { id: 'references', label: 'References' },
]

export const mockFinalReport = `# Long-duration storage and renewable-heavy grids\n\n## Executive Summary\nLong-duration energy storage (LDES) can help power systems manage multi-hour and multi-day imbalances as wind and solar grow. Its value is highly dependent on local grid conditions, and no single technology or duration is optimal everywhere. Today, pumped hydro dominates installed long-duration capacity, while newer technologies are progressing through pilots and early commercial projects.\n\n## Research Objective\nAssess how LDES is changing the economics of renewable-heavy electricity grids, including technology maturity, cost drivers, and deployment conditions.\n\n## Methodology\nWe reviewed government and intergovernmental reports, peer-reviewed research, and industry analysis. Claims were cross-checked across independent sources, with priority given to primary research and transparent system-level evidence.\n\n## Key Findings\n1. Storage value comes from the services and time periods it can cover, not duration alone. [1](#references) [3](#references)\n2. Pumped-storage hydropower remains the leading source of installed long-duration capacity. [2](#references)\n3. The economics are shifting, but a broad cost advantage for newer LDES technologies is not yet established. [1](#references) [4](#references)\n4. Grid design, market rules, and complementary flexibility resources shape project viability. [2](#references) [3](#references)\n\n## Detailed Analysis\n### A portfolio of durations\nShort-duration batteries are well suited to fast response and daily shifting. Longer-duration technologies may address extended periods of low renewable output, but their economics depend on utilization, charging opportunity, and the value of avoided curtailment or firm capacity. System-level comparisons are therefore more informative than a single cost metric. [3](#references)\n\n### A changing cost equation\nThe relevant comparison is not simply storage versus generation. A project can defer transmission, reduce curtailment, or improve reliability, but these benefits are location-specific. Current LDES technologies span a wide range of maturity and cost uncertainty. Pilot results should not be treated as evidence of fleet-scale economics. [1](#references)\n\n### Deployment and market design\nRevenue stacking can improve project economics when markets compensate flexibility, capacity, and ancillary services. Long discharge windows may not align with market products designed around short response times. Planning processes that value resilience and system needs can make otherwise invisible benefits legible.\n\n## Fact-checking\nOf six representative claims, three are verified with high confidence, one is contradicted, one is partially verified, and one remains unverified. The strongest evidence supports pumped hydro’s current capacity leadership and the system-specific nature of storage value. The claim that LDES is already broadly cheaper than lithium-ion is not supported.\n\n## Recommendations / Implications\n- Compare storage options using location-specific system value and multiple operating scenarios.\n- Treat project pipelines and pilot announcements separately from commissioned capacity.\n- Improve market signals for long-duration flexibility and reliability services.\n- Continue technology-neutral demonstrations that publish performance and cost data.\n\n## Limitations\nThe evidence base is evolving and many emerging technologies have limited commercial operating history. Cost estimates vary by project design, financing, and local conditions. Public sources do not support a single global break-even duration or universal deployment threshold.\n\n## Conclusion\nLDES is becoming a more important planning option as grids add variable renewables, but its role is complementary and context-dependent. The strongest near-term decisions pair a clear system need with transparent, location-specific economics.\n\n## References\n1. U.S. Department of Energy, *Long Duration Energy Storage: 2024 Update*, 2024.\n2. International Energy Agency, *Energy Storage*, 2023.\n3. Nature Energy, *Grid-scale storage: a critical element in the energy transition*, 2024.\n4. BloombergNEF, *Global Energy Storage Market Outlook 2024*, 2024.`
