import { useEffect, useState } from "react";
import { api } from "../api";

export default function ChairPapers() {
  const [conferences, setConferences] = useState([]);
  const [conferenceId, setConferenceId] = useState("");
  const [papers, setPapers] = useState([]);
  const [reviewers, setReviewers] = useState([]);
  const [selected, setSelected] = useState({});

  useEffect(() => {
    (async () => {
      try {
        const confs = await api("/chair/conferences");
        setConferences(confs);
        if (confs.length > 0) setConferenceId(String(confs[0].id));
        setReviewers(await api("/reviewers"));
      } catch (err) {
        alert(err.message);
      }
    })();
  }, []);

  useEffect(() => {
    if (conferenceId) loadPapers();
  }, [conferenceId]);

  async function loadPapers() {
    try {
      setPapers(await api(`/conferences/${conferenceId}/papers`));
    } catch (err) {
      alert(err.message);
    }
  }

  async function assignReviewer(paperId) {
    const reviewerId = selected[paperId];
    if (!reviewerId) return alert("Select a reviewer first");

    try {
      await api(`/papers/${paperId}/assign`, {
        method: "POST",
        body: { reviewer_id: Number(reviewerId) },
      });
      alert("Reviewer assigned");
      setSelected({ ...selected, [paperId]: "" });
      loadPapers();
    } catch (err) {
      alert(err.message);
    }
  }

  return (
    <div style={{ padding: 20 }}>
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
      {conferences.length === 0 && (
        <p>You are not the chairperson of any conference yet.</p>
      )}
      {conferences.length > 0 && papers.length === 0 && <p>No papers yet.</p>}

      {papers.map((paper) => (
        <div
          key={paper.id}
          style={{ border: "1px solid gray", padding: 15, marginBottom: 15 }}
        >
          <h3>{paper.title}</h3>
          <p>Author: {paper.author_name}</p>
          <p>Status: {paper.status}</p>
          <p>
            Reviewers: {paper.active_reviewers}/{paper.max_reviewers}
          </p>

          {paper.assignments.map((a) => (
            <p key={a.id} style={{ margin: "2px 0" }}>
              {a.reviewer_name}: {a.status}
              {a.decline_reason && ` (${a.decline_reason})`}
            </p>
          ))}

          <select
            value={selected[paper.id] || ""}
            onChange={(e) =>
              setSelected({ ...selected, [paper.id]: e.target.value })
            }
          >
            <option value="">Select reviewer</option>
            {reviewers.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} ({r.email})
              </option>
            ))}
          </select>{" "}
          <button onClick={() => assignReviewer(paper.id)}>Assign</button>
        </div>
      ))}
    </div>
  );
}
