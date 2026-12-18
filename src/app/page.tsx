"use client";

import { useState, useEffect } from "react";
import {
  FileAudio,
  Film,
  Mic,
  SlidersHorizontal,
  Sparkles,
  ShieldCheck,
  RotateCcw,
  Clock,
  Layers,
  Wand2,
  AlertCircle,
} from "lucide-react";
import { TranscriptEditor, Segment } from "@/components/TranscriptEditor";
import { AudioFileUploader } from "@/components/AudioFileUploader";
import { VideoFileUploader } from "@/components/VideoFileUploader";
import { LiveMicrophoneTranscriber } from "@/components/LiveMicrophoneTranscriber";
import { AudioPlayerSync } from "@/components/AudioPlayerSync";
import { ExportModal } from "@/components/ExportModal";

export default function WorkspacePage() {
  const [activeTab, setActiveTab] = useState<"audio_file" | "video_file" | "live_microphone">("audio_file");
  const [currentSessionId, setCurrentSessionId] = useState<string | undefined>();
  const [transcriptTitle, setTranscriptTitle] = useState("Նոր սղագրություն");
  const [segments, setSegments] = useState<Segment[]>([]);
  const [interimText, setInterimText] = useState("");
  const [isLiveRecording, setIsLiveRecording] = useState(false);

  // Settings states
  const [armenianizationEnabled, setArmenianizationEnabled] = useState(true);
  const [punctuationEnabled, setPunctuationEnabled] = useState(true);
  const [llmEnabled, setLlmEnabled] = useState(true);
  const [activeModel, setActiveModel] = useState("facebook/seamless-m4t-v2-large");

  // Playback sync
  const [audioUrl, setAudioUrl] = useState<string | undefined>();
  const [playbackTime, setPlaybackTime] = useState(0);
  const [totalDuration, setTotalDuration] = useState(0);
  const [isExportModalOpen, setIsExportModalOpen] = useState(false);

  useEffect(() => {
    return () => {
      if (audioUrl && audioUrl.startsWith("blob:")) {
        URL.revokeObjectURL(audioUrl);
      }
    };
  }, [audioUrl]);

  // Restore active draft or session if exists
  useEffect(() => {
    const savedDraft = localStorage.getItem("barbar_current_draft");
    if (savedDraft) {
      try {
        const parsed = JSON.parse(savedDraft);
        if (parsed.segments && parsed.segments.length > 0) {
          setSegments(parsed.segments);
          setTranscriptTitle(parsed.title || "Պահպանված սևագիր");
          if (parsed.sessionId) setCurrentSessionId(parsed.sessionId);
        }
      } catch (e) {
        console.error("Draft restore error:", e);
      }
    }
    const savedSettings = localStorage.getItem("barbar_user_settings");
    if (savedSettings) {
      try {
        const parsedSettings = JSON.parse(savedSettings);
        if (parsedSettings.armenianization !== undefined) setArmenianizationEnabled(parsedSettings.armenianization);
        if (parsedSettings.punctuation !== undefined) setPunctuationEnabled(parsedSettings.punctuation);
        if (parsedSettings.llmEnabled !== undefined) setLlmEnabled(parsedSettings.llmEnabled);
      } catch (e) {
        console.error("Settings restore error:", e);
      }
    }
  }, []);

  // Auto-save draft locally every 3 seconds (FR-039 resilience)
  useEffect(() => {
    if (segments.length > 0) {
      localStorage.setItem(
        "barbar_current_draft",
        JSON.stringify({
          sessionId: currentSessionId,
          title: transcriptTitle,
          segments,
          updatedAt: Date.now(),
        })
      );
    }
  }, [segments, transcriptTitle, currentSessionId]);

  const handleTranscriptionComplete = (session: any, mediaUrl?: string) => {
    setCurrentSessionId(session.id);
    setTranscriptTitle(session.title || "Սղագրություն");
    setSegments(session.segments || []);
    setTotalDuration(session.durationSeconds || 0);
    setPlaybackTime(0);
    setAudioUrl(mediaUrl || session.sourceFileUrl);
  };

  const handleLiveSegmentFinalized = (segment: any) => {
    setSegments((prev) => [...prev, segment]);
  };

  const handleTranscriptionError = () => {
    setSegments([]);
    setInterimText("");
    setCurrentSessionId(undefined);
    setTotalDuration(0);
    setPlaybackTime(0);
    setAudioUrl(undefined);
    localStorage.removeItem("barbar_current_draft");
  };

  const handleSaveToHistory = async () => {
    if (!currentSessionId) {
      // Create session first
      const res = await fetch("/api/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: transcriptTitle,
          mode: activeTab,
          status: "completed",
          durationSeconds: totalDuration,
          modelIdentifier: activeModel,
          armenianizationEnabled,
          punctuationEnabled,
        }),
      });
      const data = await res.json();
      if (data.session) {
        setCurrentSessionId(data.session.id);
        // Append segments
        for (const seg of segments) {
          await fetch(`/api/sessions/${data.session.id}/segments`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(seg),
          });
        }
      }
    } else {
      // Update session title and segments
      await fetch(`/api/sessions/${currentSessionId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: transcriptTitle,
          hasUnsavedChanges: false,
        }),
      });
    }
  };

  const hasTimestamps = segments.length > 0 && segments.some((s) => s.endTime > 0);

  return (
    <div className="space-y-6">
      {/* Top Hero Card */}
      <div className="p-6 rounded-3xl bg-white dark:bg-zinc-900 border border-slate-200/80 dark:border-zinc-800/80 shadow-card flex flex-col lg:flex-row lg:items-center justify-between gap-5">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 mb-2.5 rounded-full bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-100 dark:border-emerald-800/40 text-xs leading-none text-emerald-700 dark:text-emerald-400">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse shrink-0" />
            <span className="font-medium">Հայերեն մոդել պատրաստ է</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-zinc-100">
            Հայերեն խոսքի սղագրում
          </h1>
          <p className="text-sm sm:text-base text-slate-500 dark:text-zinc-400 mt-1">
            Սղագրեք աուդիո ֆայլեր, առանձնացրեք խոսքը տեսանյութերից կամ թելադրեք կենդանի խոսափողով։
          </p>
        </div>

        {/* Quick Toggles: Armenianization, Punctuation & LLM Review */}
        <div className="flex flex-col items-start lg:items-end gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            {/* Armenianization Toggle (FR-031) */}
            <button
              onClick={() => setArmenianizationEnabled(!armenianizationEnabled)}
              className={`flex items-center gap-2 px-4 py-2 rounded-2xl text-sm font-medium border transition-all ${
                armenianizationEnabled
                  ? "bg-indigo-50/80 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border-indigo-200/80 dark:border-indigo-800/60 shadow-subtle"
                  : "bg-slate-50 dark:bg-zinc-800 text-slate-500 dark:text-zinc-400 border-slate-200 dark:border-zinc-700"
              }`}
              title="Համատեքստային հայերենացում (օր. meeting-ի -> հանդիպման)"
            >
              <Sparkles className="w-4 h-4 text-indigo-500" />
              <span>Հայերենացում՝ {armenianizationEnabled ? "Միացված" : "Անջատված"}</span>
            </button>

            {/* Punctuation Toggle */}
            <button
              onClick={() => setPunctuationEnabled(!punctuationEnabled)}
              className={`flex items-center gap-2 px-4 py-2 rounded-2xl text-sm font-medium border transition-all ${
                punctuationEnabled
                  ? "bg-indigo-50/80 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border-indigo-200/80 dark:border-indigo-800/60 shadow-subtle"
                  : "bg-slate-50 dark:bg-zinc-800 text-slate-500 dark:text-zinc-400 border-slate-200 dark:border-zinc-700"
              }`}
              title="Հայերեն վերջակետ (։) և կետադրություն"
            >
              <span className="font-bold text-base leading-none text-indigo-500">։</span>
              <span>Կետադրություն՝ {punctuationEnabled ? "Միացված" : "Անջատված"}</span>
            </button>

            {/* AI Punctuation & Final Review Toggle (Default: Gemini) */}
            <button
              onClick={() => setLlmEnabled(!llmEnabled)}
              className={`flex items-center gap-2 px-4 py-2 rounded-2xl text-sm font-medium border transition-all ${
                llmEnabled
                  ? "bg-amber-50/80 dark:bg-amber-950/50 text-amber-800 dark:text-amber-300 border-amber-200/80 dark:border-amber-800/60 shadow-subtle"
                  : "bg-slate-50 dark:bg-zinc-800 text-slate-500 dark:text-zinc-400 border-slate-200 dark:border-zinc-700"
              }`}
              title="AI կետադրություն և նախադասության վերջնական review"
            >
              <Wand2 className="w-4 h-4 text-amber-500" />
              <span>AI վերանայում՝ {llmEnabled ? "Միացված" : "Անջատված"}</span>
            </button>
          </div>

          <p className="flex items-center gap-1.5 text-xs text-amber-700/90 dark:text-amber-400/90">
            <AlertCircle className="w-3.5 h-3.5 flex-shrink-0" />
            <span>
              Նշում․ AI-ը բարելավում է կետադրությունն ու նախադասության վերջնական review-ն, բայց կարող է դանդաղեցնել սղագրումը։
            </span>
          </p>
        </div>
      </div>

      {/* Mode Selection Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <button
          onClick={() => setActiveTab("audio_file")}
          className={`text-left p-5 rounded-3xl border transition-all flex items-start gap-4 ${
            activeTab === "audio_file"
              ? "bg-white dark:bg-zinc-900 border-indigo-500 dark:border-indigo-500 ring-2 ring-indigo-500/20 shadow-card"
              : "bg-white/80 dark:bg-zinc-900/70 border-slate-200/80 dark:border-zinc-800/80 hover:border-indigo-300 dark:hover:border-zinc-700 hover:shadow-subtle"
          }`}
        >
          <div
            className={`w-12 h-12 rounded-2xl flex items-center justify-center flex-shrink-0 transition-colors ${
              activeTab === "audio_file"
                ? "bg-indigo-600 text-white shadow-sm"
                : "bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400"
            }`}
          >
            <FileAudio className="w-6 h-6" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                Աուդիո ֆայլ
              </h2>
              {activeTab === "audio_file" && (
                <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-300">
                  Ակտիվ
                </span>
              )}
            </div>
            <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
              Վերբեռնեք WAV, MP3, M4A, FLAC կամ OGG ֆայլեր
            </p>
          </div>
        </button>

        <button
          onClick={() => setActiveTab("video_file")}
          className={`text-left p-5 rounded-3xl border transition-all flex items-start gap-4 ${
            activeTab === "video_file"
              ? "bg-white dark:bg-zinc-900 border-indigo-500 dark:border-indigo-500 ring-2 ring-indigo-500/20 shadow-card"
              : "bg-white/80 dark:bg-zinc-900/70 border-slate-200/80 dark:border-zinc-800/80 hover:border-indigo-300 dark:hover:border-zinc-700 hover:shadow-subtle"
          }`}
        >
          <div
            className={`w-12 h-12 rounded-2xl flex items-center justify-center flex-shrink-0 transition-colors ${
              activeTab === "video_file"
                ? "bg-indigo-600 text-white shadow-sm"
                : "bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400"
            }`}
          >
            <Film className="w-6 h-6" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                Տեսանյութ
              </h2>
              {activeTab === "video_file" && (
                <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-300">
                  Ակտիվ
                </span>
              )}
            </div>
            <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
              Առանձնացրեք և սղագրեք խոսքը տեսանյութից
            </p>
          </div>
        </button>

        <button
          onClick={() => setActiveTab("live_microphone")}
          className={`text-left p-5 rounded-3xl border transition-all flex items-start gap-4 ${
            activeTab === "live_microphone"
              ? "bg-white dark:bg-zinc-900 border-indigo-500 dark:border-indigo-500 ring-2 ring-indigo-500/20 shadow-card"
              : "bg-white/80 dark:bg-zinc-900/70 border-slate-200/80 dark:border-zinc-800/80 hover:border-indigo-300 dark:hover:border-zinc-700 hover:shadow-subtle"
          }`}
        >
          <div
            className={`w-12 h-12 rounded-2xl flex items-center justify-center flex-shrink-0 transition-colors ${
              activeTab === "live_microphone"
                ? "bg-indigo-600 text-white shadow-sm"
                : "bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400"
            }`}
          >
            <Mic className="w-6 h-6" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900 dark:text-zinc-100">
                Կենդանի խոսք
              </h2>
              {activeTab === "live_microphone" && (
                <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-300">
                  Ակտիվ
                </span>
              )}
            </div>
            <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
              Թելադրեք ուղիղ խոսափողով՝ իրական ժամանակում
            </p>
          </div>
        </button>
      </div>

      {/* Mode Content Panel */}
      <div className="transition-all duration-200">
        {activeTab === "audio_file" && (
          <AudioFileUploader
            onTranscriptionComplete={handleTranscriptionComplete}
            onTranscriptionError={handleTranscriptionError}
            armenianizationEnabled={armenianizationEnabled}
            punctuationEnabled={punctuationEnabled}
            llmEnabled={llmEnabled}
            modelIdentifier={activeModel}
          />
        )}

        {activeTab === "video_file" && (
          <VideoFileUploader
            onTranscriptionComplete={handleTranscriptionComplete}
            onTranscriptionError={handleTranscriptionError}
            armenianizationEnabled={armenianizationEnabled}
            punctuationEnabled={punctuationEnabled}
            llmEnabled={llmEnabled}
            modelIdentifier={activeModel}
          />
        )}

        {activeTab === "live_microphone" && (
          <LiveMicrophoneTranscriber
            onSegmentFinalized={handleLiveSegmentFinalized}
            onInterimText={setInterimText}
            onRecordingStateChange={setIsLiveRecording}
            onTranscriptionError={handleTranscriptionError}
            armenianizationEnabled={armenianizationEnabled}
            punctuationEnabled={punctuationEnabled}
            llmEnabled={llmEnabled}
            modelIdentifier={activeModel}
          />
        )}
      </div>

      {/* Audio Playback Sync Bar (FR-042) */}
      {totalDuration > 0 && (
        <AudioPlayerSync
          audioUrl={audioUrl}
          duration={totalDuration}
          currentTime={playbackTime}
          onTimeUpdate={setPlaybackTime}
          onSeek={setPlaybackTime}
        />
      )}

      {/* Dominant Transcript Workspace (UI-002) */}
      <TranscriptEditor
        sessionId={currentSessionId}
        title={transcriptTitle}
        segments={segments}
        interimText={interimText}
        isLiveRecording={isLiveRecording}
        onTextChange={setSegments}
        onSave={handleSaveToHistory}
        onExportClick={() => setIsExportModalOpen(true)}
        onSeekAudio={setPlaybackTime}
        currentPlaybackTime={playbackTime}
      />

      {/* Export Modal */}
      <ExportModal
        isOpen={isExportModalOpen}
        onClose={() => setIsExportModalOpen(false)}
        sessionId={currentSessionId}
        hasTimestamps={hasTimestamps}
      />
    </div>
  );
}

