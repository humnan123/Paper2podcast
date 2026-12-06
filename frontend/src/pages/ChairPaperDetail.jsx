import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api";
import PodcastScript from "../components/PodcastScript";

export default function ChairPaperDetail() {
  const { paperId } = useParams();
  const [params] = useSearchParams();
  const conferenceId = params.get("conference");

  const [title, setTitle] = useState("");
  const [reviews, setReviews] = useState([]);
  const [decision, setDecision] = useState("accept");
  const [saved, setSaved] = useState(false);
  const [announced, setAnnounced] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      try {
        setReviews(await api(`/conferences/${conferenceId}/papers/${paperId}/reviews`));
        const prog = await api(`/conferences/${conferenceId}/review-progress`);
        const row = prog.find((p) => String(p.paper_id) === paperId);
        if (row) {
          setTitle(row.title);
          if (row.decision) {
            setDecision(row.decision);
            setSaved(true);
            setAnnounced(row.announced);
          }
        }
      } catch (err) {
        setError(err.message);
      }
    })();
  }, [conferenceId, paperId]);

  const save = async () => {
    setError(""); setMessage("");
    try {
      await api(`/papers/${paperId}/decision`, { method: "POST", body: { decision } });
      setSaved(true);
      setMessage("Decision saved. It is not visible to the author until you announce it.");
    } catch (err) {
      setError(err.message);
    }
  };

  const announce = async () => {
    if (!window.confirm("Announce this decision to the author? This cannot be undone.")) return;
    setError(""); setMessage("");
    try {
      await api(`/papers/${paperId}/announce`, { method: "POST" });
      setAnnounced(true);
      setMessage("Decision announced and the author was emailed.");
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div style={{ padding: 20, textAlign: "left" }}>
      <p><Link to="/chair/papers">← Back to papers</Link></p>
      <h2>{title || "Paper"}</h2>

      {error && <p style={{ color: "red" }}>{error}</p>}
      {message && <p style={{ color: "green" }}>{message}</p>}

      <h3>Submitted reviews</h3>
      {reviews.length === 0 && <p>No submitted reviews yet.</p>}
      {reviews.map((r) => (
        <div key={r.id} style={{ border: "1px solid gray", padding: 12, marginBottom: 10 }}>
          <p><b>{r.reviewer_name}</b> · Recommendation: {r.recommendation}</p>
          <p style={{ whiteSpace: "pre-wrap" }}>{r.comments}</p>
        </div>
      ))}

      <h3>Decision</h3>
      <select value={decision} onChange={(e) => setDecision(e.target.value)} disabled={saved}>
        <option value="accept">Accept</option>
        <option value="reject">Reject</option>
      </select>{" "}
      <button onClick={save} disabled={saved || reviews.length === 0}>Save</button>{" "}
      <button onClick={announce} disabled={!saved || announced}>Announce</button>
      {announced && <p>Already announced.</p>}

      {announced && decision === "accept" && <PodcastScript paperId={paperId} />}
    </div>
  );
}