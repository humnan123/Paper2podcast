import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";

export default function ReviewerAssignments() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");

  const load = () =>
    api("/assignments/mine")
      .then(setRows)
      .catch((e) => setError(e.message));

  useEffect(() => {
    load();
  }, []);

  const accept = async (id) => {
    try {
      await api(`/assignments/${id}/accept`, { method: "POST" });
      load();
    } catch (e) {
      setError(e.message);
    }
  };

  const decline = async (id) => {
    const reason = window.prompt("Reason for declining (optional)");
    if (reason === null) return;
    try {
      await api(`/assignments/${id}/decline`, {
        method: "POST",
        body: { reason },
      });
      load();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div style={{ padding: 20 }}>
      <h2>My assignments</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}
      {rows.length === 0 && !error && <p>No papers assigned to you yet.</p>}

      {rows.map((r) => (
        <div
          key={r.id}
          style={{ border: "1px solid gray", padding: 15, marginBottom: 15 }}
        >
          <h3>{r.paper_title}</h3>
          <p>Conference: {r.conference_name}</p>
          <p>Deadline: {new Date(r.deadline).toLocaleDateString()}</p>
          <p>
            Status: {r.status}
            {r.decline_reason && ` (${r.decline_reason})`}
          </p>
          {r.status === "assigned" && (
            <>
              <button onClick={() => accept(r.id)}>Accept</button>{" "}
              <button onClick={() => decline(r.id)}>Decline</button>
            </>
          )}
          {r.status === "accepted" && (
            <Link to={`/reviews/${r.id}`}>Open paper and write review</Link>
          )}
        </div>
      ))}
    </div>
  );
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";

export default function ReviewerAssignments() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");

  const load = () =>
    api("/assignments/mine")
      .then(setRows)
      .catch((e) => setError(e.message));

  useEffect(() => {
    load();
  }, []);

  const accept = async (id) => {
    try {
      await api(`/assignments/${id}/accept`, { method: "POST" });
      load();
    } catch (e) {
      setError(e.message);
    }
  };

  const decline = async (id) => {
    const reason = window.prompt("Reason for declining (optional)");
    if (reason === null) return;
    try {
      await api(`/assignments/${id}/decline`, {
        method: "POST",
        body: { reason },
      });
      load();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div style={{ padding: 20 }}>
      <h2>My assignments</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}
      {rows.length === 0 && !error && <p>No papers assigned to you yet.</p>}

      {rows.map((r) => (
        <div
          key={r.id}
          style={{ border: "1px solid gray", padding: 15, marginBottom: 15 }}
        >
          <h3>{r.paper_title}</h3>
          <p>Conference: {r.conference_name}</p>
          <p>Deadline: {new Date(r.deadline).toLocaleDateString()}</p>
          <p>
            Status: {r.status}
            {r.decline_reason && ` (${r.decline_reason})`}
          </p>
          {r.status === "assigned" && (
            <>
              <button onClick={() => accept(r.id)}>Accept</button>{" "}
              <button onClick={() => decline(r.id)}>Decline</button>
            </>
          )}
          {r.status === "accepted" && (
            <Link to={`/reviews/${r.id}`}>Open paper and write review</Link>
          )}
        </div>
      ))}
    </div>
  );

}
