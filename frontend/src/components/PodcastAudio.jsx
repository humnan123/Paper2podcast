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

  // While generating, refresh every 3 seconds.
  useEffect(() => {
    if (status !== "generating") return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [status, load]);

  // Load the generated audio.
  useEffect(() => {
    if (status !== "ready") return undefined;

    let url = "";

    fetch(`${BASE}/papers/${paperId}/podcast/audio`, {
      headers: {
        Authorization: `Bearer ${localStorage.getItem("token")}`,
      },
    })
      .then((res) => {
        if (!res.ok) throw new Error("Could not load the audio.");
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
      setPodcast(
        await api(`/papers/${paperId}/podcast/audio`, {
          method: "POST",
        })
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  if (!podcast) {
    return error ? <p style={{ color: "red" }}>{error}</p> : null;
  }

  return (
    <div
      style={{
        marginTop: 20,
        padding: 20,
        border: "1px solid #ddd",
        borderRadius: 10,
        background: "#fff",
        boxShadow: "0 2px 8px rgba(0,0,0,0.08)",
      }}
    >
      <h3 style={{ marginTop: 0 }}>🎙️ Podcast Audio</h3>

      <p style={{ marginBottom: 16 }}>
        <strong>Status:</strong>{" "}
        {status === "none" && "⚪ Not generated"}
        {status === "generating" && "🟡 Generating"}
        {status === "ready" && "🟢 Ready"}
        {status === "failed" && "🔴 Failed"}
      </p>

      {error && (
        <p style={{ color: "red", marginBottom: 16 }}>
          {error}
        </p>
      )}

      {status === "none" && (
        <button onClick={generate} disabled={busy}>
          {busy ? "Generating..." : "Generate Audio"}
        </button>
      )}

      {status === "generating" && (
        <p>⏳ Generating podcast audio... Please wait.</p>
      )}

      {status === "failed" && (
        <>
          <p style={{ color: "red" }}>
            Audio generation failed.
            {podcast.audio_error && (
              <>
                <br />
                <small>{podcast.audio_error}</small>
              </>
            )}
          </p>

          <button onClick={generate} disabled={busy}>
            {busy ? "Retrying..." : "Try Again"}
          </button>
        </>
      )}

      {status === "ready" && (
        <>
          <p
            style={{
              color: "green",
              fontWeight: "bold",
              marginBottom: 10,
            }}
          >
            ✅ Audio generated successfully.
          </p>

          {audioUrl ? (
            <audio
              controls
              src={audioUrl}
              style={{
                width: "100%",
                marginTop: 8,
              }}
            />
          ) : (
            <p>Loading audio...</p>
          )}
        </>
      )}
    </div>
  );
}
