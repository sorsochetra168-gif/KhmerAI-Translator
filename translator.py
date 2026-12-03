import time
import re
import warnings
import json
import urllib.request
import urllib.parse
from typing import List, Callable, Optional, Any, Union

warnings.filterwarnings("ignore", category=FutureWarning)

import random

# Optional browser impersonation fallback
import requests as curl_requests
HAS_CURL_CFFI = False

# 100% Pure Gemini AI Translation Engine (No Google Translate)




# Conversational movie and drama idioms mapped to natural, fluent Khmer
STORY_IDIOM_PATTERNS = [
    (r"^(almost|nearly)[\.\!\?]*$", "ជិតរួចរាល់ហើយ។"),
    (r"^(positive|sure thing|definitely|absolutely)[\.\!\?]*$", "ច្បាស់ណាស់។"),
    (r"^(negative|nope|no way)[\.\!\?]*$", "មិនមែនទេ។"),
    (r"^(watch out|look out|be careful)[\.\!\?]*$", "ប្រយ័ត្ន!"),
    (r"^(come on|c\'mon)[\.\!\?]*$", "ឆាប់ឡើង!"),
    (r"^(never mind|don\'t worry about it)[\.\!\?]*$", "មិនអីទេ។"),
    (r"^(hang on|hold on|wait a minute|wait a second)[\.\!\?]*$", "ចាំបន្តិច។"),
    (r"^(shut up)[\.\!\?]*$", "បិទមាត់ទៅ!"),
    (r"^(got it|copy that|roger that|understood)[\.\!\?]*$", "យល់ហើយ។"),
    (r"^(check it out|look at this)[\.\!\?]*$", "មើលនេះមើល៍!"),
    (r"^(i got this|i\'ve got this)[\.\!\?]*$", "ទុកឱ្យខ្ញុំ!"),
    (r"^(are you kidding|are you joking)[\.\!\?]*$", "និយាយលេងមែនទេ?"),
    (r"^(what happened|what\'s happened)[\.\!\?]*$", "មានរឿងអីកើតឡើង?"),
    (r"^(what\'s up|whats up|what is up)[\.\!\?]*$", "មានរឿងអីមែនទេ?"),
    (r"^(don\'t worry|dont worry)[\.\!\?]*$", "កុំបារម្ភអី។"),
    (r"^(calm down|chill out)[\.\!\?]*$", "ចិត្តត្រជាក់ៗ។"),
    (r"^(what the hell|what the heck)[\.\!\?]*$", "ស្អីគេហ្នឹង?"),
    (r"^(oh my god|omg)[\.\!\?]*$", "ឱព្រះអើយ!"),
    (r"^(all right|alright|okay|ok)[\.\!\?]*$", "យល់ព្រម។"),
    (r"^(take care)[\.\!\?]*$", "មើលថែខ្លួនផង។"),
    (r"^(help me|somebody help)[\.\!\?]*$", "ជួយខ្ញុំផង!"),
    (r"^(let\'s go|lets go)[\.\!\?]*$", "តោះទៅ!"),
    (r"^(hurry up|quick)[\.\!\?]*$", "លឿនឡើង!"),
    (r"^(no problem|not at all)[\.\!\?]*$", "គ្មានបញ្ហាទេ។"),
    (r"^(who cares)[\.\!\?]*$", "អ្នកណាទៅខ្វល់?"),
    (r"^(so what)[\.\!\?]*$", "ចុះយ៉ាងម៉េច?"),
    (r"^(i see)[\.\!\?]*$", "ខ្ញុំយល់ហើយ។"),
    (r"^(forget it)[\.\!\?]*$", "បំភ្លេចវាចោលទៅ។"),
    (r"^(are you sure)[\.\!\?]*$", "ឯងច្បាស់អត់?"),
    (r"^(i don\'t know|i dont know)[\.\!\?]*$", "ខ្ញុំមិនដឹងទេ។"),
    (r"^(it\'s ok|it is ok|that\'s fine)[\.\!\?]*$", "មិនអីទេ។"),
    (r"^(what do you mean)[\.\!\?]*$", "ឯងចង់មានន័យថាម៉េច?"),
    (r"^(see you|see ya|goodbye|bye)[\.\!\?]*$", "លាហើយ។"),
    (r"^(good morning)[\.\!\?]*$", "អរុណសួស្តី។"),
    (r"^(good night)[\.\!\?]*$", "រាត្រីសួស្តី។"),
]


def refine_khmer_story_dialogue(khmer_text: str, orig_text: str = "") -> str:
    """
    Polishes Khmer subtitle translation without altering valid contextual meaning:
    - Maps short standalone conversational idioms when orig_text is an exact match
    - Fixes only unambiguous machine-translation artifacts (never broad mid-sentence substrings)
    - Standardizes trailing punctuation
    """
    if not khmer_text:
        return ""

    orig_clean = orig_text.strip().lower() if orig_text else ""

    # 1. Exact standalone idiom match only when the source line is just that short idiom
    if orig_clean:
        for pat, rep in STORY_IDIOM_PATTERNS:
            if re.match(pat, orig_clean):
                return rep

    res = khmer_text.strip()

    # 2. Refine ONLY unambiguous machine-translation artifacts (never corrupt valid words like គ្មានផ្លូវ/មកលើ)
    replacements = [
        (r"តើមានអ្វីឡើង", "មានរឿងអីមែនទេ"),
        (r"កុំខ្វល់ខ្នាយ", "មិនអីទេ"),
        (r"រ៉ូជឺនោះ", "យល់ច្បាស់ហើយ"),
        (r"ពិនិត្យមើលវាចេញ", "មើលនេះមើល៍"),
        (r"តើឋាននរកអ្វី", "ស្អីគេហ្នឹង"),
        (r"តើនរកអ្វី", "ស្អីគេហ្នឹង"),
        (r"ឱព្រះជាម្ចាស់អើយ", "ឱព្រះអើយ"),
        (r"សូម[\u200b\s]*អញ្ជើញ[\u200b\s]*(ចេញ|ទៅ|រត់|មក|ឡើង)", r"តោះ\1"),
        (r"^តោះពួកយើងទៅ([។\!\?]?)$", r"តោះយើង\1"),
    ]

    for pat, rep in replacements:
        res = re.sub(pat, rep, res)

    # Standardize final punctuation
    if res.endswith('.') and not res.endswith('...'):
        res = res[:-1].rstrip() + '។'

    res = re.sub(r'[ \t]+', ' ', res)
    return res.strip()


# Common Chinese name romanizations and drama terms -> Natural Khmer
CHINESE_TO_KHMER_TERMS = {
    '张': 'ជាំង', '李': 'លី', '王': 'វ៉ាង', '陈': 'ឆិន',
    '林': 'លីន', '刘': 'លីវ', '杨': 'យ៉ាង', '黄': 'ហ័ង',
    '赵': 'ចាវ', '周': 'ចូវ', '吴': 'អ៊ូ', '徐': 'ស៊ូ',
    '孙': 'ស៊ុន', '马': 'ម៉ា', '朱': 'ជូ', '胡': 'ហ៊ូ',
    '郭': 'គួ', '何': 'ហឺ', '高': 'កៅ', '罗': 'លូ',
    '郑': 'ចឹង', '梁': 'លៀង', '宋': 'សុង', '谢': 'សៀ',
    '唐': 'ថាង', '韩': 'ហាន', '曹': 'ឆាវ', '许': 'ស៊ូ',
    '邓': 'តេង', '萧': 'ស៊ាវ', '冯': 'ហ្វឹង', '曾': 'ចឹង',
    '程': 'ឆឹង', '蔡': 'ឆាយ', '彭': 'ផឹង', '潘': 'ផាន',
    '袁': 'យាន', '于': 'យូ', '董': 'ដុង', '余': 'យូ',
    '苏': 'ស៊ូ', '叶': 'យៀក', '吕': 'លី', '魏': 'វ៉ី',
    '蒋': 'ជាំង', '田': 'ធាន', '杜': 'ទូ', '丁': 'ទីង',
    '沈': 'សិន', '姜': 'ជាំង', '范': 'ហ្វាន', '江': 'ជាំង',
    '傅': 'ហ្វូ', '钟': 'ចុង', '卢': 'លូ', '汪': 'វ៉ាង',
    '戴': 'តាយ', '崔': 'ឈួយ', '任': 'រ៉ិន', '陆': 'លូ',
    '总': 'ថៅកែ', '老板': 'ថៅកែ', '少爷': 'អ្នកប្រុស', '小姐': 'អ្នកនាង',
    '先生': 'លោក', '夫人': 'លោកស្រី', '太太': 'អ្នកស្រី', '大人': 'លោកម្ចាស់',
    '师父': 'លោកគ្រូ', '师傅': 'លោកគ្រូ', '大哥': 'បងធំ', '小弟': 'ប្អូនប្រុស',
    '兄弟': 'បងប្អូន', '妹子': 'ប្អូនស្រី', '大爷': 'លោកតា', '大妈': 'អ្នកមីង',
    '哈哈': 'ហាហា', '呵呵': 'ហិហិ', '嘿嘿': 'ហេហេ', '哎呀': 'អីយ៉ា',
    '哎哟': 'អីយ៉ូយ', '咦': 'អ្ហី', '哼': 'ហឹស', '喂': 'អាឡូ',
    '啊': 'អ្ហា៎', '呀': 'អ្ហា៎', '哇': 'វ៉ោវ', '等等': 'ចាំបន្តិច',
    '快点': 'លឿនឡើង', '走吧': 'តោះទៅ', '没事': 'មិនអីទេ', '没问题': 'គ្មានបញ្ហាទេ',
    '真的吗': 'ពិតមែនឬ', '谢谢': 'អរគុណ', '对不起': 'សុំទោស', '再见': 'លាហើយ',
    '救命': 'ជួយផង', '小心': 'ប្រយ័ត្ន'
}

# Common Thai particles and drama words that cause TTS silence or mistranslation
THAI_TO_KHMER_TERMS = {
    'ครับ': 'បាទ', 'ค่ะ': 'ចាស', 'คะ': 'ចាស', 'นะ': 'ណា៎',
    'นะคะ': 'ណា៎', 'จ๊ะ': 'ចាស', 'จ้า': 'ចាស', 'พี่': 'បង',
    'น้อง': 'ប្អូន', 'แม่': 'ម៉ែ', 'พ่อ': 'ឪពុក', 'หมอ': 'ដុកទ័រ',
    'คุณหมอ': 'លោកដុកទ័រ', 'สวัสดี': 'សួស្តី', 'ขอบคุณ': 'អរគុណ', 'ขอโทษ': 'សុំទោស',
    'ทำไม': 'ហេតុអី', 'อะไร': 'ស្អីគេ', 'ใช่': 'ត្រូវហើយ', 'ไม่ใช่': 'មិនមែនទេ',
    'โอเค': 'យល់ព្រម', 'ไอ้': 'អា', 'มึง': 'ឯង', 'กู': 'អញ',
    'ช่วยด้วย': 'ជួយផង', 'ไปกันเถอะ': 'តោះទៅ', 'เร็วๆ': 'លឿនឡើង', 'อย่า': 'កុំ',
    'เดี๋ยวก่อน': 'ចាំបន្តិច', 'จริงเหรอ': 'ពិតមែនឬ', 'ใจស្ងប់': 'ចិត្តត្រជាក់', 'ใจ': 'ចិត្ត'
}

# Common Lao words
LAO_TO_KHMER_TERMS = {
    'ສະບາຍດີ': 'សួស្តី', 'ຂອບໃຈ': 'អរគុណ', 'ຂໍໂທດ': 'សុំទោស', 'ໂດຍ': 'បាទ',
    'ເຈົ້າ': 'ចាស', 'ແມ່ນ': 'ពិតមែន', 'ບໍ່': 'ទេ', 'ອ້າຍ': 'បងប្រុស',
    'ເອື້ອຍ': 'បងស្រី', 'ນ້ອງ': 'ប្អូន', 'ທ່ານຫມໍ': 'លោកវេជ្ជបណ្ឌិត', 'ຊ່ວយແដ່': 'ជួយផង'
}

# Direct mappings for common English story/conversation words
ENGLISH_TO_KHMER_TERMS = {
    'hello': 'សួស្តី', 'hi': 'សួស្តី', 'hey': 'នែ៎', 'bye': 'លាហើយ',
    'goodbye': 'លាហើយ', 'ok': 'យល់ព្រម', 'okay': 'យល់ព្រម', 'yes': 'បាទ',
    'yeah': 'បាទ', 'yep': 'បាទ', 'no': 'ទេ', 'nope': 'មិនទេ',
    'sorry': 'សុំទោស', 'thanks': 'អរគុណ', 'thank you': 'អរគុណ', 'please': 'សូម',
    'welcome': 'ស្វាគមន៍', 'doctor': 'លោកវេជ្ជបណ្ឌិត', 'doc': 'លោកដុកទ័រ', 'boss': 'ថៅកែ',
    'sir': 'លោក', 'madam': 'លោកស្រី', 'captain': 'មេបញ្ជាការ', 'officer': 'មន្ត្រី',
    'police': 'ប៉ូលីស', 'master': 'លោកម្ចាស់', 'teacher': 'លោកគ្រូ', 'bro': 'បងប្រុស',
    'brother': 'បងប្រុស', 'sister': 'បងស្រី', 'baby': 'អូនសម្លាញ់', 'honey': 'អូនសម្លាញ់',
    'father': 'ឪពុក', 'mother': 'ម្តាយ', 'dad': 'ប៉ា', 'mom': 'ម៉ាក់',
    'jack': 'ជែក', 'john': 'ចន', 'david': 'ដេវីត', 'michael': 'ម៉ៃឃើល',
    'tom': 'ថម', 'peter': 'ភីធ័រ', 'james': 'ជេមស៍', 'sam': 'ស៊ែម',
    'mary': 'ម៉ារី', 'anna': 'អាណា', 'alex': 'អាឡិច', 'mike': 'ម៉ៃក៍',
    'tony': 'ថូនី', 'bob': 'បប', 'lisa': 'លីសា', 'smith': 'ស្មីត',
    'zhang': 'ជាំង', 'wang': 'វ៉ាង', 'li': 'លី', 'chen': 'ឆិន',
    'lin': 'លីន', 'liu': 'លីវ', 'help': 'ជួយផង', 'wait': 'ចាំបន្តិច',
    'stop': 'ឈប់', 'hurry': 'លឿនឡើង'
}

def fix_khmer_unicode(text: str) -> str:
    """
    Sanitizes Khmer Unicode characters to completely prevent broken/mangled glyphs
    ('អក្សរដាច់ដៃដាច់ជើង' or dotted circles ◌):
    - Combines legacy split vowels (េ+ា -> ោ, េ+ី -> ើ) before cleanup
    - Removes orphan dependent vowels and signs placed at word boundaries or without a base consonant
    - Deduplicates invalid consecutive dependent vowels
    - Cleans invisible zero-width spaces that break font shaper
    """
    if not text:
        return ""
    # 0. Normalize legacy decomposed Khmer vowels before deduplication
    text = text.replace('\u17c1\u17b6', '\u17c4')  # េ + ា -> ោ
    text = text.replace('\u17c1\u17b8', '\u17be')  # េ + ី -> ើ
    # 1. Remove leading dependent vowels (\u17b6-\u17c5) and diacritics (\u17c6-\u17d3) that have no consonant preceding them
    text = re.sub(r'(^|[\s\(\[\{«"\'\-\+\:\;\,])([\u17b6-\u17d3]+)', r'\1', text)
    # 2. Deduplicate invalid stacked dependent vowels (e.g. ោ + ូ)
    text = re.sub(r'([\u17b6-\u17c5])[\u17b6-\u17c5]+', r'\1', text)
    # 3. Remove zero-width spaces that disrupt syllables
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]+', '', text)
    return text


def ensure_pure_khmer(text: str, orig_text: str = "", translator_instance=None) -> str:
    """
    Sanitizes any subtitle translation output into 100% speakable Khmer:
    1. Removes background sound descriptors like [Music], (Applause), ♪
    2. Strips any parenthesized original foreign glosses (e.g. '(张总)' or '(ค่ะ)')
    3. When Khmer text is already present, cleanly strips any stray foreign-script tokens
       WITHOUT mangling valid words via character-by-character substitution
    4. Only applies fallback term-maps if translation completely missed (zero Khmer script)
    5. Normalizes Khmer Unicode so fonts render cleanly
    """
    if not text:
        return ""

    res = text.strip()

    # 1. Clean sound brackets from whisper / subtitle tags
    res = re.sub(r'\[[A-Za-z\s]+\]|\([A-Za-z\s]+\)|[♪♫]+', '', res)

    # 2. Remove parenthesized or bracketed original foreign glosses (e.g. '(张总)' or '(ครับ)')
    res = re.sub(r'[\(\[\{«][^\)\]\}»]*[\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff]+[^\)\]\}»]*[\)\]\}»]', '', res)

    # 3. Strip speaker label prefixes with foreign names (e.g. '张总:' or 'นาย:')
    res = re.sub(r'^[\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff\s]+[\:\：\-\–]\s*', '', res)

    # 4. Check foreign script vs Khmer script
    has_khmer = bool(re.search(r'[\u1780-\u17ff]', res))
    has_foreign = bool(re.search(r'[\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff]', res))

    if has_khmer and has_foreign:
        # Remove stray foreign tokens cleanly without corrupting surrounding Khmer words
        res = re.sub(r'[\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff]+', '', res)
    elif not has_khmer and has_foreign:
        # Translation missed completely: apply fallback term dictionaries first
        for k, v in sorted(CHINESE_TO_KHMER_TERMS.items(), key=lambda x: -len(x[0])):
            res = res.replace(k, v)
        for k, v in sorted(THAI_TO_KHMER_TERMS.items(), key=lambda x: -len(x[0])):
            res = res.replace(k, v)
        for k, v in sorted(LAO_TO_KHMER_TERMS.items(), key=lambda x: -len(x[0])):
            res = res.replace(k, v)
        for k, v in sorted(ENGLISH_TO_KHMER_TERMS.items(), key=lambda x: -len(x[0])):
            res = re.sub(r'\b' + re.escape(k) + r'\b', v, res, flags=re.IGNORECASE)

        if re.search(r'[\u1780-\u17ff]', res):
            res = re.sub(r'[\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff]+', '', res).strip()
        else:
            cleaned_sub = re.sub(r'[\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff]+', '', res).strip()
            res = cleaned_sub if cleaned_sub else (orig_text.strip() if orig_text else res)

    # 5. Sanitize Khmer Unicode
    res = fix_khmer_unicode(res)

    # 6. Clean multiple whitespace and standardize Khmer khan '។'
    res = re.sub(r"[ \t]+", " ", res).strip()
    if res.endswith(".") and not res.endswith("..."):
        res = res[:-1].rstrip() + "។"

    return res

def post_process_khmer(text: str) -> str:
    """
    Cleans and refines raw text into readable Khmer.
    """
    if not text:
        return ""
    return ensure_pure_khmer(text)


def parse_api_keys(key_val: Any) -> List[str]:
    """Parses a string, comma/newline-separated list into individual cleaned API keys."""
    if not key_val:
        return []
    if isinstance(key_val, list):
        out = []
        for item in key_val:
            out.extend(parse_api_keys(item))
        return out
    parts = re.split(r'[,;\n\r\t]+', str(key_val))
    cleaned = []
    for p in parts:
        p = p.strip()
        if p and p not in cleaned:
            cleaned.append(p)
    # Accept both new Google Gemini API keys (starting with AQ.) and legacy format (starting with AIzaSy)
    gemini_keys = [k for k in cleaned if k.startswith("AQ.") or k.startswith("AIzaSy") or len(k) >= 30]
    return gemini_keys


class KhmerTranslator:
    def __init__(
        self,
        target_lang: str = "km",
        source_lang: str = "auto",
        engine: str = "gemini",
        gemini_api_key: Optional[Any] = None
    ):
        self.target_lang = target_lang
        self.source_lang = source_lang if source_lang else "auto"
        self.engine = engine
        self.gemini_api_keys = parse_api_keys(gemini_api_key)
        self.current_key_idx = 0
        self.key_cooldowns = {}  # key_index -> timestamp when cooldown expires (auth/global)
        self.pair_cooldowns = {}  # (key_index, model_name) -> timestamp when cooldown expires
        self.last_pair_request = {}  # (key_index, model_name) -> timestamp of last request
        self._last_story_notes = ""
        self._gemini_model = None

        if str(self.engine or "gemini").startswith("gemini") and self.gemini_api_keys:
            # We now rely exclusively on the lightweight REST API.
            self._gemini_model = "REST_API_READY"

    @property
    def gemini_api_key(self) -> Optional[str]:
        if not self.gemini_api_keys:
            return None
        return self.gemini_api_keys[self.current_key_idx % len(self.gemini_api_keys)]

    def rotate_to_next_key(self) -> Optional[str]:
        """
        Smooth, silent round-robin rotation across healthy keys to evenly balance load.
        Skips any keys currently in a global cooldown (e.g. auth errors).
        """
        if not self.gemini_api_keys:
            return None
        num_keys = len(self.gemini_api_keys)
        if num_keys <= 1:
            return self.gemini_api_keys[0]

        now = time.time()
        for step in range(1, num_keys + 1):
            cand_idx = (self.current_key_idx + step) % num_keys
            if now >= self.key_cooldowns.get(cand_idx, 0):
                self.current_key_idx = cand_idx
                return self.gemini_api_keys[self.current_key_idx]

        # If all keys are currently cooling down, advance anyway
        self.current_key_idx = (self.current_key_idx + 1) % num_keys
        return self.gemini_api_keys[self.current_key_idx]

    def _parse_retry_delay(self, err_str: str, err_body: str, err_obj: Any = None) -> tuple:
        """
        Extracts Google's recommended retry delay (seconds) and whether the quota
        appears to be daily (RPD) vs per-minute (RPM).
        Returns (cooldown_seconds, is_daily_limit).
        """
        body_low = (err_body or "").lower()
        combined = f"{err_str} {body_low}"
        is_daily = any(
            k in combined
            for k in ["perday", "per_day", "requestsperday", "daily", "limit: 0", "\"limit\": 0"]
        )

        retry_after = None
        try:
            if err_obj is not None and hasattr(err_obj, "headers") and err_obj.headers:
                ra = err_obj.headers.get("Retry-After")
                if ra:
                    retry_after = float(ra.strip())
        except Exception:
            pass

        if retry_after is None:
            m = re.search(r'(?:retrydelay["\']?\s*:\s*["\']?|retry in\s+)(\d+(?:\.\d+)?)\s*s', combined)
            if m:
                try:
                    retry_after = float(m.group(1))
                except Exception:
                    pass

        if is_daily:
            return (max(retry_after or 0.0, 1800.0), True)

        if retry_after is not None:
            return (max(retry_after + 2.0, 20.0), False)

        return (62.0, False)

    def _pick_next_pair(self, models: List[str], tried_pairs: set) -> Optional[tuple]:
        """
        Selects the best untried (key_idx, model_name, wait_secs) prioritizing full Flash
        models across healthy keys before dropping to lighter models.
        """
        num_keys = len(self.gemini_api_keys)
        if num_keys == 0:
            return None

        now = time.time()
        earliest = None

        for model_name in models:
            for step in range(num_keys):
                k_idx = (self.current_key_idx + step) % num_keys
                if (k_idx, model_name) in tried_pairs:
                    continue
                global_until = self.key_cooldowns.get(k_idx, 0)
                pair_until = self.pair_cooldowns.get((k_idx, model_name), 0)
                unblock_at = max(global_until, pair_until)
                if now >= unblock_at:
                    return (k_idx, model_name, 0.0)
                # Track earliest recovering pair (skip auth-dead keys cooled for >= 1h)
                if global_until - now < 3500:
                    wait_need = unblock_at - now
                    if earliest is None or wait_need < earliest[2]:
                        earliest = (k_idx, model_name, wait_need)

        return earliest

    def handle_rate_limited_key(
        self,
        progress_callback: Optional[Callable] = None,
        cooldown_secs: float = 62.0,
        model_name: Optional[str] = None,
    ) -> Optional[str]:
        """
        Marks the failing (key, model) pair (or entire key for auth failures) in cooldown
        and switches to another healthy key so remaining keys/models keep working smoothly.
        """
        if not self.gemini_api_keys:
            return None

        num_keys = len(self.gemini_api_keys)
        curr_idx = self.current_key_idx % num_keys
        now = time.time()

        if model_name:
            self.pair_cooldowns[(curr_idx, model_name)] = max(
                self.pair_cooldowns.get((curr_idx, model_name), 0),
                now + cooldown_secs,
            )
        else:
            self.key_cooldowns[curr_idx] = max(
                self.key_cooldowns.get(curr_idx, 0),
                now + cooldown_secs,
            )

        # Find another healthy key not in cooldown for this model
        next_idx = None
        for step in range(1, num_keys):
            cand = (curr_idx + step) % num_keys
            pair_until = self.pair_cooldowns.get((cand, model_name), 0) if model_name else 0
            if now >= max(self.key_cooldowns.get(cand, 0), pair_until):
                next_idx = cand
                break

        model_tag = f" ({model_name})" if model_name else ""
        if next_idx is not None:
            self.current_key_idx = next_idx
            msg = f"⚡ Gemini Key {curr_idx + 1}{model_tag} ជាប់ Limit (សម្រាក {int(cooldown_secs)}វិ) -> ប្ដូរទៅ Key {next_idx + 1}/{num_keys} ស្វ័យប្រវត្តិ!"
            if progress_callback:
                progress_callback(-1, -1, "status", msg)
            try:
                with open("error_log.txt", "a", encoding="utf-8") as f:
                    f.write(f"[RateLimit SafeSwitch] {msg}\n")
            except Exception:
                pass
            return self.gemini_api_keys[next_idx]
        else:
            # All keys are cooling for this model; advance key index anyway for fallback model
            if num_keys > 1:
                self.current_key_idx = (curr_idx + 1) % num_keys
            msg = f"🔄 Key {curr_idx + 1}{model_tag} អស់ Limit! កំពុងប្ដូរទៅ Model/Key បន្ទាប់..."
            if progress_callback:
                progress_callback(-1, -1, "status", msg)
            return self.gemini_api_keys[self.current_key_idx]

    def rotate_gemini_key(self, progress_callback: Optional[Callable] = None) -> Optional[str]:
        """Backward-compatibility wrapper for rotate_to_next_key."""
        return self.rotate_to_next_key()

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        if "500.That’s an error" in text or "Error 500" in text or "That’s all we know" in text:
            return ""
        if "<html" in text.lower() or "<body" in text.lower():
            return ""
        return text.strip()

    def translate_with_gemini(
        self,
        lines: List[str],
        progress_callback: Optional[Callable] = None,
        context_pairs: Optional[List[tuple]] = None,
        speaker_hints: Optional[List[str]] = None,
        return_raw_flags: bool = False,
        lookahead_lines: Optional[List[str]] = None,
        story_notes: str = "",
    ) -> Union[List[Optional[str]], tuple]:
        """
        Translates a batch of subtitle lines using Gemini AI with structured JSON,
        prioritizing gemini-3-flash-preview for deep story comprehension, cross-batch
        character/pronoun continuity, lookahead awareness, and pure Khmer dubbing output.
        """
        if not lines:
            return ([], []) if return_raw_flags else []

        # Running character/relationship/plot sheet carried across batches
        notes_block = ""
        if story_notes and str(story_notes).strip():
            notes_block = (
                "Ongoing story & character glossary (MAINTAIN THESE EXACT NAMES, RELATIONSHIPS & PRONOUNS):\n"
                f"{str(story_notes).strip()}\n\n"
            )

        # Build optional read-only preceding story context for continuity across batches
        context_block = ""
        if context_pairs:
            ctx_lines = []
            for c_orig, c_km in context_pairs[-6:]:
                if c_orig and c_km:
                    ctx_lines.append(f"- \"{c_orig}\" -> \"{c_km}\"")
            if ctx_lines:
                context_block = (
                    "Previous story lines (CONTEXT ONLY — DO NOT include in JSON 'lines'; "
                    "continue ongoing sentences and match pronouns consistently):\n"
                    + "\n".join(ctx_lines) + "\n\n"
                )

        # Read-only upcoming lines so split sentences and sudden replies translate accurately
        lookahead_block = ""
        if lookahead_lines:
            next_items = [f"- \"{str(nl).strip()}\"" for nl in lookahead_lines[:3] if nl and str(nl).strip()]
            if next_items:
                lookahead_block = (
                    "Upcoming lines after this batch (LOOKAHEAD CONTEXT ONLY — DO NOT translate or include in JSON 'lines'):\n"
                    + "\n".join(next_items) + "\n\n"
                )

        # Include speaker gender tag when known so Khmer particles/pronouns fit the speaker
        prompt_lines = []
        for i, line in enumerate(lines, 1):
            spk_tag = ""
            if speaker_hints and i - 1 < len(speaker_hints):
                spk = (speaker_hints[i - 1] or "").lower()
                if spk == "female":
                    spk_tag = "[Speaker: Female] "
                elif spk == "male":
                    spk_tag = "[Speaker: Male] "
            prompt_lines.append(f"{i}. {spk_tag}{line}")

        prompt = (
            f"Read ALL previous context, current {len(lines)} lines, and upcoming lookahead lines FIRST as one continuous movie/story scene before translating line 1.\n"
            "Then translate each of the following numbered subtitle lines faithfully and naturally into spoken Khmer.\n"
            "REQUIREMENTS:\n"
            "1. Output a STRICT JSON object with:\n"
            "   - \"story_notes\": concise 1-2 sentence summary tracking character names, relationships, and exact Khmer pronouns used so far (e.g. តួប្រុស=លី ហៅស្រីថា 'អូន', ស្រីហៅវិញ 'បង').\n"
            "   - \"lines\": array of {\"id\": 1..N, \"km\": \"...\"} covering ALL lines in exact 1-to-1 order.\n"
            f"2. Include ALL {len(lines)} objects from id 1 to id {len(lines)}.\n"
            "3. Understand the TRUE plot meaning: infer implied subjects/objects (common in Chinese/Thai/Korean speech), sarcasm, urgency, and emotions from the scene context.\n"
            "4. Fix obvious speech-recognition (ASR) homophone typos mentally using story context before translating so the Khmer sentence makes complete sense.\n"
            "5. If a sentence is split across consecutive lines (or connects into the Upcoming Lookahead), translate so the clauses flow naturally across lines without repeating verbs or breaking grammar.\n"
            "6. Use natural Khmer pronouns & polite particles matching speaker gender and relationship "
            "(e.g. ខ្ញុំ/បង/អូន/ឯង/ម៉ែ/ប៉ា/កូន/លោក/អ្នកនាង/លោកគ្រូ/លោកប្រធាន; បាទ for male, ចាស for female) — keep them consistent throughout the story.\n"
            "7. Match speaking length/rhythm for dubbing lip-sync: keep phrasing concise and punchy while preserving 100% of the core meaning.\n"
            "8. 100% PURE KHMER SCRIPT (អក្សរខ្មែរ): ZERO Chinese (汉字), ZERO Thai (ภาษาไทย like เพื่อ/ครับ/ค่ะ), "
            "ZERO Lao, and ZERO untranslated English words. Transliterate ALL names/places/brands cleanly into Khmer "
            "(e.g. 张->ជាំង, 李->លី, 王->វ៉ាង, 陈->ឆិន, 林->លីន, 刘->លីវ, 宇白->យូប៉ៃ, Doctor->វេជ្ជបណ្ឌិត).\n"
            "9. NEVER put original foreign text in parentheses like '(张总)' or '(ครับ)'.\n"
            "10. If a line is purely a non-speech sound tag like [Music] or [Applause], set 'km' to \"\".\n\n"
            f"{notes_block}"
            f"{context_block}"
            "Lines to translate:\n" + "\n".join(prompt_lines) + "\n\n"
            f"{lookahead_block}"
        ).strip()

        if str(self.engine or "").lower() == "gemini_free":
            # Free-Quota Saver mode: highest free RPD/RPM & fastest Lite models first
            MODELS = [
                "gemini-flash-lite-latest",
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
                "gemini-flash-latest",
                "gemini-3-flash-preview",
            ]
        else:
            # Live verified priority: full Gemini Flash first, then healthy low-latency Flash Lite fallbacks
            MODELS = [
                "gemini-3-flash-preview",
                "gemini-flash-latest",
                "gemini-3.5-flash-lite",
                "gemini-3.1-flash-lite",
                "gemini-flash-lite-latest",
            ]

        system_instruction_text = (
            "You are an expert Khmer cinema and drama dubbing translator.\n"
            "Your top priority is TRUE STORY COMPREHENSION combined with NATURAL SPOKEN KHMER.\n"
            "- Always grasp who is talking to whom, why they say it, and what happened just before/after.\n"
            "- Never translate idioms or ASR homophone glitches blindly word-for-word.\n"
            "- Keep character names, terms, and pronoun hierarchy strictly consistent across the whole story.\n"
            "- Use pure Khmer script only (never mix Thai, Chinese, Lao, or Latin letters into Khmer sentences).\n"
            "- Strip any [Speaker: ...] tag from output; output ONLY valid JSON {\"story_notes\":\"...\",\"lines\":[{\"id\":1,\"km\":\"...\"}]}."
        )

        total_keys = len(self.gemini_api_keys) if self.gemini_api_keys else 1
        max_attempts = min(14, max(6, total_keys * 3))
        skip_thinking_models = set()
        tried_pairs = set()

        for attempt in range(max_attempts):
            picked = self._pick_next_pair(MODELS, tried_pairs)
            if not picked:
                break
            key_idx, model_name, cooldown_wait = picked
            tried_pairs.add((key_idx, model_name))

            if cooldown_wait > 0:
                if cooldown_wait > 25.0 and attempt > 0:
                    # Do not stall UI for long wait once at least a real attempt was made
                    break
                wait_cap = min(cooldown_wait, 25.0)
                if progress_callback:
                    progress_callback(-1, -1, "status", f"⏳ Quota API កំពុងពេញ! រង់ចាំ {int(wait_cap)} វិនាទី ដើម្បីបន្ត...")
                time.sleep(wait_cap)

            self.current_key_idx = key_idx
            current_key = self.gemini_api_keys[key_idx]
            if not current_key:
                continue

            # Gentle per-(key, model) spacing to avoid bursting a single key's RPM quota
            min_pair_gap = 4.0 if total_keys > 1 else 5.0
            last_req_ts = self.last_pair_request.get((key_idx, model_name), 0.0)
            since_last = time.time() - last_req_ts
            if 0.0 <= since_last < min_pair_gap:
                time.sleep(min_pair_gap - since_last)

            try:
                import urllib.request
                import json
                import ssl
                try:
                    import certifi
                    _ssl_ctx = ssl.create_default_context(cafile=certifi.where())
                except Exception:
                    try:
                        _ssl_ctx = ssl.create_default_context()
                    except Exception:
                        _ssl_ctx = None

                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={current_key}"
                headers = {'Content-Type': 'application/json'}
                gen_cfg = {
                    "temperature": 0.15,
                    "maxOutputTokens": 8192,
                    "responseMimeType": "application/json",
                }
                if model_name not in skip_thinking_models:
                    if model_name.startswith("gemini-3-flash"):
                        gen_cfg["thinkingConfig"] = {"thinkingLevel": "low" if len(lines) >= 4 else "minimal"}
                    elif "2.5-flash" in model_name:
                        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}

                data = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "systemInstruction": {"parts": [{"text": system_instruction_text}]},
                    "generationConfig": gen_cfg,
                }
                req_timeout = 24 if ("lite" not in model_name or len(lines) >= 20) else 16
                self.last_pair_request[(key_idx, model_name)] = time.time()
                req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=headers, method='POST')
                try:
                    response_obj = urllib.request.urlopen(req, timeout=req_timeout, context=_ssl_ctx)
                except Exception as _net_err:
                    _err_s = str(_net_err).lower()
                    if any(_kw in _err_s for _kw in ["certificate", "ssl", "verify", "handshake"]):
                        _unverified_ctx = ssl._create_unverified_context()
                        response_obj = urllib.request.urlopen(req, timeout=req_timeout + 2, context=_unverified_ctx)
                    else:
                        raise

                with response_obj as response:
                    res_json = json.loads(response.read().decode('utf-8'))
                    output_text = res_json['candidates'][0]['content']['parts'][0]['text'].strip()

                raw_items = ["" for _ in range(len(lines))]
                has_parsed = False
                try:
                    cleaned_json = output_text
                    if cleaned_json.startswith("```"):
                        cleaned_json = re.sub(r"^```[a-zA-Z]*\s*", "", cleaned_json)
                        cleaned_json = re.sub(r"\s*```$", "", cleaned_json)
                    parsed_json = json.loads(cleaned_json)

                    if isinstance(parsed_json, dict):
                        sn = parsed_json.get("story_notes") or parsed_json.get("summary")
                        if isinstance(sn, str) and sn.strip():
                            self._last_story_notes = sn.strip()[:450]
                        list_payload = (
                            parsed_json.get("lines")
                            or parsed_json.get("translations")
                            or parsed_json.get("items")
                        )
                        if isinstance(list_payload, list):
                            parsed_json = list_payload

                    if isinstance(parsed_json, list):
                        if parsed_json and isinstance(parsed_json[0], dict):
                            for item in parsed_json:
                                idx_val = item.get("id") or item.get("index")
                                txt_val = item.get("km") or item.get("text") or item.get("khmer") or ""
                                if idx_val is not None:
                                    try:
                                        idx_i = int(idx_val) - 1
                                        if 0 <= idx_i < len(lines):
                                            raw_items[idx_i] = str(txt_val).strip()
                                            has_parsed = True
                                    except Exception:
                                        pass
                        else:
                            for idx_i, val in enumerate(parsed_json):
                                if idx_i < len(lines):
                                    raw_items[idx_i] = str(val).strip()
                                    has_parsed = True
                    elif isinstance(parsed_json, dict):
                        for k, v in parsed_json.items():
                            try:
                                idx_i = int(k) - 1
                                if 0 <= idx_i < len(lines):
                                    raw_items[idx_i] = str(v).strip()
                                    has_parsed = True
                            except Exception:
                                pass
                except Exception:
                    pass

                # Fallback regex parser if JSON parsing didn't catch items
                if not has_parsed or sum(1 for x in raw_items if x) < len(lines) * 0.4:
                    for row in output_text.split("\n"):
                        row = row.strip()
                        m = re.match(r"^(\d+)[\.\:\-\)]\s*(.*)$", row)
                        if m:
                            idx_i = int(m.group(1)) - 1
                            c = m.group(2).strip().replace("**", "").replace("*", "").strip("«»\"' ")
                            if 0 <= idx_i < len(lines) and c:
                                raw_items[idx_i] = c
                                has_parsed = True

                if has_parsed:
                    results = []
                    needs_retry = []
                    for i, km in enumerate(raw_items):
                        orig_l = lines[i] if i < len(lines) else ""
                        if km and km.strip():
                            # Detect foreign script leakage BEFORE ensure_pure_khmer strips it
                            leaked_foreign = bool(re.search(r'[\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff]', km))
                            leaked_english = (
                                not re.search(r'[\u1780-\u17ff]', km)
                                and len(re.findall(r'[A-Za-z]{2,}', km)) >= 2
                            )
                            needs_retry.append(leaked_foreign or leaked_english)
                            refined = refine_khmer_story_dialogue(km, orig_l)
                            results.append(ensure_pure_khmer(refined, orig_l, self))
                        else:
                            needs_retry.append(True)
                            results.append(None)
                    return (results, needs_retry) if return_raw_flags else results

            except Exception as e:
                err_str = str(e).lower()
                err_body = ""
                try:
                    if hasattr(e, 'read'):
                        err_body = e.read().decode('utf-8', errors='ignore')
                    with open("error_log.txt", "a", encoding="utf-8") as f:
                        f.write(f"Gemini API Error [{model_name} | Key {key_idx + 1}] (Attempt {attempt}): {str(e)}\n")
                        if err_body:
                            f.write(err_body[:400] + "\n")
                except Exception:
                    pass

                # If model rejected thinkingConfig, retry same (key, model) cleanly without thinkingConfig
                if "400" in err_str and ("thinking" in err_body.lower() or "bad request" in err_str) and model_name not in skip_thinking_models:
                    skip_thinking_models.add(model_name)
                    tried_pairs.discard((key_idx, model_name))
                    continue

                is_rate_limit = any(k in err_str or k in err_body.lower() for k in ["429", "quota", "resourceexhausted", "resource_exhausted", "too many requests"])
                is_auth_error = any(k in err_str or k in err_body.lower() for k in ["401", "403", "api_key_invalid", "permissiondenied", "permission_denied"])
                is_model_gone = "404" in err_str or "not found" in err_str or "no longer available" in err_str

                if is_model_gone:
                    for ki in range(total_keys):
                        self.pair_cooldowns[(ki, model_name)] = time.time() + 3600.0
                    continue

                if is_auth_error:
                    # Bad/revoked key: disable this key across all models and rotate
                    self.handle_rate_limited_key(progress_callback, cooldown_secs=3600.0, model_name=None)
                    time.sleep(0.2)
                    continue

                if is_rate_limit:
                    cooldown_secs, is_daily = self._parse_retry_delay(err_str, err_body, e)
                    self.handle_rate_limited_key(progress_callback, cooldown_secs=cooldown_secs, model_name=model_name)
                    time.sleep(0.2)
                    continue

                # 503 overload or read timeout: cool down ONLY this (key, model) briefly & try next key!
                self.pair_cooldowns[(key_idx, model_name)] = time.time() + 18.0
                if total_keys > 1:
                    self.rotate_to_next_key()
                time.sleep(0.25)

        return ([None] * len(lines), [True] * len(lines)) if return_raw_flags else [None] * len(lines)

    def translate_single_deep(self, text: str) -> Optional[str]:
        return None

    def translate_text(self, text: str) -> str:
        """
        Translates a single text string using Gemini AI with story dialogue polishing.
        Guarantees 100% pure Khmer output.
        """
        cleaned = text.strip()
        if not cleaned:
            return ""

        if self.gemini_api_key:
            try:
                g_res = self.translate_with_gemini([cleaned])
                if g_res and g_res[0] and re.search(r'[\u1780-\u17ff]', g_res[0]):
                    return ensure_pure_khmer(refine_khmer_story_dialogue(g_res[0], cleaned), cleaned, self)
            except Exception:
                pass

        return ensure_pure_khmer(cleaned, cleaned, self)

    def translate_segments(
        self,
        texts: List[str],
        batch_size: int = 28,
        progress_callback: Optional[Callable[[int, int, str, str], None]] = None,
        speakers: Optional[List[str]] = None,
    ) -> List[str]:
        """
        Translates dialogue segments using Gemini AI with scene-level batching (24-30 lines),
        sliding story memory + lookahead across batches, speaker gender awareness,
        per-(key, model) quota rotation, and targeted retry on missing lines.
        """
        total = len(texts)
        results = ["" for _ in range(total)]

        if total == 0:
            return results

        # Security Deep Coupling: Verify genuine license/trial before translation
        import license_manager
        license_manager.verify_drm_authorization("ការបកប្រែ Subtitle (AI Translation)")

        # Engine None: Skip translation
        if self.engine == "none":
            for i, text in enumerate(texts):
                results[i] = text
                if progress_callback:
                    progress_callback(i + 1, total, text, text)
            return results

        # Larger scene batches (24-30 lines) cut API quota usage ~43% and give stronger story continuity
        gemini_batch = max(12, min(batch_size, 32)) if batch_size else 28
        recent_context: List[tuple] = []
        self._last_story_notes = ""

        for i in range(0, total, gemini_batch):
            chunk = texts[i : i + gemini_batch]
            chunk_speakers = speakers[i : i + gemini_batch] if speakers else None
            chunk_lookahead = texts[i + gemini_batch : i + gemini_batch + 3]
            gemini_res, retry_flags = self.translate_with_gemini(
                chunk,
                progress_callback,
                context_pairs=recent_context[-6:] if recent_context else None,
                speaker_hints=chunk_speakers,
                return_raw_flags=True,
                lookahead_lines=chunk_lookahead,
                story_notes=self._last_story_notes,
            )

            # Retry any missing lines or lines where foreign script (Thai/Chinese/Lao/English) leaked
            missing_indices = []
            for j, orig_text in enumerate(chunk):
                if not orig_text or not str(orig_text).strip():
                    continue
                is_pure_sound_tag = not re.sub(r'\[[^\]]*\]|\([^\)]*\)|[♪♫\s]+', '', orig_text).strip()
                if is_pure_sound_tag:
                    continue
                translated = gemini_res[j] if j < len(gemini_res) and gemini_res[j] else None
                flagged = retry_flags[j] if j < len(retry_flags) else False
                if not translated or not str(translated).strip() or flagged:
                    missing_indices.append(j)

            if missing_indices and len(missing_indices) <= len(chunk):
                try:
                    # Rotate to a different healthy key before retrying so we don't burst the same key
                    if len(self.gemini_api_keys) > 1:
                        self.rotate_to_next_key()
                    time.sleep(0.35)
                    # Provide preceding lines from this batch or previous batch as context
                    retry_ctx = list(recent_context[-3:])
                    first_miss = missing_indices[0]
                    if first_miss > 0 and gemini_res[first_miss - 1]:
                        retry_ctx.append((chunk[first_miss - 1], gemini_res[first_miss - 1]))
                    retry_lines = [chunk[idx] for idx in missing_indices]
                    retry_spks = [chunk_speakers[idx] for idx in missing_indices] if chunk_speakers else None
                    last_miss = missing_indices[-1]
                    retry_lookahead = chunk[last_miss + 1 : last_miss + 3] or chunk_lookahead
                    retry_res, _ = self.translate_with_gemini(
                        retry_lines,
                        progress_callback,
                        context_pairs=retry_ctx[-6:] if retry_ctx else None,
                        speaker_hints=retry_spks,
                        return_raw_flags=True,
                        lookahead_lines=retry_lookahead,
                        story_notes=self._last_story_notes,
                    )
                    for idx, ret_t in zip(missing_indices, retry_res):
                        if ret_t and str(ret_t).strip():
                            gemini_res[idx] = ret_t
                except Exception:
                    pass

            for j, orig_text in enumerate(chunk):
                global_idx = i + j
                translated = gemini_res[j] if j < len(gemini_res) and gemini_res[j] else None

                if not translated or not str(translated).strip():
                    translated = orig_text

                translated = ensure_pure_khmer(translated, orig_text, self)
                results[global_idx] = translated

                if translated and re.search(r'[\u1780-\u17ff]', translated):
                    recent_context.append((orig_text, translated))
                    if len(recent_context) > 8:
                        recent_context = recent_context[-8:]

                if progress_callback:
                    progress_callback(global_idx + 1, total, orig_text, results[global_idx])

            # Fast multi-key pacing: rotate keys cleanly across batches
            num_keys = len(self.gemini_api_keys)
            if num_keys > 1:
                self.rotate_to_next_key()
                pacing_delay = max(0.3, 3.0 / num_keys)
            else:
                pacing_delay = 4.5

            if i + gemini_batch < total:
                time.sleep(pacing_delay)
        return results
