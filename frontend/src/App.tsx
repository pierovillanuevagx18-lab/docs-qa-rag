import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";

const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

interface Answer {
  found: boolean;
  statements: { text: string; sources: number[] }[];
  sources: { id: number; document: string; content: string }[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, init);
  } catch {
    throw new Error("Can't reach the API. Check that it is running on port 8000.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : `HTTP ${response.status}`);
  }
  return body as T;
}

export function App() {
  const [documents, setDocuments] = useState<string[]>([]);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (label: string, action: () => Promise<void>) => {
    setBusy(true);
    setMessage(label);
    try {
      await action();
      setMessage("");
    } catch (error) {
      setMessage((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const refresh = async () => setDocuments(await request<string[]>("/documents"));

  useEffect(() => {
    void run("", refresh);
  }, []);

  const upload = (event: ChangeEvent<HTMLInputElement>) => {
    const input = event.target;
    const file = input.files?.[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    void run(`Reading ${file.name}…`, async () => {
      await request("/documents", { method: "POST", body });
      await refresh();
    }).then(() => (input.value = ""));
  };

  const ask = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const text = String(new FormData(event.currentTarget).get("question"));
    void run("Searching the documents…", async () => {
      setAnswer(null);
      setAnswer(
        await request<Answer>("/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text }),
        }),
      );
    });
  };

  // Sources are numbered in reading order, not by their database id.
  const number = (id: number) =>
    (answer?.sources.findIndex((source) => source.id === id) ?? -1) + 1;

  return (
    <main>
      <h1>Docs QA</h1>
      <p className="muted">
        Ask about your documents. Every answer shows where it comes from.
      </p>

      <form onSubmit={ask}>
        <label htmlFor="question">Question</label>
        <div className="ask">
          <input id="question" name="question" minLength={3} maxLength={500} required />
          <button disabled={busy || documents.length === 0}>Ask</button>
        </div>
      </form>
      <p role="status">{message}</p>

      {answer && (
        <section aria-label="Answer">
          {answer.statements.map((statement, index) => (
            <p className="statement" key={index}>
              {statement.text}{" "}
              {statement.sources.map((id) => (
                <a key={id} href={`#source-${id}`} aria-label={`Source ${number(id)}`}>
                  [{number(id)}]
                </a>
              ))}
            </p>
          ))}
          {answer.sources.length > 0 && <h2>Sources</h2>}
          {answer.sources.map((source) => (
            <blockquote key={source.id} id={`source-${source.id}`}>
              <strong>
                [{number(source.id)}] {source.document}
              </strong>
              <p>{source.content}</p>
            </blockquote>
          ))}
        </section>
      )}

      <section aria-label="Documents">
        <h2>Documents</h2>
        {documents.length === 0 ? (
          <p className="muted">None yet. Add one to start asking.</p>
        ) : (
          <ul>
            {documents.map((name) => (
              <li key={name}>{name}</li>
            ))}
          </ul>
        )}
        <label htmlFor="file">Add a document (.pdf, .md or .txt, up to 5 MB)</label>
        <input id="file" type="file" accept=".pdf,.md,.txt" onChange={upload} disabled={busy} />
      </section>
    </main>
  );
}
