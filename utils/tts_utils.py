# utils/tts_utils.py
import base64
import io
from gtts import gTTS
import streamlit as st
# import time
import json
import streamlit.components.v1 as components

@st.cache_resource
def generate_tts(word: str) -> str:
    """Return base64-encoded MP3 for a word, cached by Streamlit."""
    tts = gTTS(text=word, lang="en")
    fp = io.BytesIO()
    tts.write_to_fp(fp)
    fp.seek(0)
    audio_bytes = fp.read()
    return base64.b64encode(audio_bytes).decode()

# def tts_button(word: str): # , key: str
#     b64 = generate_tts(word)   # 👈 cached call
#     uid = str(time.time()) # add fake query
#     # audio_html = f"""
#     #     <audio controls style="width:120px; height:30px;">
#     #         <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
#     #     </audio>
#     # """
#     audio_html = f"""
#         <audio autoplay style="display:none;">
#             <source src="data:audio/mpeg;base64,{b64}#{uid}" type="audio/mpeg">
#         </audio>
#     """
#     st.markdown(audio_html, unsafe_allow_html=True)

def tts_button(word: str):
    """
    Tạo audio từ base64 (generate_tts) rồi chuyển sang Blob URL
    và play bằng JS. Blob URL được revoke sau khi play xong.
    """
    b64 = generate_tts(word).strip()  # đảm bảo không có newline
    # an toàn chuyển string sang JS bằng json.dumps
    js = f"""
    <script>
    (function() {{
      const b64 = {json.dumps(b64)};
      function b64ToUint8Array(b64) {{
        const binary = atob(b64);
        const len = binary.length;
        const bytes = new Uint8Array(len);
        for (let i = 0; i < len; i++) bytes[i] = binary.charCodeAt(i);
        return bytes;
      }}
      try {{
        const bytes = b64ToUint8Array(b64);
        const blob = new Blob([bytes], {{type: 'audio/mpeg'}});
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        // Thử play; nếu bị chặn, sẽ log lỗi vào console
        audio.play().catch(e => console.log('TTS play error:', e));
        // Revoke URL khi audio kết thúc
        audio.onended = () => URL.revokeObjectURL(url);
        // Đảm bảo revoke sau timeout phòng trường hợp onended không gọi
        setTimeout(() => {{ try {{ URL.revokeObjectURL(url); }} catch(e) {{}} }}, 15000);
      }} catch(e) {{
        console.log('TTS playback error', e);
      }}
    }})();
    </script>
    """
    # height=0 để không chiếm chỗ
    components.html(js, height=0)