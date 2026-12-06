import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import PodcastAudio from "./PodcastAudio";

// Chair: generate, read, approve or regenerate the podcast script of an accepted paper.
export default function PodcastScript({ paperId }) {
  const [podcast, setPodcast] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setPodcast(await api(`/papers/${paperId}/podcast`));
    } catch (err) {
      setError(err.message);
    }
  }, [paperId]);

  useEffect(() => {
    load();
  }, [load]);

  // while the script is being written, check again every 3 seconds
  const status = podcast ? podcast.script_status : null;
  useEffect(() => {
    if (status !== "generating") return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [status, load]);

  const generate = async () => {
    setError("");
    setBusy(true);
    try {
      setPodcast(await api(`/papers/${paperId}/podcast/script`, { method: "POST" }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const approve = async () => {
    if (!window.confirm("Approve this script? After approval it cannot be regenerated.")) return;
    setError("");
    setBusy(true);
    try {
      setPodcast(await api(`/papers/${paperId}/podcast/script/approve`, { method: "POST" }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (!podcast) {
    return error ? <p style={{ color: "red" }}>{error}</p> : <p>Loading podcast...</p>;
  }

  return (
    <div style={{ marginTop: 24 }}>
      <h3>Podcast script</h3>
      {error && <p style={{ color: "red" }}>{error}</p>}

      {status === "none" && (
        <>
          <p>No script yet.</p>
          <button onClick={generate} disabled={busy}>Generate script</button>
        </>
      )}

      {status === "generating" && <p>Writing the script... this can take a minute.</p>}

      {status === "failed" && (
        <>
          <p style={{ color: "red" }}>Script generation failed: {podcast.error}</p>
          <button onClick={generate} disabled={busy}>Try again</button>
        </>
      )}

      {(status === "draft" || status === "approved") && (
        <>
          <textarea
            readOnly
            value={podcast.script || ""}
            rows={14}
            style={{ width: "100%", whiteSpace: "pre-wrap" }}
          />
          {status === "draft" && (
            <p>
              <button onClick={approve} disabled={busy}>Approve</button>{" "}
              <button onClick={generate} disabled={busy}>Regenerate</button>
            </p>
          )}
          {status === "approved" && (
            <>
              <p style={{ color: "green" }}>Script approved. The podcast can now be made.</p>
              <PodcastAudio paperId={paperId} />
            </>
          )}
        </>
      )}
    </div>
  );
}
