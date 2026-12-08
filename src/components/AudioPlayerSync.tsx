"use client";

import { useState, useRef, useEffect } from "react";
import { Play, Pause, Square, Volume2, VolumeX, RotateCcw } from "lucide-react";

interface AudioPlayerSyncProps {
  audioUrl?: string;
  duration?: number;
  currentTime: number;
  onTimeUpdate: (time: number) => void;
  onSeek: (time: number) => void;
}

export function AudioPlayerSync({
  audioUrl,
  duration = 0,
  currentTime,
  onTimeUpdate,
  onSeek,
}: AudioPlayerSyncProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [mediaDuration, setMediaDuration] = useState(duration);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    setMediaDuration(duration);
  }, [duration]);

  useEffect(() => {
    if (audioRef.current && audioUrl) {
      audioRef.current.src = audioUrl;
      audioRef.current.load();
      setIsPlaying(false);
    }
  }, [audioUrl]);

  // Sync external seeks (e.g. clicking a segment timestamp in TranscriptEditor)
  useEffect(() => {
    if (audioRef.current && Math.abs(audioRef.current.currentTime - currentTime) > 0.35) {
      audioRef.current.currentTime = currentTime;
    }
  }, [currentTime]);

  const togglePlay = () => {
    if (!audioRef.current || !audioUrl) return;
    if (isPlaying) {
      audioRef.current.pause();
    } else {
      audioRef.current.play().catch((err) => {
        console.error("Audio playback failed:", err);
        setIsPlaying(false);
      });
    }
  };

  const handleStop = () => {
    if (!audioRef.current) return;
    audioRef.current.pause();
    audioRef.current.currentTime = 0;
    setIsPlaying(false);
    onTimeUpdate(0);
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const time = parseFloat(e.target.value);
    if (audioRef.current) {
      audioRef.current.currentTime = time;
    }
    onSeek(time);
  };

  const formatSec = (s: number) => {
    const mins = Math.floor(s / 60);
    const secs = Math.floor(s % 60);
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  };

  return (
    <div className="flex items-center gap-3 px-4 py-2.5 bg-slate-50/80 dark:bg-zinc-900/60 rounded-2xl border border-slate-200/60 dark:border-zinc-800/60 text-xs">
      {audioUrl && (
        <audio
          ref={audioRef}
          preload="metadata"
          onLoadedMetadata={() => {
            if (audioRef.current && isFinite(audioRef.current.duration) && audioRef.current.duration > 0) {
              setMediaDuration(audioRef.current.duration);
            }
          }}
          onPlay={() => setIsPlaying(true)}
          onPause={() => setIsPlaying(false)}
          onTimeUpdate={() => audioRef.current && onTimeUpdate(audioRef.current.currentTime)}
          onEnded={() => setIsPlaying(false)}
        />
      )}

      {/* Play/Pause */}
      <button
        type="button"
        onClick={togglePlay}
        disabled={!audioUrl}
        className="w-8 h-8 rounded-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 disabled:cursor-not-allowed text-white flex items-center justify-center shadow-sm transition-all active:scale-95"
        title={
          !audioUrl
            ? "Աուդիո ֆայլը հասանելի չէ նվագարկման համար"
            : isPlaying
            ? "Դադար (Pause)"
            : "Նվագարկել (Play)"
        }
      >
        {isPlaying ? <Pause className="w-3.5 h-3.5 fill-current" /> : <Play className="w-3.5 h-3.5 fill-current ml-0.5" />}
      </button>

      <button
        onClick={handleStop}
        className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-zinc-300 hover:bg-slate-200/50 dark:hover:bg-zinc-800 transition-colors"
        title="Կանգնեցնել (Stop)"
      >
        <Square className="w-3.5 h-3.5" />
      </button>

      {/* Current Time / Duration */}
      <span className="font-mono text-[11px] text-slate-500 dark:text-zinc-400 min-w-[70px]">
        {formatSec(currentTime)} / {formatSec(mediaDuration)}
      </span>

      {/* Progress Slider */}
      <div className="flex-1 flex items-center">
        <input
          type="range"
          min={0}
          max={mediaDuration || 100}
          step={0.1}
          value={currentTime}
          onChange={handleSeek}
          disabled={!audioUrl}
          className="w-full h-1 bg-slate-200 dark:bg-zinc-700 rounded-lg appearance-none cursor-pointer accent-indigo-600 disabled:opacity-40"
        />
      </div>

      {/* Mute Toggle */}
      <button
        onClick={() => {
          if (audioRef.current) {
            audioRef.current.muted = !isMuted;
            setIsMuted(!isMuted);
          }
        }}
        className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-zinc-300 transition-colors"
      >
        {isMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
      </button>
    </div>
  );
}

