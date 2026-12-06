import { useCallback, useEffect, useState } from "react";
import { api } from "../api";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

// Chair: make the audio of an approved script and play it.
export default function PodcastAudio({ paperId }) {
  const [podcast, setPodcast] = useState(null);
  const [audioUrl, setAudioUrl] = useState("");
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

  const status = podcast ? podcast.audio_status : null;

  // while the audio is being made, check again every 3 seconds
  useEffect(() => {
    if (status !== "generating") return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [status, load]);

  // the audio route needs the login token, so fetch it and play it from a blob
  useEffect(() => {
    if (status !== "ready") return undefined;
    let url = "";
    fetch(`${BASE}/papers/${paperId}/podcast/audio`, {
      headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
    })
      .then((res) => {
        if (!res.ok) throw new Error("Could not load the audio");
        return res.blob();
      })
      .then((blob) => {
        url = URL.createObjectURL(blob);
        setAudioUrl(url);
      })
      .catch((err) => setError(err.message));
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [status, paperId]);

  const generate = async () => {
    setError("");
    setBusy(true);
    try {
      setPodcast(await api(`/papers/${paperId}/podcast/audio`, { method: "POST" }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (!podcast) return error ? <p style={{ color: "red" }}>{error}</p> : null;

  return (
    <div style={{ marginTop: 16 }}>
      <h3>Podcast audio</h3>
      {error && <p style={{ color: "red" }}>{error}</p>}

      {status === "none" && (
        <button onClick={generate} disabled={busy}>Generate audio</button>
      )}

      {status === "generating" && <p>Making the audio... this can take a minute or two.</p>}

      {status === "failed" && (
        <>
          <p style={{ color: "red" }}>Audio failed: {podcast.audio_error}</p>
          <button onClick={generate} disabled={busy}>
            Try again (continues where it stopped)
          </button>
        </>
      )}

      {status === "ready" &&
        (audioUrl ? (
          <audio controls src={audioUrl} style={{ width: "100%" }} />
        ) : (
          <p>Loading audio...</p>
        ))}
    </div>
  );
}
