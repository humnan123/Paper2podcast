import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export default function ReviewPage() {
  const { assignmentId } = useParams();
  const [pdfUrl, setPdfUrl] = useState("");
  const [review, setReview] = useState(null);
  const [comments, setComments] = useState("");
  const [recommendation, setRecommendation] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadReview = async () => {
    try {
      const existing = await api(`/reviews/by-assignment/${assignmentId}`);
      setReview(existing);
      setComments(existing.comments || "");
      setRecommendation(existing.recommendation || "");
    } catch {
      try {
        const created = await api("/reviews", {
          method: "POST",
          body: { assignment_id: Number(assignmentId) },
        });
        setReview(created);
      } catch (err) {
        setError(err.message);
      }
    }
  };

  useEffect(() => {
    let objectUrl = "";
    const token = localStorage.getItem("token");

    fetch(`${BASE}/assignments/${assignmentId}/paper`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!res.ok) throw new Error("Could not load the paper");
        return res.blob();
      })
      .then((blob) => {
        objectUrl = URL.createObjectURL(blob);
        setPdfUrl(objectUrl);
      })
      .catch((err) => setError(err.message));

    loadReview();

    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [assignmentId]);

  const save = async () => {
    setError("");
    setMessage("");
    try {
      const updated = await api(`/reviews/${review.id}`, {
        method: "PUT",
        body: { comments, recommendation: recommendation || null },
      });
      setReview(updated);
      setMessage("Draft saved");
    } catch (err) {
      setError(err.message);
    }
  };

  const submit = async () => {
    setError("");
    setMessage("");
    try {
      await api(`/reviews/${review.id}`, {
        method: "PUT",
        body: { comments, recommendation: recommendation || null },
      });
      const submitted = await api(`/reviews/${review.id}/submit`, {
        method: "POST",
      });
      setReview(submitted);
      setMessage("Review submitted");
    } catch (err) {
      setError(err.message);
    }
  };

  const locked = review?.status === "submitted";

  return (
    <div style={{ padding: 16 }}>
      <h2>Review paper</h2>

      {error && <p style={{ color: "red" }}>{error}</p>}
      {message && <p style={{ color: "green" }}>{message}</p>}

      {pdfUrl ? (
        <iframe title="paper" src={pdfUrl} width="100%" height="500px" />
      ) : (
        <p>Loading paper...</p>
      )}

      {review && (
        <div style={{ marginTop: 16 }}>
          <textarea
            placeholder="Your comments"
            value={comments}
            onChange={(e) => setComments(e.target.value)}
            disabled={locked}
            rows={8}
            style={{ width: "100%" }}
          />

          <div style={{ marginTop: 8 }}>
            <select
              value={recommendation}
              onChange={(e) => setRecommendation(e.target.value)}
              disabled={locked}
            >
              <option value="">Choose recommendation</option>
              <option value="accept">Accept</option>
              <option value="minor_revision">Minor revision</option>
              <option value="major_revision">Major revision</option>
              <option value="reject">Reject</option>
            </select>
          </div>

          <div style={{ marginTop: 8 }}>
            <button type="button" onClick={save} disabled={locked}>
              Save draft
            </button>{" "}
            <button type="button" onClick={submit} disabled={locked}>
              Submit review
            </button>
          </div>

          {locked && (
            <p>This review is submitted and can no longer be changed.</p>
          )}
        </div>
      )}
    </div>
  );
}