import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { Link } from "react-router-dom";

export default function ChairPapers() {
  const [conferences, setConferences] = useState([]);
  const [conferenceId, setConferenceId] = useState("");
  const [papers, setPapers] = useState([]);
  const [reviewers, setReviewers] = useState([]);
  const [selected, setSelected] = useState({});
  const [progress, setProgress] = useState({});

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [confs, revs] = await Promise.all([
          api("/chair/conferences"),
          api("/reviewers"),
        ]);
        if (!active) return;
        setConferences(confs);
        setReviewers(revs);
        if (confs.length > 0) {
          setConferenceId(String(confs[0].id));
        }
      } catch (err) {
        alert(err?.message || "Failed to load initial data");
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const loadPapers = useCallback(async () => {
    if (!conferenceId) return;
    try {
      const [paperList, prog] = await Promise.all([
        api(`/conferences/${conferenceId}/papers`),
        api(`/conferences/${conferenceId}/review-progress`),
      ]);
      setPapers(paperList);
      setProgress(Object.fromEntries(prog.map((p) => [p.paper_id, p])));
    } catch (err) {
      alert(err?.message || "Failed to load papers");
    }
  }, [conferenceId]);

  useEffect(() => {
    loadPapers();
  }, [loadPapers]);

  async function assignReviewer(paperId) {
    const reviewerId = selected[paperId];
    if (!reviewerId) return alert("Select a reviewer first");

    try {
      await api(`/papers/${paperId}/assign`, {
        method: "POST",
        body: { reviewer_id: Number(reviewerId) },
      });
      alert("Reviewer assigned");
      setSelected((prev) => ({ ...prev, [paperId]: "" }));
      await loadPapers();
    } catch (err) {
      alert(err?.message || "Failed to assign reviewer");
    }
  }


return (
  <div
    style={{
      padding: 25,
      background: "#f7f8fc",
      minHeight: "100vh",
    }}
  >
      <h2>Chairperson Papers</h2>

      {conferences.length > 1 && (
        <p>
          Conference:{" "}
          <select
            value={conferenceId}
            onChange={(e) => setConferenceId(e.target.value)}
          >
            {conferences.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </p>
      )}

      {conferences.length === 1 && <h3>Conference: {conferences[0].name}</h3>}
      {papers.length === 0 && <p>No papers yet.</p>}

      {papers.map((paper) => {
        const paperProgress = progress[paper.id];
        return (
         
<div
  key={paper.id}
  style={{
    border: "1px solid #ddd",
    padding: 20,
    marginBottom: 20,
    borderRadius: 10,
    background: "white",
    boxShadow: "0 2px 8px rgba(0,0,0,0.08)",
  }}
>
            <h3>{paper.title}</h3>
            <p>Author: {paper.author_name}</p>
            <p>Status: {paper.status}</p>
            <div>
              <p style={{ margin: "4px 0" }}>
                Reviewers: {paper.active_reviewers}/{paper.max_reviewers}
              </p>
              {paperProgress && (
                <p style={{ margin: "4px 0" }}>
                  Reviews: {paperProgress.submitted} of {paperProgress.assigned} done
                  {paperProgress.decision &&
                    ` · Decision: ${paperProgress.decision} (${
                      paperProgress.announced ? "announced" : "draft"
                    })`}
                </p>
              )}
              <Link to={`/chair/papers/${paper.id}?conference=${conferenceId}`}>
                View reviews and decide
              </Link>
            </div>

            {paper.assignments?.map((a) => (
              <p key={a.id} style={{ margin: "2px 0" }}>
                {a.reviewer_name}: {a.status}
                {a.decline_reason && ` (${a.decline_reason})`}
              </p>
            ))}

            <div style={{ marginTop: 10 }}>
              <select
                value={selected[paper.id] || ""}
                onChange={(e) =>
                  setSelected((prev) => ({ ...prev, [paper.id]: e.target.value }))
                }
              >
                <option value="">Select reviewer</option>
                {reviewers.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.email})
                  </option>
                ))}
              </select>{" "}
              
<button
  onClick={() => assignReviewer(paper.id)}
  style={{
    padding: "8px 16px",
    borderRadius: 6,
    border: "none",
    background: "#2563eb",
    color: "white",
    cursor: "pointer",
  }}
>
  Assign Reviewer
</button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
