const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type Claim = { text: string; entity_id: string; citation_ids: string[]; grounded: boolean };
export type Citation = { id: string; title: string; snippet: string; uri: string };
export type Answer = {
  answer: string; strategy: string; intent: string | null; claims: Claim[]; citations: Citation[];
  evidence_subgraph: { nodes: { id: string; label: string; name: string }[];
                       relationships: { source: string; target: string; type: string }[] };
  cypher: string[]; warnings: string[]; groundedness: number; latency_ms: number;
};

export async function ask(token: string, domain: string, question: string, strategy: string): Promise<Answer> {
  const r = await fetch(`${API}/v1/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify({ domain, question, strategy }),
  });
  if (!r.ok) throw new Error(`${r.status}: ${await r.text()}`);
  return r.json();
}
