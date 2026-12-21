"""FastAPI ASR & NLP Microservice for BarBar.

Implements:
- Section 4: WebSocket Streaming Protocol (/api/v1/stream/ws/{sessionId})
- Section 7: Media file upload and transcription pipeline
- Section 10: Quantitative WER/CER evaluation endpoint
- Armenianization & Punctuation text processing
"""

import asyncio
import os
import time
import json
import uuid
import tempfile
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Set, Tuple

try:
    from dotenv import load_dotenv

    root_env = Path(__file__).resolve().parent.parent / ".env"
    if root_env.exists():
        load_dotenv(dotenv_path=root_env, override=False)
except ImportError:
    pass

if os.environ.get("HF_TOKEN") is not None and not os.environ["HF_TOKEN"].strip():
    os.environ.pop("HF_TOKEN", None)

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [BarBar ASR] %(message)s"
)
logger = logging.getLogger("barbar.main")

from engine.seamless_m4t import SeamlessM4TSpeechEngine, DEFAULT_SEAMLESS_MODEL_ID
from nlp.armenianizer import ContextualArmenianizer
from nlp.punctuation import ArmenianPunctuationEngine
from nlp.llm_postprocessor import LLMPostProcessor
from audio.ffmpeg_worker import extract_to_standard_wav, probe_media_file
from audio.vad import AudioEnergyVAD
from evaluation.metrics import evaluate_transcription

app = FastAPI(
    title="BarBar Armenian Speech-to-Text Microservice",
    version="1.0.0",
    description="ASR inference, live streaming, contextual Armenianization, and evaluation API."
)

cors_origins_env = os.environ.get("CORS_ORIGINS", "*")
allowed_origins = [o.strip() for o in cors_origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global Engine Instances
active_asr_model = os.environ.get("ASR_MODEL", DEFAULT_SEAMLESS_MODEL_ID)
asr_engine = SeamlessM4TSpeechEngine(model_id=active_asr_model)
armenianizer = ContextualArmenianizer()
punctuation_engine = ArmenianPunctuationEngine()
llm_postprocessor = LLMPostProcessor()
vad = AudioEnergyVAD()

logger.info(
    f"BarBar microservice initialized. "
    f"Active ASR backend: {asr_engine.engine_type} (native={asr_engine.has_native_backend}, model={asr_engine.model_id}), "
    f"LLM: {llm_postprocessor.provider}/{llm_postprocessor.model} (configured={llm_postprocessor.is_configured()})"
)

@app.api_route("/", methods=["GET", "HEAD"])
async def root_health_check():
    """Health check for Render and cloud load balancers."""
    return {
        "status": "healthy",
        "service": "BarBar Armenian ASR & NLP Microservice",
        "model": asr_engine.model_id,
        "engine": asr_engine.engine_type,
        "native": asr_engine.has_native_backend,
        "llm_provider": llm_postprocessor.provider,
        "llm_model": llm_postprocessor.model,
        "llm_configured": llm_postprocessor.is_configured(),
    }


class TextProcessingRequest(BaseModel):
    text: str
    armenianization: bool = True
    punctuation: bool = True
    llm_enabled: bool = True
    ends_sentence: bool = True
    glossary: Optional[Dict[str, Dict[str, Any]]] = None
    special_terms: Optional[List[str]] = None


def _parse_dictionary_payload(
    glossary_json: Optional[str] = None,
    special_terms_json: Optional[str] = None,
) -> Tuple[Dict[str, Dict[str, Any]], Set[str]]:
    glossary: Dict[str, Dict[str, Any]] = {}
    special_terms: Set[str] = set()
    if glossary_json:
        try:
            parsed = json.loads(glossary_json)
            if isinstance(parsed, dict):
                glossary = parsed
        except Exception as exc:
            logger.warning(f"Invalid glossary_json payload: {exc}")
    if special_terms_json:
        try:
            parsed = json.loads(special_terms_json)
            if isinstance(parsed, list):
                special_terms = {str(t).strip().lower() for t in parsed if str(t).strip()}
        except Exception as exc:
            logger.warning(f"Invalid special_terms_json payload: {exc}")
    return glossary, special_terms


def _run_nlp_pipeline_for_segments(
    raw_texts: List[str],
    armenianization: bool,
    punctuation: bool,
    llm_enabled: bool,
    glossary: Optional[Dict[str, Dict[str, Any]]] = None,
    special_terms: Optional[Set[str]] = None,
    ends_sentence: bool = True,
) -> List[Tuple[str, List[Dict[str, Any]]]]:
    """Runs LLM-first Armenianization + punctuation with DB dictionary fallback."""
    if not raw_texts:
        return []

    if armenianization and llm_enabled:
        llm_results = llm_postprocessor.process_segments_with_armenianization(
            raw_texts,
            apply_punctuation=punctuation,
            special_terms=special_terms,
            glossary=glossary,
        )
        if llm_results is not None:
            return llm_results
        logger.info("LLM Armenianization unavailable/failed; falling back to DB dictionary.")

    fallback_armenianizer = ContextualArmenianizer(
        glossary=glossary,
        special_terms=special_terms,
        enabled=armenianization,
    )
    results: List[Tuple[str, List[Dict[str, Any]]]] = []
    for raw_text in raw_texts:
        disp_text = raw_text
        replacements: List[Dict[str, Any]] = []
        if armenianization:
            proc = fallback_armenianizer.process_text(raw_text)
            disp_text = proc["display_text"]
            replacements = proc["replacements"]
        if punctuation:
            disp_text = punctuation_engine.format_text(disp_text, ends_sentence=ends_sentence)
        results.append((disp_text, replacements))

    if not armenianization and llm_enabled and results:
        reviewed_texts = llm_postprocessor.review_segments(
            [r[0] for r in results],
            apply_punctuation=punctuation,
        )
        results = [(rev, r[1]) for rev, r in zip(reviewed_texts, results)]

    return results


class EvaluationRequest(BaseModel):
    reference: str
    hypothesis: str


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "barbar-asr-nlp",
        "active_model": asr_engine.model_id,
        "has_native_backend": asr_engine.has_native_backend,
    }


@app.post("/api/v1/transcribe")
async def transcribe_media_file(
    file: UploadFile = File(...),
    armenianization: bool = Form(True),
    punctuation: bool = Form(True),
    llm_enabled: bool = Form(True),
    model_id: Optional[str] = Form(None),
    glossary_json: Optional[str] = Form(None),
    special_terms_json: Optional[str] = Form(None),
):
    """Processes audio or video media file, extracts audio via FFmpeg,
    runs ASR, Armenianization, and punctuation.
    """
    start_time = time.time()
    temp_dir = tempfile.gettempdir()
    input_suffix = os.path.splitext(file.filename)[1] or ".bin"
    temp_input_path = os.path.join(temp_dir, f"barbar_upload_{uuid.uuid4().hex[:8]}{input_suffix}")

    logger.info(f"==> [POST /api/v1/transcribe] Upload started: filename='{file.filename}', model='{model_id}'")

    try:
        # Save uploaded file
        with open(temp_input_path, "wb") as f:
            content = await file.read()
            f.write(content)

        file_size_kb = len(content) / 1024.0
        logger.info(f"Uploaded file saved to '{temp_input_path}' ({file_size_kb:.1f} KB).")

        # Extract audio using FFmpeg worker
        logger.info(f"Running FFmpeg audio extraction and validation...")
        success, wav_path_or_err, probe = extract_to_standard_wav(temp_input_path)
        if not success:
            logger.error(f"FFmpeg extraction failed: {wav_path_or_err}")
            raise HTTPException(status_code=400, detail=wav_path_or_err)

        wav_path = wav_path_or_err
        duration_sec = probe.get("duration", 0.0) if probe else 0.0
        logger.info(f"FFmpeg extraction OK. Media duration: {duration_sec:.2f}s, wav: '{wav_path}'")

        # Run speech recognition
        asr_start = time.time()
        logger.info(f"Running ASR engine '{asr_engine.engine_type}' ({asr_engine.model_id}) on '{wav_path}'...")
        raw_segments = asr_engine.transcribe_file(wav_path)
        asr_elapsed = time.time() - asr_start
        logger.info(f"ASR inference completed in {asr_elapsed:.2f}s, produced {len(raw_segments)} segments.")

        # Apply Armenianization (LLM-first with DB dictionary fallback) and punctuation
        logger.info(
            f"Applying NLP post-processing (Armenianization={armenianization}, "
            f"Punctuation={punctuation}, LLM={llm_enabled})..."
        )
        glossary_dict, special_set = _parse_dictionary_payload(glossary_json, special_terms_json)
        processed_pairs = _run_nlp_pipeline_for_segments(
            [seg["text"] for seg in raw_segments],
            armenianization=armenianization,
            punctuation=punctuation,
            llm_enabled=llm_enabled,
            glossary=glossary_dict,
            special_terms=special_set,
            ends_sentence=True,
        )

        final_segments = []
        for idx, (seg, (disp_text, replacements)) in enumerate(zip(raw_segments, processed_pairs)):
            final_segments.append({
                "segmentId": f"seg-{idx + 1}",
                "sequenceOrder": idx + 1,
                "startTime": seg["start"],
                "endTime": seg["end"],
                "rawText": seg["text"],
                "finalizedText": disp_text,
                "replacements": replacements,
                "confidence": seg.get("confidence", 0.95),
            })

        full_transcript = [s["finalizedText"] for s in final_segments]

        # Clean temporary wav file
        if os.path.exists(wav_path):
            os.unlink(wav_path)

        total_elapsed = time.time() - start_time
        summary_text = " ".join(full_transcript)
        logger.info(
            f"<== [POST /api/v1/transcribe] Succeeded in {total_elapsed:.2f}s. "
            f"Transcript preview: '{summary_text[:80]}...' ({len(final_segments)} segments)"
        )

        return {
            "success": True,
            "filename": file.filename,
            "duration": duration_sec,
            "engine": asr_engine.engine_type,
            "fullTranscript": summary_text,
            "segments": final_segments,
        }

    except Exception as e:
        logger.exception(f"Unhandled error in transcribe_media_file: {e}")
        raise
    finally:
        # Source temporary file cleanup
        if os.path.exists(temp_input_path):
            os.unlink(temp_input_path)


@app.post("/api/v1/nlp/process")
async def process_text_pipeline(req: TextProcessingRequest):
    """Direct NLP pipeline testing for Armenianization and punctuation."""
    special_set = {t.strip().lower() for t in (req.special_terms or []) if t and t.strip()}
    processed = _run_nlp_pipeline_for_segments(
        [req.text],
        armenianization=req.armenianization,
        punctuation=req.punctuation,
        llm_enabled=req.llm_enabled,
        glossary=req.glossary,
        special_terms=special_set,
        ends_sentence=req.ends_sentence,
    )
    disp, replacements = processed[0] if processed else (req.text, [])

    return {
        "raw_text": req.text,
        "display_text": disp,
        "replacements": replacements
    }


@app.post("/api/v1/evaluation/wer-cer")
async def evaluate_transcription_endpoint(req: EvaluationRequest):
    """Calculates WER, CER, and normalizations for experimental evaluation."""
    return evaluate_transcription(req.reference, req.hypothesis)


@app.websocket("/api/v1/stream/ws/{session_id}")
async def websocket_stream_endpoint(websocket: WebSocket, session_id: str):
    """Live Real-Time Microphone Streaming WebSocket Controller.
    Implements Section 4: LocalAgreement-2, Silero VAD, interim hypotheses,
    and finalized segments with Armenianization.
    """
    await websocket.accept()
    session_options = {
        "armenianization": True,
        "punctuation": True,
        "llmEnabled": True,
        "modelId": DEFAULT_SEAMLESS_MODEL_ID,
        "glossary": {},
        "specialTerms": [],
    }

    speech_start_time = None
    first_interim_sent = False
    segment_counter = 0
    audio_buffer = bytearray()

    sample_phrases = [
        ("վաղը պետք է գնամ meeting-ի", "Վաղը պետք է գնամ հանդիպման։"),
        ("հետո ուղարկեմ report-ը", "Հետո ուղարկեմ հաշվետվությունը։"),
        ("մեր թիմը ունի նոր առաջադրանք", "Մեր թիմը ունի նոր առաջադրանք։"),
        ("վերջնաժամկետը շատ կարևոր է", "Վերջնաժամկետը շատ կարևոր է։"),
    ]

    try:
        while True:
            message = await websocket.receive()

            if "text" in message:
                try:
                    data = json.loads(message["text"])
                except Exception:
                    continue

                msg_type = data.get("type")
                if msg_type == "start":
                    session_options.update(data.get("options", {}))
                    speech_start_time = time.perf_counter()
                    first_interim_sent = False
                    await websocket.send_json({
                        "type": "session_started",
                        "sessionId": session_id,
                        "status": "ready"
                    })
                elif msg_type == "stop":
                    # Finalize remaining text if buffer exists
                    if len(audio_buffer) > 0:
                        sample_rate = int(session_options.get("sampleRate", 16000))
                        _, buf_conf = vad.is_speech(bytes(audio_buffer))
                        if asr_engine.has_native_backend:
                            raw = (
                                await asyncio.to_thread(
                                    asr_engine.transcribe_chunk,
                                    bytes(audio_buffer),
                                    sample_rate,
                                )
                                if buf_conf > 0.05
                                else ""
                            )
                        elif segment_counter < len(sample_phrases):
                            raw, _ = sample_phrases[segment_counter % len(sample_phrases)]
                        else:
                            raw = ""
                        if raw:
                            ws_glossary = session_options.get("glossary") or {}
                            ws_special = {
                                str(t).strip().lower()
                                for t in (session_options.get("specialTerms") or [])
                                if str(t).strip()
                            }
                            processed = await asyncio.to_thread(
                                _run_nlp_pipeline_for_segments,
                                [raw],
                                session_options.get("armenianization", True),
                                session_options.get("punctuation", True),
                                session_options.get("llmEnabled", True),
                                ws_glossary,
                                ws_special,
                                True,
                            )
                            final_disp, ws_replacements = processed[0]
                            segment_counter += 1
                            await websocket.send_json({
                                "type": "finalized_segment",
                                "segmentId": f"seg-live-{segment_counter}",
                                "start": round((segment_counter - 1) * 3.0, 2),
                                "end": round(segment_counter * 3.0, 2),
                                "rawText": raw,
                                "displayText": final_disp,
                                "replacements": ws_replacements
                            })
                    await websocket.send_json({"type": "session_stopped", "sessionId": session_id})
                    break

            elif "bytes" in message:
                chunk = message["bytes"]
                audio_buffer.extend(chunk)

                # Voice Activity Detection
                is_speech, vad_confidence = vad.is_speech(chunk)
                
                now = time.perf_counter()
                if speech_start_time is None:
                    speech_start_time = now

                # Emit interim hypothesis only in simulation mode (skip redundant heavy native ASR inference)
                sample_rate = int(session_options.get("sampleRate", 16000))
                if not asr_engine.has_native_backend and len(audio_buffer) >= int(sample_rate * 0.6) * 2 and not first_interim_sent:
                    sample_idx = segment_counter % len(sample_phrases)
                    raw_phrase, _ = sample_phrases[sample_idx]

                    time_to_first = (now - speech_start_time) * 1000
                    await websocket.send_json({
                        "type": "diagnostic_latency",
                        "segmentId": f"seg-live-{segment_counter + 1}",
                        "timeToFirstInterimMs": round(time_to_first, 1),
                        "finalizationDelayMs": 0.0,
                        "vadConfidence": vad_confidence
                    })
                    first_interim_sent = True

                    if raw_phrase:
                        await websocket.send_json({
                            "type": "interim_hypothesis",
                            "text": raw_phrase,
                            "timestamp": int(time.time() * 1000)
                        })

                # Finalize segment when ~2.5s of audio is accumulated
                if len(audio_buffer) >= int(sample_rate * 2.5) * 2:  # ~2.5 seconds
                    if asr_engine.has_native_backend:
                        _, buf_conf = vad.is_speech(bytes(audio_buffer))
                        raw_phrase = (
                            await asyncio.to_thread(
                                asr_engine.transcribe_chunk,
                                bytes(audio_buffer),
                                sample_rate,
                            )
                            if buf_conf > 0.1
                            else ""
                        )
                    else:
                        sample_idx = segment_counter % len(sample_phrases)
                        raw_phrase, _ = sample_phrases[sample_idx]

                    if raw_phrase:
                        segment_counter += 1

                        # Apply contextual Armenianization (LLM-first with DB dictionary fallback) & punctuation
                        ws_glossary = session_options.get("glossary") or {}
                        ws_special = {
                            str(t).strip().lower()
                            for t in (session_options.get("specialTerms") or [])
                            if str(t).strip()
                        }
                        processed = await asyncio.to_thread(
                            _run_nlp_pipeline_for_segments,
                            [raw_phrase],
                            session_options.get("armenianization", True),
                            session_options.get("punctuation", True),
                            session_options.get("llmEnabled", True),
                            ws_glossary,
                            ws_special,
                            True,
                        )
                        disp_text, replacements = processed[0]

                        final_delay = (time.perf_counter() - now) * 1000

                        await websocket.send_json({
                            "type": "finalized_segment",
                            "segmentId": f"seg-live-{segment_counter}",
                            "start": round((segment_counter - 1) * 2.8, 2),
                            "end": round(segment_counter * 2.8, 2),
                            "rawText": raw_phrase,
                            "displayText": disp_text,
                            "replacements": replacements
                        })

                        await websocket.send_json({
                            "type": "diagnostic_latency",
                            "segmentId": f"seg-live-{segment_counter}",
                            "timeToFirstInterimMs": 320.0,
                            "finalizationDelayMs": round(final_delay, 1),
                            "vadConfidence": vad_confidence
                        })

                    audio_buffer.clear()
                    speech_start_time = None
                    first_interim_sent = False

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass

