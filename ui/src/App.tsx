import { useState } from "react";
import { ask, type Answer } from "./api";
import GraphView from "./GraphView";

const EXAMPLES: Record<string, string> = {
  healthcare: "Which research studies connect Medication X to Condition Y?",
  finance: "Which policies govern the Current Account product?",
};

export default function App() {
  const [token, setToken] = useState("");
  const [domain, setDomain] = useState("finance");
  const [strategy, setStrategy] = useState("auto");
  const [question, setQuestion] = useState(EXAMPLES.finance);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [compare, setCompare] = useState<Answer | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(side: boolean) {
    setBusy(true); setError("");
    try {
      const [g, v] = await Promise.all([
        ask(token, domain, question, strategy),
        side ? ask(token, domain, question, "vector") : Promise.resolve(null),
      ]);
      setAnswer(g); setCompare(v);
    } catch (e) { setError(String(e)); } finally { setBusy(false); }
  }

  return (
    <>
      <header><strong>Neo4j Enterprise GraphRAG</strong><span>synthetic data · research retrieval only</span></header>
      <main>
        <section className="panel">
          <div className="row">
            <select value={domain} onChange={(e) => { setDomain(e.target.value); setQuestion(EXAMPLES[e.target.value]); }}>
              <option value="finance">Financial services</option><option value="healthcare">Healthcare research</option>
            </select>
            <select value={strategy} onChange={(e) => setStrategy(e.target.value)}>
              {["auto", "text2cypher", "graph_expand", "hybrid", "vector"].map((s) => <option key={s}>{s}</option>)}
            </select>
            <input type="text" placeholder="JWT (graphrag token --role analyst)" value={token}
              onChange={(e) => setToken(e.target.value)} />
          </div>
          <div className="row">
            <input type="text" value={question} onChange={(e) => setQuestion(e.target.value)} />
            <button disabled={busy} onClick={() => run(false)}>Ask</button>
            <button disabled={busy} onClick={() => run(true)}>RAG vs GraphRAG</button>
          </div>
          {error && <p className="warn">{error}</p>}
          {answer && (
            <>
              <h3>Answer <small>({answer.strategy}{answer.intent ? ` · ${answer.intent}` : ""} · groundedness {answer.groundedness} · {answer.latency_ms} ms)</small></h3>
              <p>{answer.answer}</p>
              {answer.citations.slice(0, 8).map((c) => (
                <div className="cite" key={c.id}>[{c.id}] <b>{c.title}</b> — {c.snippet}</div>))}
              {answer.cypher.length > 0 && <><h4>Cypher</h4><pre>{answer.cypher.join("\n\n")}</pre></>}
              {answer.warnings.map((w) => <div className="warn" key={w}>{w}</div>)}
            </>
          )}
          {compare && (<><h3>Vector RAG baseline</h3><p>{compare.answer}</p></>)}
        </section>
        <section className="panel"><h3>Evidence subgraph</h3><GraphView data={answer?.evidence_subgraph ?? null} /></section>
      </main>
    </>
  );
}
