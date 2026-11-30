import { useEffect, useRef, useState } from "react";
import type { Character } from "../types";

const VOLUME = 0.35;
/** Played while no character is selected (the room itself). */
const ROOM_BGM = "/bgm/living-room.mp3";
const FADE_MS = 900;
const MUTE_KEY = "living-room.bgm.muted";

function readMuted() {
  try {
    return localStorage.getItem(MUTE_KEY) === "1";
  } catch {
    return false;
  }
}

/**
 * Ramps an element's volume to `to`, cancelling any ramp already running on it. Uses a
 * timer rather than requestAnimationFrame, which stops while the window is hidden.
 */
function fade(el: HTMLAudioElement, to: number, done?: () => void) {
  const anyEl = el as HTMLAudioElement & { _fade?: ReturnType<typeof setInterval> };
  if (anyEl._fade) clearInterval(anyEl._fade);
  const from = el.volume;
  const start = performance.now();
  anyEl._fade = setInterval(() => {
    const t = Math.min(1, (performance.now() - start) / FADE_MS);
    el.volume = from + (to - from) * t;
    if (t >= 1) {
      clearInterval(anyEl._fade);
      anyEl._fade = undefined;
      done?.();
    }
  }, 40);
}

/**
 * Background music: the room has its own track while nobody is selected; selecting a
 * character crossfades to her `bgm` track, and closing her chat crossfades back. All
 * tracks loop. Music played from a chat audio card ducks the BGM until it pauses.
 * Mute is remembered.
 */
export function BgmPlayer({ character }: { character: Character | undefined }) {
  const [muted, setMuted] = useState(readMuted);
  const current = useRef<HTMLAudioElement | null>(null);
  const src = character ? character.bgm || ROOM_BGM : ROOM_BGM;
  const ducked = useRef(false);
  const target = () => (muted || ducked.current ? 0 : VOLUME);
  const targetRef = useRef(target);
  targetRef.current = target;
  const targetMuted = useRef(muted);
  targetMuted.current = muted;

  // One element per track, so going back to a track (e.g. the room's after a chat
  // closes) resumes it where it was instead of starting over.
  const tracks = useRef(new Map<string, HTMLAudioElement>());

  // Crossfade to a new track.
  useEffect(() => {
    const old = current.current;
    if (old && old.dataset.src === src) return;
    let el = tracks.current.get(src);
    if (!el) {
      el = new Audio(src);
      el.dataset.src = src;
      el.dataset.bgm = "1";
      el.loop = true;
      el.volume = 0;
      tracks.current.set(src, el);
    }
    current.current = el;
    const start = (): Promise<void> =>
      el!.play().then(
        // Still loading when another character was picked: stay silent.
        () => (current.current === el ? fade(el!, targetRef.current()) : el!.pause()),
        () => {
          // Autoplay blocked: start on the next user gesture.
          const retry = () => {
            if (current.current === el && !targetMuted.current) start();
          };
          window.addEventListener("pointerdown", retry, { once: true });
        },
      );
    if (!muted) start();
    if (old) fade(old, 0, () => old.pause());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [src]);

  // Mute / unmute.
  useEffect(() => {
    try {
      localStorage.setItem(MUTE_KEY, muted ? "1" : "0");
    } catch {}
    const el = current.current;
    if (!el) return;
    if (muted) fade(el, 0, () => el.pause());
    else el.play().then(() => current.current === el && fade(el, targetRef.current()), () => {});
  }, [muted]);

  // Duck while another <audio> (a song card in the chat) is playing.
  useEffect(() => {
    const others = new Set<HTMLMediaElement>();
    const update = () => {
      ducked.current = others.size > 0;
      const el = current.current;
      if (el && !el.paused) fade(el, targetRef.current());
    };
    const onPlay = (e: Event) => {
      const m = e.target as HTMLMediaElement;
      if (!(m instanceof HTMLMediaElement) || m.dataset.bgm) return;
      others.add(m);
      update();
    };
    const onStop = (e: Event) => {
      if (others.delete(e.target as HTMLMediaElement)) update();
    };
    document.addEventListener("play", onPlay, true);
    document.addEventListener("pause", onStop, true);
    document.addEventListener("ended", onStop, true);
    document.addEventListener("emptied", onStop, true);
    return () => {
      document.removeEventListener("play", onPlay, true);
      document.removeEventListener("pause", onStop, true);
      document.removeEventListener("ended", onStop, true);
      document.removeEventListener("emptied", onStop, true);
    };
  }, []);

  // Stop everything on unmount.
  useEffect(() => () => tracks.current.forEach((t) => t.pause()), []);

  return (
    <button
      className={`icon-btn glass bgm-btn ${muted ? "muted" : ""}`}
      title={muted ? "打开背景音乐" : "静音背景音乐"}
      aria-label={muted ? "打开背景音乐" : "静音背景音乐"}
      aria-pressed={muted}
      onClick={() => setMuted((m) => !m)}
    >
      {muted ? "🔇" : "🔊"}
    </button>
  );
}
