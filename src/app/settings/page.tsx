"use client";

import { useState, useEffect } from "react";
import {
  Settings,
  Mic,
  Sparkles,
  Cpu,
  Save,
  Check,
  User,
  Mail,
} from "lucide-react";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { useAuth } from "@/context/AuthContext";

function SettingsContent() {
  const { user, updateUserSettings } = useAuth();
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedDevice, setSelectedDevice] = useState("");
  const [activeModel, setActiveModel] = useState("facebook/seamless-m4t-v2-large");
  const [armenianization, setArmenianization] = useState(true);
  const [punctuation, setPunctuation] = useState(true);
  const [llmEnabled, setLlmEnabled] = useState(true);
  const [includeBom, setIncludeBom] = useState(true);
  const [saveLiveAudio, setSaveLiveAudio] = useState(false);
  const [pauseThreshold, setPauseThreshold] = useState("1.8");
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    // Load audio devices
    if (navigator.mediaDevices?.enumerateDevices) {
      navigator.mediaDevices.enumerateDevices().then((devs) => {
        const audioInputs = devs.filter((d) => d.kind === "audioinput");
        setDevices(audioInputs);
        if (audioInputs.length > 0 && !selectedDevice) {
          setSelectedDevice(audioInputs[0].deviceId);
        }
      });
    }

    // Load saved settings from user profile or localStorage
    const saved = localStorage.getItem("barbar_user_settings");
    const parsedLocal = saved ? JSON.parse(saved) : {};
    const merged = { ...parsedLocal, ...(user?.settings || {}) };

    if (merged.activeModel && merged.activeModel === "facebook/seamless-m4t-v2-large") {
      setActiveModel(merged.activeModel);
    } else {
      setActiveModel("facebook/seamless-m4t-v2-large");
    }
    if (merged.armenianization !== undefined) setArmenianization(merged.armenianization);
    if (merged.punctuation !== undefined) setPunctuation(merged.punctuation);
    if (merged.llmEnabled !== undefined) setLlmEnabled(merged.llmEnabled);
    if (merged.includeBom !== undefined) setIncludeBom(merged.includeBom);
    if (merged.saveLiveAudio !== undefined) setSaveLiveAudio(merged.saveLiveAudio);
    if (merged.pauseThreshold) setPauseThreshold(merged.pauseThreshold);
    if (merged.selectedDevice) setSelectedDevice(merged.selectedDevice);
  }, [user]);

  const handleSave = async () => {
    const settings = {
      activeModel,
      armenianization,
      punctuation,
      llmEnabled,
      includeBom,
      saveLiveAudio,
      pauseThreshold,
      selectedDevice,
    };
    await updateUserSettings(settings);
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2000);
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      {/* Header Card */}
      <div className="p-6 rounded-3xl bg-white dark:bg-zinc-900 border border-slate-200/80 dark:border-zinc-800/80 shadow-card flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-zinc-100 flex items-center gap-2.5">
            <Settings className="w-6 h-6 text-indigo-600" />
            Համակարգի կարգավորումներ
          </h1>
          <p className="text-sm text-slate-500 dark:text-zinc-400 mt-1">
            Կառավարեք խոսափողի, սղագրման մոդելների և տեքստային մշակման պարամետրերը (UI-005, UI-006)։
          </p>
        </div>

        <button
          onClick={handleSave}
          className="flex items-center gap-2 px-5 py-2.5 rounded-2xl text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-500 shadow-sm transition-all active:scale-95"
        >
          {savedNotice ? <Check className="w-4 h-4 text-emerald-300" /> : <Save className="w-4 h-4" />}
          <span>{savedNotice ? "Պահպանվեց" : "Պահպանել կարգավորումները"}</span>
        </button>
      </div>

      <div className="grid grid-cols-1 gap-5">
        {/* 0. Authenticated User Profile */}
        {user && (
          <div className="p-6 bg-white dark:bg-zinc-900 rounded-3xl border border-slate-200/80 dark:border-zinc-800/80 shadow-card flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-3.5">
              <div className="w-12 h-12 rounded-2xl bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-100 dark:border-indigo-800/50 flex items-center justify-center">
                <User className="w-6 h-6 text-indigo-600 dark:text-indigo-400" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-slate-800 dark:text-zinc-100">
                  {user.fullName}
                </h2>
                <p className="text-sm text-slate-500 dark:text-zinc-400 flex items-center gap-1.5">
                  <Mail className="w-3.5 h-3.5" />
                  <span>{user.email}</span>
                </p>
              </div>
            </div>
            <span className="text-xs px-3.5 py-1.5 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400 border border-emerald-200/60 dark:border-emerald-800/40 font-medium self-start sm:self-center">
              Անհատական հաշիվն ակտիվ է
            </span>
          </div>
        )}

        {/* 1. Hardware & Microphone */}
        <div className="p-6 bg-white dark:bg-zinc-900 rounded-3xl border border-slate-200/80 dark:border-zinc-800/80 shadow-card space-y-4">
          <h2 className="text-base font-semibold text-slate-800 dark:text-zinc-200 flex items-center gap-2">
            <Mic className="w-5 h-5 text-indigo-500" />
            Խոսափողի կարգավորումներ (UI-005)
          </h2>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-600 dark:text-zinc-400">
              Մուտքային ձայնային սարք (Microphone Device)՝
            </label>
            <select
              value={selectedDevice}
              onChange={(e) => setSelectedDevice(e.target.value)}
              className="w-full text-sm py-2.5 px-3.5 rounded-xl bg-slate-50 dark:bg-zinc-800 border border-slate-200 dark:border-zinc-700 text-slate-800 dark:text-zinc-200 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            >
              {devices.map((d, i) => (
                <option key={d.deviceId || i} value={d.deviceId}>
                  {d.label || `Խոսափող ${i + 1}`}
                </option>
              ))}
              {devices.length === 0 && <option value="">Լռելյայն խոսափող</option>}
            </select>
          </div>

          <label className="flex items-center gap-2.5 pt-1 text-sm text-slate-700 dark:text-zinc-300 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={saveLiveAudio}
              onChange={(e) => setSaveLiveAudio(e.target.checked)}
              className="rounded text-indigo-600 focus:ring-indigo-500"
            />
            <span>Պահպանել կենդանի խոսքի աուդիո ձայնագրությունը տեղային պահոցում (default: off)</span>
          </label>
        </div>

        {/* 2. Speech Recognition Model Selection */}
        <div className="p-6 bg-white dark:bg-zinc-900 rounded-3xl border border-slate-200/80 dark:border-zinc-800/80 shadow-card space-y-4">
          <h2 className="text-base font-semibold text-slate-800 dark:text-zinc-200 flex items-center gap-2">
            <Cpu className="w-5 h-5 text-indigo-500" />
            Հայերեն ճանաչման մոդել (FR-027, UI-006)
          </h2>

          <div className="space-y-2">
            <label className="text-sm font-medium text-slate-600 dark:text-zinc-400">
              Ակտիվ ASR մոդել (Hugging Face Repository ID)՝
            </label>
            <select
              value={activeModel}
              onChange={(e) => setActiveModel(e.target.value)}
              className="w-full text-sm py-2.5 px-3.5 rounded-xl bg-slate-50 dark:bg-zinc-800 border border-slate-200 dark:border-zinc-700 text-slate-800 dark:text-zinc-200 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            >
              <option value="facebook/seamless-m4t-v2-large">
                facebook/seamless-m4t-v2-large (Meta SeamlessM4T v2 Large — Հայերեն ASR)
              </option>
            </select>
          </div>
        </div>

        {/* 3. Text Processing & Armenianization */}
        <div className="p-6 bg-white dark:bg-zinc-900 rounded-3xl border border-slate-200/80 dark:border-zinc-800/80 shadow-card space-y-4">
          <h2 className="text-base font-semibold text-slate-800 dark:text-zinc-200 flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-indigo-500" />
            Տեքստային մշակում և հայերենացում
          </h2>

          <div className="space-y-3">
            <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-zinc-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={armenianization}
                onChange={(e) => setArmenianization(e.target.checked)}
                className="rounded text-indigo-600 focus:ring-indigo-500"
              />
              <span>
                <strong>Համատեքստային հայերենացում (Contextual Armenianization)</strong> — փոխառյալ բառերը փոխարինել հայերեն համարժեքներով (FR-029)
              </span>
            </label>

            <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-zinc-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={punctuation}
                onChange={(e) => setPunctuation(e.target.checked)}
                className="rounded text-indigo-600 focus:ring-indigo-500"
              />
              <span>
                <strong>Ինքնաշխատ կետադրություն</strong> — կետերը փոխարինել հայերեն վերջակետով (։), կատարել մեծատառերի ուղղում (FR-034)
              </span>
            </label>

            <div className="space-y-1">
              <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-zinc-300 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={llmEnabled}
                  onChange={(e) => setLlmEnabled(e.target.checked)}
                  className="rounded text-indigo-600 focus:ring-indigo-500"
                />
                <span>
                  <strong>LLM կետադրություն և վերջնական review (Default՝ Gemini)</strong> — բարելավում է կետադրությունը և ուղղում նախադասության վերջնական տեսքը
                </span>
              </label>
              <p className="pl-6 text-xs text-amber-700 dark:text-amber-400">
                Նշում․ LLM-ի միացումը կարող է դանդաղեցնել սղագրումը։
              </p>
            </div>

            <label className="flex items-center gap-2.5 text-sm text-slate-700 dark:text-zinc-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={includeBom}
                onChange={(e) => setIncludeBom(e.target.checked)}
                className="rounded text-indigo-600 focus:ring-indigo-500"
              />
              <span>
                <strong>TXT Byte Order Mark (BOM)</strong> — UTF-8 ֆայլերում ավելացնել BOM նշանը Windows-ի ճիշտ աշխատանքի համար (A-013)
              </span>
            </label>

            <div className="pt-2 flex items-center gap-3">
              <label className="text-sm text-slate-600 dark:text-zinc-400">
                Պարբերությունների դադարի շեմ (վայրկյան)՝
              </label>
              <input
                type="number"
                step="0.1"
                min="0.5"
                max="10.0"
                value={pauseThreshold}
                onChange={(e) => setPauseThreshold(e.target.value)}
                className="w-24 text-sm py-2 px-3 rounded-xl bg-slate-50 dark:bg-zinc-800 border border-slate-200 dark:border-zinc-700 text-slate-800 dark:text-zinc-200 font-mono"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  return (
    <ProtectedRoute sectionName="Կարգավորումներ">
      <SettingsContent />
    </ProtectedRoute>
  );
}
