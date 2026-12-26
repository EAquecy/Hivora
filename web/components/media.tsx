"use client";

import { useRef, useState } from "react";
import type { Media } from "@/lib/types";
import { length } from "@/lib/words";
import { Icon } from "./icons";

/** A steady decorative pattern for each sound. It is not measured from the audio. */
function bars(seed: string) {
  let n = [...seed].reduce((sum, c) => (sum * 31 + c.charCodeAt(0)) >>> 0, 7);
  return Array.from({ length: 42 }, () => {
    n = (n * 1103515245 + 12345) >>> 0;
    return 18 + ((n >>> 16) % 82);
  });
}

export function Sound({ media, title, by, eyebrow = "Sound" }: { media: Media; title: string; by: string; eyebrow?: string }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [failed, setFailed] = useState(false);
  const total = media.duration ?? 0;
  const pattern = bars(media.id);
  return (
    <div className="sound">
      <div className="eyebrow">{eyebrow}</div>
      <strong>{title}</strong>
      <div className="row" style={{ flexWrap: "nowrap" }}>
        <button
          type="button"
          className="play"
          aria-label={playing ? "Pause" : "Play"}
          onClick={() => (playing ? audio.current?.pause() : audio.current?.play().catch(() => setFailed(true)))}
        >
          <Icon name={playing ? "pause" : "play"} />
        </button>
        <div className="track">
          <div className="bars" aria-hidden="true">
            {pattern.map((height, i) => (
              <i key={i} className={total && i / pattern.length < time / total ? "on" : ""} style={{ height: `${height}%` }} />
            ))}
          </div>
          <input
            type="range" min={0} max={total || 1} step={0.1} value={time} aria-label="Position"
            aria-valuetext={`${length(time)} of ${length(total)}`}
            onChange={(event) => {
              const next = Number(event.target.value);
              setTime(next);
              if (audio.current) audio.current.currentTime = next;
            }}
          />
        </div>
      </div>
      <div className="between small"><span>{by}</span><span>{length(playing || time ? time : total)}</span></div>
      {failed && <span className="small">This browser cannot play this sound.</span>}
      <audio
        ref={audio} src={media.url} preload="none"
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
        onEnded={() => setTime(0)} onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
      />
    </div>
  );
}

export function MediaView({ media, title, by, eyebrow }: { media: Media; title: string; by: string; eyebrow?: string }) {
  if (media.kind === "audio") return <Sound media={media} title={title} by={by} eyebrow={eyebrow} />;
  if (media.kind === "video") return <video className="picture" src={media.url} controls preload="metadata" playsInline aria-label={title} />;
  // eslint-disable-next-line @next/next/no-img-element -- private files are served only by the API
  return <img className="picture" src={media.url} alt={title} loading="lazy" />;
}
