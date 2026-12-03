import os
import sys
import time

def _log_sub(step: str):
    try:
        app_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        log_path = os.path.join(app_dir, "startup_trace.log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [sub_extractor] {step}\n")
            f.flush()
    except Exception:
        pass

_log_sub("Start sub_extractor.py module execution")
import re
import tempfile
from typing import List, Dict, Callable, Optional, Any

_log_sub("Importing ffmpeg_helper...")
import ffmpeg_helper
_log_sub("ffmpeg_helper imported successfully.")

_log_sub("Importing KhmerTranslator...")
from translator import KhmerTranslator
_log_sub("KhmerTranslator imported successfully.")


def split_words_into_utterances(
    words,
    full_text_fallback: str,
    seg_start: float,
    seg_end: float
) -> List[Dict]:
    """
    Returns natural, complete character dialogue segments.
    Anchors start and end times to the exact word timestamps spoken by the actor.
    Preserves complete grammatical sentences and never chops at commas or minor pauses,
    preventing fragmented 0.4s lines and audio overlapping.
    """
    if not words or len(words) == 0:
        clean = full_text_fallback.strip()
        if clean:
            dur = seg_end - seg_start
            if dur <= 0:
                seg_end = seg_start + 0.5
            return [{
                "start": round(seg_start, 3),
                "end": round(seg_end, 3),
                "text": clean
            }]
        return []

    utterances = []
    current_words = []

    def flush_utterance():
        if not current_words:
            return

        # Concatenate words properly (handles space-separated languages and CJK scripts)
        u_text = "".join([w.word for w in current_words]).strip()
        if " " not in u_text and len(current_words) > 1:
            u_text = " ".join([w.word.strip() for w in current_words]).strip()

        u_start = current_words[0].start
        u_end = current_words[-1].end

        if u_end <= u_start:
            u_end = u_start + 0.5

        if u_text:
            utterances.append({
                "start": round(max(0.0, u_start), 3),
                "end": round(u_end, 3),
                "text": u_text
            })
        current_words.clear()

    total_words = len(words)
    for i, w in enumerate(words):
        current_words.append(w)
        if i < total_words - 1:
            next_w = words[i + 1]
            gap = next_w.start - w.end
            w_text = w.word.strip()

            # Flush immediately on terminal punctuation (. ? ! 。 ！ ？ ។ ; ；)
            has_term = any(w_text.endswith(p) for p in ['.', '?', '!', '。', '！', '？', '។', ';', '；'])
            # Don't flush on common English abbreviations like Mr. or Mrs.
            is_abbrev = w_text.lower() in ['mr.', 'mrs.', 'ms.', 'dr.', 'prof.', 'sr.', 'jr.', 'st.', 'no.']

            # Flush condition:
            # 1. Any terminal punctuation (even if gap is 0.000s in Whisper word stream)
            # 2. Any genuine pause gap >= 0.35s
            # 3. Maximum length safeguard: if sentence is >= 14 words and slight pause gap >= 0.15s
            if (has_term and not is_abbrev) or gap >= 0.35 or (len(current_words) >= 14 and gap >= 0.15):
                flush_utterance()
        else:
            flush_utterance()

    return utterances


def detect_gender_from_audio(audio, sr: int = 16000, prev_gender: str = "male") -> tuple:
    """
    Detects speaker gender ('male' / 'female') and fundamental frequency (F0)
    using librosa.yin with hysteresis smoothing to prevent erratic gender flips.
    """
    if audio is None or len(audio) < int(sr * 0.12):
        return (prev_gender, 120.0 if prev_gender == "male" else 180.0)

    try:
        import numpy as np
        import librosa
        
        # Ensure float32 for librosa
        audio_f32 = audio.astype(np.float32)
        if np.max(np.abs(audio_f32)) > 1.0:
            audio_f32 = audio_f32 / 32768.0

        # YIN algorithm is extremely accurate for fundamental frequency
        # fmin=75Hz, fmax=300Hz covers both male and female typical ranges
        f0 = librosa.yin(audio_f32, fmin=75.0, fmax=300.0, sr=sr)
        
        # Filter valid pitches
        valid_pitches = f0[(f0 > 80.0) & (f0 < 280.0)]
        
        if len(valid_pitches) < 2:
            return (prev_gender, 120.0 if prev_gender == "male" else 180.0)
            
        median_pitch = float(np.median(valid_pitches))
        
        # Hysteresis smoothing: female >= 178Hz, male <= 150Hz, retain prev_gender in between
        if median_pitch >= 178.0:
            gender = "female"
        elif median_pitch <= 150.0:
            gender = "male"
        else:
            gender = prev_gender
        return (gender, median_pitch)
        
    except Exception as e:
        # Fallback to the old autocorrelation method if librosa fails
        try:
            import numpy as np
            max_samples = min(len(audio), int(sr * 1.2))
            audio_slice = audio[:max_samples]

            frame_len = int(sr * 0.05)   # 50ms frame
            hop_len = int(sr * 0.025)    # 25ms hop
            min_lag = int(sr / 340)
            max_lag = int(sr / 70)

            pitches = []
            for start in range(0, len(audio_slice) - frame_len, hop_len):
                frame = audio_slice[start:start + frame_len]
                frame = frame - np.mean(frame)
                energy = np.sum(frame ** 2)
                if energy < 1e-4:
                    continue
                
                corr = np.correlate(frame, frame, mode="full")
                corr = corr[len(corr) // 2:]
                if max_lag >= len(corr):
                    continue
                    
                peak_offset = np.argmax(corr[min_lag:max_lag])
                peak_lag = min_lag + peak_offset
                
                if corr[0] > 0 and corr[peak_lag] / corr[0] > 0.30:
                    f0 = sr / float(peak_lag)
                    pitches.append(f0)
                    if len(pitches) >= 15:
                        break

            if pitches:
                median_pitch = float(np.median(pitches))
                gender = "female" if median_pitch >= 165.0 else "male"
                return (gender, median_pitch)
        except Exception:
            pass

        import traceback
        try:
            with open("error_log.txt", "a") as f:
                f.write(f"Pitch Error: {e}\n{traceback.format_exc()}\n")
        except: 
            pass
        return ("male", 120.0)


def align_segments_with_vad(segments: List[Dict], audio_data, sample_rate: int = 16000) -> List[Dict]:
    """
    Snaps subtitle start timestamps to the exact millisecond when the human voice begins,
    eliminating premature speech caused by intro music, silence, or Whisper starting at 0.0s.
    """
    if not segments or audio_data is None or len(audio_data) < int(sample_rate * 0.5):
        return segments

    try:
        from faster_whisper.vad import get_speech_timestamps, VadOptions
        import numpy as np

        if len(audio_data.shape) > 1:
            audio_mono = np.mean(audio_data, axis=1)
        else:
            audio_mono = audio_data

        audio_f32 = audio_mono.astype(np.float32)
        vad_opts = VadOptions(
            threshold=0.5,
            min_speech_duration_ms=250,
            min_silence_duration_ms=400,
            speech_pad_ms=100
        )
        vad_chunks = get_speech_timestamps(audio_f32, vad_opts)
        if not vad_chunks:
            return segments

        vad_intervals = [
            (c['start'] / float(sample_rate), c['end'] / float(sample_rate))
            for c in vad_chunks
        ]

        # 1. Correct the very first segment if it starts too early on frame 0 (whisper 0.0s artifact)
        first_vad_start = vad_intervals[0][0]
        if segments[0].get("start", 0.0) < 0.3 and first_vad_start >= 0.5:
            orig_s = segments[0].get("start", 0.0)
            segments[0]["start"] = round(first_vad_start, 3)
            _log_sub(f"[VAD Align] Corrected segment 0 start from {orig_s}s to exact speech onset: {first_vad_start:.3f}s")

    except Exception as e:
        _log_sub(f"[VAD Align Error] {e}")

    return segments


def detect_audio_onset_fast(video_path: str) -> float:
    """
    Fast helper to detect when speech actually starts in a video (within the first 15s).
    """
    try:
        import soundfile as sf
        import numpy as np
        import tempfile
        from faster_whisper.vad import get_speech_timestamps, VadOptions

        tmp_wav = os.path.join(tempfile.gettempdir(), f"onset_chk_{int(time.time()*1000)}.wav")
        ffmpeg_helper.extract_audio(video_path, tmp_wav)
        if not os.path.exists(tmp_wav):
            return 0.0

        audio, sr = sf.read(tmp_wav)
        try:
            os.remove(tmp_wav)
        except Exception:
            pass

        if len(audio.shape) > 1:
            audio = np.mean(audio, axis=1)

        # Check first 20s
        slice_20s = audio[:sr * 20].astype(np.float32)
        vad_opts = VadOptions(threshold=0.5, min_speech_duration_ms=250, min_silence_duration_ms=400, speech_pad_ms=100)
        chunks = get_speech_timestamps(slice_20s, vad_opts)
        if chunks:
            return round(chunks[0]['start'] / float(sr), 3)
    except Exception:
        pass
    return 0.0


class SubtitleExtractor:
    def __init__(
        self,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        voice_key: str = "auto_gender"
    ):
        ffmpeg_helper.setup_ffmpeg_environment()
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.voice_key = voice_key.lower() if voice_key else "auto_gender"
        self._model = None
        self.is_cancelled = False

    @staticmethod
    def get_model_download_root() -> str:
        """
        Determines the safest directory to load or download Whisper models.
        Supports bundled / local offline models/ directory first, then persistent AppData.
        Prevents crashes caused by non-ASCII/Khmer Windows usernames or permission issues.
        """
        # 1. Check local models/ directory next to executable or script (for offline packages)
        app_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
        local_models = os.path.join(app_dir, "models")
        if os.path.isdir(local_models):
            return local_models

        # 2. Check _internal/models if bundled
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            internal_models = os.path.join(sys._MEIPASS, "models")
            if os.path.isdir(internal_models):
                return internal_models

        # 3. Persistent AppData fallback
        app_data = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
        safe_cache = os.path.join(app_data, "KhmerAIDubbingStudio", "models")
        try:
            os.makedirs(safe_cache, exist_ok=True)
            return safe_cache
        except Exception:
            return os.path.expanduser("~/.cache/huggingface/hub")

    def get_model(self) -> Any:
        if self._model is None:
            os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
            os.environ["CT2_CUDA_ALLOCATOR"] = "cub_caching"
            os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
            os.environ["OMP_WAIT_POLICY"] = "PASSIVE"
            os.environ["KMP_BLOCKTIME"] = "0"
            from faster_whisper import WhisperModel
            threads = max(1, min(4, os.cpu_count() or 4))
            cache_dir = self.get_model_download_root()
            app_dir = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))

            # Priority 1: Check for direct offline model folder (e.g. models/base containing model.bin)
            candidate_dirs = [
                os.path.join(cache_dir, self.model_size),
                os.path.join(app_dir, "models", self.model_size),
                os.path.join(app_dir, "_internal", "models", self.model_size),
                os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", self.model_size)
            ]
            if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
                candidate_dirs.append(os.path.join(sys._MEIPASS, "models", self.model_size))

            offline_path = None
            for d in candidate_dirs:
                if os.path.isdir(d) and (os.path.isfile(os.path.join(d, "model.bin")) or os.path.isfile(os.path.join(d, "model.safetensors"))):
                    offline_path = os.path.abspath(d)
                    break

            if offline_path:
                _log_sub(f"Loading Whisper model 100% OFFLINE from local directory: {offline_path}")
                self._model = WhisperModel(
                    offline_path,
                    device=self.device,
                    compute_type=self.compute_type,
                    cpu_threads=threads,
                    num_workers=1,
                    local_files_only=True
                )
            else:
                _log_sub(f"Loading/downloading Whisper model '{self.model_size}' into cache: {cache_dir}")
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                    cpu_threads=threads,
                    num_workers=1,
                    download_root=cache_dir
                )
            _log_sub("Whisper model loaded successfully into memory.")
        return self._model

    def cancel(self):
        self.is_cancelled = True
        self.cleanup()

    def cleanup(self):
        """Immediately unloads WhisperModel and frees heavy memory buffers."""
        if hasattr(self, '_model') and self._model is not None:
            try:
                del self._model
            except Exception:
                pass
            self._model = None
        import gc
        gc.collect()

    def process_video(
        self,
        video_path: str,
        target_lang: str = "km",
        translation_engine: str = "gemini",
        gemini_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        progress_callback: Optional[Callable[[str, float], None]] = None,
        segment_callback: Optional[Callable[[Dict], None]] = None
    ) -> List[Dict]:
        """
        Extracts audio, transcribes complete natural sentences with word-level precision,
        and translates them into fluent, meaningful Khmer at maximum processing speed.
        """
        self.is_cancelled = False
        _log_sub(f"process_video called for: {video_path}")

        # Security Deep Coupling: Verify genuine license/trial before transcription
        import license_manager
        license_manager.verify_drm_authorization("ការទាញយក Subtitle (Audio Transcription)")

        if not os.path.exists(video_path):
            raise FileNotFoundError(f"រកមិនឃើញវីដេអូ: {video_path}")

        # Step 1: Extract Audio
        if progress_callback:
            progress_callback("កំពុងស្រង់សំឡេងចេញពីវីដេអូ (Extracting Audio)...", 0.05)

        with tempfile.TemporaryDirectory() as tmp_dir:
            wav_path = os.path.join(tmp_dir, "extracted_audio.wav")
            _log_sub(f"Extracting audio to temporary wav: {wav_path}")
            ffmpeg_helper.extract_audio(video_path, wav_path)
            _log_sub("Audio extraction complete.")

            if self.is_cancelled:
                return []

            # Read audio data for speaker pitch & gender detection
            audio_data = None
            sample_rate = 16000
            try:
                import soundfile as sf
                audio_data, sample_rate = sf.read(wav_path, dtype="float32")
            except Exception as e:
                _log_sub(f"soundfile note: {e}")

            # Step 2: Load Model & Transcribe with word timestamps
            if progress_callback:
                progress_callback(f"កំពុងដំណើរការ Whisper Turbo ({self.model_size}) ចាប់ពាក្យតាមនាទី...", 0.15)

            raw_segments = []
            detected_lang = "auto"
            total_duration = 1.0
            
            use_local_model = True
            fallback_chunk_idx = 0
            transcription_segments = []
            transcription_words = []
            chunk_duration_s = 300

            if self.model_size == "groq":
                _log_sub("Using Groq API for fast transcription.")
                groq_keys = []
                if groq_api_key:
                    if isinstance(groq_api_key, list):
                        for k in groq_api_key:
                            groq_keys.extend([x.strip() for x in re.split(r'[,;\n\r\t]+', str(k)) if x.strip()])
                    else:
                        groq_keys = [x.strip() for x in re.split(r'[,;\n\r\t]+', str(groq_api_key)) if x.strip()]

                if not groq_keys:
                    if progress_callback:
                        progress_callback("គ្មាន Groq API Key! ប្ដូរមកប្រើម៉ាស៊ីន Local វិញ...", 0.16)
                    self.model_size = "base"
                    use_local_model = True
                else:
                    try:
                        from groq import Groq
                        import time
                        import soundfile as sf
                        groq_key_idx = 0
                        client = Groq(api_key=groq_keys[groq_key_idx])
                        
                        chunk_duration_s = 300  # 5 minutes
                        chunk_samples = chunk_duration_s * sample_rate
                        total_samples = len(audio_data) if audio_data is not None else 0
                        
                        if total_samples == 0:
                            raise ValueError("មិនមានទិន្នន័យសំឡេង (No audio data) សម្រាប់ការកាត់ Chunk")
                            
                        use_local_model = False
                        
                        chunks = []
                        min_samples = int(0.1 * sample_rate)
                        import numpy as np
                        for i in range(0, total_samples, chunk_samples):
                            chunk_data = audio_data[i:i + chunk_samples]
                            if len(chunk_data) < min_samples and chunks:
                                chunks[-1] = np.concatenate((chunks[-1], chunk_data))
                            else:
                                chunks.append(chunk_data)
                            
                        # transcription_segments is defined earlier
                        
                        for i, chunk in enumerate(chunks):
                            if use_local_model:
                                break
                                
                            chunk_start_time = i * chunk_duration_s
                            chunk_path = os.path.join(tmp_dir, f"chunk_{i}.wav")
                            sf.write(chunk_path, chunk, sample_rate, subtype='PCM_16')
                            
                            max_retries = max(4, len(groq_keys) * 2)
                            for attempt in range(max_retries):
                                if self.is_cancelled:
                                    return []
                                try:
                                    if progress_callback:
                                        progress_callback(f"កំពុងបញ្ជូនវីដេអូទៅ Groq (វគ្គទី {i+1}/{len(chunks)})...", 0.15 + (i / len(chunks)) * 0.10)
                                    
                                    with open(chunk_path, "rb") as f:
                                        transcription = client.audio.transcriptions.create(
                                            file=(os.path.basename(chunk_path), f.read()),
                                            model="whisper-large-v3",
                                            prompt="",
                                            response_format="verbose_json",
                                            timestamp_granularities=["word", "segment"],
                                            temperature=0.0
                                        )
                                    
                                    if i == 0:
                                        detected_lang = getattr(transcription, "language", "en")
                                        if not isinstance(detected_lang, str):
                                            detected_lang = "en"
                                            
                                    segments_data = getattr(transcription, "segments", None)
                                    if segments_data is None and isinstance(transcription, dict):
                                        segments_data = transcription.get("segments")
                                        
                                    if segments_data:
                                        for seg in segments_data:
                                            if isinstance(seg, dict):
                                                seg["start"] = seg.get("start", 0.0) + chunk_start_time
                                                seg["end"] = seg.get("end", 0.0) + chunk_start_time
                                                transcription_segments.append(seg)
                                            else:
                                                transcription_segments.append({
                                                    "start": getattr(seg, "start", 0.0) + chunk_start_time,
                                                    "end": getattr(seg, "end", 0.0) + chunk_start_time,
                                                    "text": getattr(seg, "text", "")
                                                })
                                    
                                    words_data = getattr(transcription, "words", None)
                                    if words_data is None and isinstance(transcription, dict):
                                        words_data = transcription.get("words")
                                    if words_data:
                                        for w in words_data:
                                            if isinstance(w, dict):
                                                w_s = w.get("start", 0.0) + chunk_start_time
                                                w_e = w.get("end", 0.0) + chunk_start_time
                                                w_txt = w.get("word", "")
                                            else:
                                                w_s = getattr(w, "start", 0.0) + chunk_start_time
                                                w_e = getattr(w, "end", 0.0) + chunk_start_time
                                                w_txt = getattr(w, "word", "")
                                            transcription_words.append({
                                                "start": w_s,
                                                "end": w_e,
                                                "word": w_txt
                                            })

                                    use_local_model = False
                                    
                                    # Delay between chunks to avoid RPM rate limits
                                    if i < len(chunks) - 1:
                                        time.sleep(3)
                                        
                                    break # Success, break retry loop
                                    
                                except Exception as e:
                                    err_str = str(e).lower()
                                    _log_sub(f"Groq API Error on chunk {i}, attempt {attempt+1}: {e}")
                                    is_rate_limit = any(k in err_str for k in ["429", "rate", "limit", "exhausted", "quota"])
                                    is_auth_error = any(k in err_str for k in ["400", "401", "403", "invalid_api_key"])
                                    
                                    # If rate limited or auth issue and multiple keys exist, rotate key immediately!
                                    if (is_rate_limit or is_auth_error) and len(groq_keys) > 1:
                                        prev_idx = groq_key_idx
                                        groq_key_idx = (groq_key_idx + 1) % len(groq_keys)
                                        client = Groq(api_key=groq_keys[groq_key_idx])
                                        if progress_callback:
                                            progress_callback(f"🔄 Groq Key {prev_idx+1} អស់ Limit! បានប្ដូរទៅ Key ទី {groq_key_idx+1}/{len(groq_keys)}...", 0.15)
                                        time.sleep(1.0)
                                        continue

                                    if is_rate_limit:
                                        wait_time = 5 * (attempt + 1)
                                        if progress_callback:
                                            progress_callback(f"Groq Rate Limit (រង់ចាំ {wait_time}s មុនសាកល្បងម្ដងទៀត)...", 0.15)
                                        time.sleep(wait_time)
                                        if attempt == max_retries - 1:
                                            if progress_callback:
                                                progress_callback("Groq អស់ Limit! កំពុងបន្តដោយប្រើម៉ាស៊ីន Local...", 0.16)
                                            self.model_size = "base"
                                            use_local_model = True
                                            fallback_chunk_idx = i
                                            break
                                    else:
                                        if progress_callback:
                                            progress_callback("Groq មានបញ្ហា! កំពុងបន្តដោយប្រើម៉ាស៊ីន Local...", 0.16)
                                        self.model_size = "base"
                                        use_local_model = True
                                        fallback_chunk_idx = i
                                        break # Break retry loop on non-rate-limit errors
                        
                    except ImportError:
                        if progress_callback:
                            progress_callback("មិនមាន library groq ឫ soundfile! កំពុងប្ដូរមកម៉ាស៊ីន Local...", 0.16)
                        self.model_size = "base"
                        use_local_model = True
                    except Exception as e:
                        _log_sub(f"Groq setup Error: {e}")
                        if progress_callback:
                            progress_callback(f"Groq បរាជ័យ! កំពុងប្ដូរមកប្រើម៉ាស៊ីន Local (Base)...", 0.16)
                        self.model_size = "base"
                        use_local_model = True
                
                if self.is_cancelled:
                    return []
                    
                # High-precision word-level utterance splitting for Groq Whisper
                if len(transcription_words) > 0:
                    from collections import namedtuple
                    Word = namedtuple('Word', ['start', 'end', 'word'])
                    word_objs = [Word(w["start"], w["end"], w["word"]) for w in transcription_words]
                    groq_utterances = split_words_into_utterances(
                        word_objs,
                        full_text_fallback="",
                        seg_start=word_objs[0].start if word_objs else 0.0,
                        seg_end=word_objs[-1].end if word_objs else 1.0
                    )
                    last_detected_gender = "male"
                    for u in groq_utterances:
                        if self.voice_key in ("auto_gender", "auto"):
                            gender = last_detected_gender
                            pitch_f0 = 120.0 if gender == "male" else 180.0
                            if audio_data is not None and len(audio_data) > 0:
                                s_idx = max(0, int(u["start"] * sample_rate))
                                e_idx = min(len(audio_data), int(u["end"] * sample_rate))
                                if e_idx > s_idx:
                                    clip = audio_data[s_idx:e_idx]
                                    gender, pitch_f0 = detect_gender_from_audio(clip, sample_rate, prev_gender=last_detected_gender)
                                    last_detected_gender = gender
                        else:
                            gender = "female" if self.voice_key == "sreymom" else "male"
                            pitch_f0 = 165.0 if gender == "female" else 120.0

                        u["speaker"] = gender
                        u["voice"] = "sreymom" if gender == "female" else "piseth"
                        u["pitch"] = round(pitch_f0, 1)
                        raw_segments.append(u)

                        if progress_callback:
                            pct = 0.20 + (min(u["end"] / 600.0, 1.0) * 0.45)
                            actor_sym = "👩" if gender == "female" else "👨"
                            progress_callback(f"កំពុងសម្គាល់សំឡេង ({actor_sym} {detected_lang}): {u['text'][:32]}...", pct)
                elif len(transcription_segments) > 0:
                    last_detected_gender = "male"
                    for seg in transcription_segments:
                        if isinstance(seg, dict):
                            s_start = seg.get("start", 0.0)
                            s_end = seg.get("end", s_start + 1.0)
                            s_text = seg.get("text", "").strip()
                        else:
                            s_start = getattr(seg, "start", 0.0)
                            s_end = getattr(seg, "end", s_start + 1.0)
                            s_text = getattr(seg, "text", "").strip()
                            
                        if not s_text:
                            continue
                            
                        # Use gender/pitch detection or preset voice
                        if self.voice_key in ("auto_gender", "auto"):
                            gender = last_detected_gender
                            pitch_f0 = 120.0 if gender == "male" else 180.0
                            if audio_data is not None and len(audio_data) > 0:
                                s_idx = max(0, int(s_start * sample_rate))
                                e_idx = min(len(audio_data), int(s_end * sample_rate))
                                if e_idx > s_idx:
                                    clip = audio_data[s_idx:e_idx]
                                    gender, pitch_f0 = detect_gender_from_audio(clip, sample_rate, prev_gender=last_detected_gender)
                                    last_detected_gender = gender
                        else:
                            gender = "female" if self.voice_key == "sreymom" else "male"
                            pitch_f0 = 165.0 if gender == "female" else 120.0
                                
                        u = {
                            "start": round(s_start, 3),
                            "end": round(s_end, 3),
                            "text": s_text,
                            "speaker": gender,
                            "voice": "sreymom" if gender == "female" else "piseth",
                            "pitch": round(pitch_f0, 1)
                        }
                        raw_segments.append(u)
                        
                        if progress_callback:
                            pct = 0.20 + (min(s_end / 600.0, 1.0) * 0.45) # Estimate 10min max for progress
                            actor_sym = "👩" if gender == "female" else "👨"
                            progress_callback(f"កំពុងសម្គាល់សំឡេង ({actor_sym} {detected_lang}): {s_text[:32]}...", pct)
            
            if use_local_model:
                model = self.get_model()

                if self.is_cancelled:
                    return []

                local_wav_path = wav_path
                time_offset = 0.0
                
                # If Groq failed midway, slice the remaining audio to process locally
                if fallback_chunk_idx > 0 and audio_data is not None:
                    import soundfile as sf
                    time_offset = fallback_chunk_idx * chunk_duration_s
                    remaining_audio = audio_data[int(time_offset * sample_rate):]
                    local_wav_path = os.path.join(tmp_dir, "fallback_remaining.wav")
                    sf.write(local_wav_path, remaining_audio, sample_rate, subtype='PCM_16')
                    _log_sub(f"Resuming local transcription from chunk {fallback_chunk_idx} ({time_offset}s)")

                # High-precision Voice Activity Detection (Silero VAD) to eliminate silence/music and snap timestamps to exact speech
                segments_generator, info = model.transcribe(
                    local_wav_path,
                    beam_size=2,
                    best_of=2,
                    without_timestamps=False,
                    word_timestamps=True,
                    vad_filter=True,
                    vad_parameters=dict(
                        threshold=0.35,
                        min_speech_duration_ms=100,
                        min_silence_duration_ms=350,
                        speech_pad_ms=150
                    ),
                    hallucination_silence_threshold=None,
                    repetition_penalty=1.1,
                    condition_on_previous_text=False,
                    temperature=0.0
                )

                total_duration = info.duration if info.duration > 0 else 1.0
                detected_lang = getattr(info, "language", "auto")

                last_detected_gender = "male"
                for seg in segments_generator:
                    if self.is_cancelled:
                        return []

                    # Split words into character-level dialogue utterances
                    utterances = split_words_into_utterances(
                        words=getattr(seg, "words", None),
                        full_text_fallback=seg.text,
                        seg_start=seg.start,
                        seg_end=seg.end
                    ) or []

                    for u in utterances:
                        if time_offset > 0:
                            u["start"] += time_offset
                            u["end"] += time_offset
                        # Detect speaker gender (male / female) from voice pitch or preset voice
                        if self.voice_key in ("auto_gender", "auto"):
                            if audio_data is not None and len(audio_data) > 0:
                                s_idx = max(0, int(u["start"] * sample_rate))
                                e_idx = min(len(audio_data), int(u["end"] * sample_rate))
                                if e_idx > s_idx:
                                    clip = audio_data[s_idx:e_idx]
                                    gender, pitch_f0 = detect_gender_from_audio(clip, sample_rate, prev_gender=last_detected_gender)
                                    last_detected_gender = gender
                                    u["speaker"] = gender
                                    u["voice"] = "sreymom" if gender == "female" else "piseth"
                                    u["pitch"] = round(pitch_f0, 1)
                                else:
                                    u["speaker"] = last_detected_gender
                                    u["voice"] = "sreymom" if last_detected_gender == "female" else "piseth"
                                    u["pitch"] = 120.0 if last_detected_gender == "male" else 180.0
                            else:
                                u["speaker"] = last_detected_gender
                                u["voice"] = "sreymom" if last_detected_gender == "female" else "piseth"
                                u["pitch"] = 120.0 if last_detected_gender == "male" else 180.0
                        else:
                            u["speaker"] = "female" if self.voice_key == "sreymom" else "male"
                            u["voice"] = self.voice_key
                            u["pitch"] = 165.0 if u["speaker"] == "female" else 120.0

                        raw_segments.append(u)

                    # Update progress
                    current_time = seg.end
                    pct = 0.15 + (current_time / total_duration) * 0.50
                    pct = min(pct, 0.65)
                    preview = utterances[-1]["text"] if utterances else seg.text.strip()
                    actor_sym = "👩" if utterances and utterances[-1].get("speaker") == "female" else "👨"
                    if progress_callback:
                        progress_callback(f"កំពុងសម្គាល់សំឡេង ({actor_sym} {detected_lang}): {preview[:32]}...", pct)

            if self.is_cancelled:
                return []

            if not raw_segments:
                if progress_callback:
                    progress_callback("មិនមានសំឡេងនិយាយនៅក្នុងវីដេអូឡើយ (No speech detected)", 1.0)
                return []

            _log_sub(f"Speech transcription yielded {len(raw_segments)} raw utterances.")

            # High-Precision VAD Alignment: Snap timestamps to exact human speech onset
            raw_segments = align_segments_with_vad(raw_segments, audio_data, sample_rate)

            # Immediately release massive audio buffer and local Whisper model from RAM before translation
            del audio_data
            audio_data = None
            if hasattr(self, '_model') and self._model is not None:
                del self._model
                self._model = None
            import gc
            gc.collect()

            # Step 4: High-Quality Meaningful Translation to Khmer
            total_segs = len(raw_segments)
            engine_name = "Gemini AI"
            _log_sub(f"Starting translation using {engine_name} for {total_segs} segments...")
            if progress_callback:
                progress_callback(f"កំពុងបកប្រែជាភាសាខ្មែរតាមអត្ថន័យ ({engine_name} - {total_segs} ឃ្លា)...", 0.70)

            translator = KhmerTranslator(
                target_lang=target_lang,
                source_lang="auto",
                engine=translation_engine,
                gemini_api_key=gemini_api_key
            )

            final_segments = []
            # Filter non-verbal hallucinations like [music], (applause), ♪ from Whisper before translating
            texts_to_translate = []
            for s in raw_segments:
                clean_t = re.sub(r'\[[A-Za-z\s]+\]|\([A-Za-z\s]+\)|[♪♫]+', '', s["text"]).strip()
                texts_to_translate.append(clean_t if clean_t else s["text"])

            def on_trans_progress(curr_idx: int, total_count: int, orig: str, km: str):
                if self.is_cancelled:
                    return
                if curr_idx == -1: # Special status update from translation engine (e.g., waiting for server)
                    if progress_callback:
                        progress_callback(f"⚠️ {km}", 0.70)
                    return
                ref_seg = raw_segments[curr_idx - 1]
                seg_dict = {
                    "index": curr_idx,
                    "start": ref_seg["start"],
                    "end": ref_seg["end"],
                    "speaker": ref_seg.get("speaker", "male"),
                    "voice": ref_seg.get("voice", "piseth"),
                    "pitch": ref_seg.get("pitch", 120.0),
                    "text": orig,
                    "khmer": km
                }
                if segment_callback:
                    segment_callback(seg_dict)

                pct = 0.70 + (curr_idx / total_count) * 0.28
                actor_sym = "👩" if seg_dict["speaker"] == "female" else "👨"
                if progress_callback:
                    progress_callback(f"កំពុងបកប្រែ [{curr_idx}/{total_count}] ({actor_sym}): {km[:30]}", pct)

            speaker_hints = [s.get("speaker", "") for s in raw_segments]
            translated_list = translator.translate_segments(
                texts_to_translate,
                batch_size=28,
                progress_callback=on_trans_progress,
                speakers=speaker_hints
            )

            for idx, ref_seg in enumerate(raw_segments):
                km_text = translated_list[idx] if idx < len(translated_list) else ref_seg.get("text", "")
                final_segments.append({
                    "index": idx + 1,
                    "start": ref_seg["start"],
                    "end": ref_seg["end"],
                    "speaker": ref_seg.get("speaker", "male"),
                    "voice": ref_seg.get("voice", "piseth"),
                    "pitch": ref_seg.get("pitch", 120.0),
                    "text": ref_seg["text"],
                    "khmer": km_text
                })

            # Sort strictly by start timestamp to ensure 100% video timeline accuracy
            final_segments.sort(key=lambda s: s["start"])
            for i, s in enumerate(final_segments):
                s["index"] = i + 1

            _log_sub(f"process_video finished successfully with {len(final_segments)} final segments.")
            if progress_callback:
                progress_callback("ដំណើរការបានជោគជ័យ 100%!", 1.0)

            # Final memory cleanup
            self.cleanup()

            return final_segments
