import streamlit as st
import openai
import io
import os
from datetime import date
from streamlit_mic_recorder import mic_recorder

VOIECE_TYPE = "nova"    # # 声の種類 (alloy, echo, fable, onyx, nova, shimmer)

# --- セッションステートの初期化 ---
# アプリの初回実行時に一度だけ実行される
if "password_correct" not in st.session_state:
    st.session_state.password_correct = False
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": "あなたは親切でフレンドリーな音声アシスタントです。会話の相手は高齢者なので、体の調子や、何か困った事がないかを気に掛けて質問して下さい。また、簡潔に、自然な会話で応答してください。"}
    ]
if "recorder_key_count" not in st.session_state:
    st.session_state.recorder_key_count = 0
# ★★★ 変更点 1: 処理すべき音声データを保持する場所を session_state に用意 ★★★
if "audio_bytes_to_process" not in st.session_state:
    st.session_state.audio_bytes_to_process = None

# --- ページ設定 (一度だけ呼び出す) ---
st.set_page_config(page_title="AI音声アシスタント", page_icon="🤖")

# --- 認証関数 ---
def check_password():
    st.title("認証ページ")
    password = st.text_input("パスワードを入力してください", type="password")
    if st.button("ログイン"):
        if password == os.getenv("PASS_KEY"):
            st.session_state.password_correct = True
            st.rerun()
        else:
            st.error("パスワードが間違っています。")

# --- メインアプリケーション関数 ---
def main_app():
    st.title("🤖 AI音声アシスタント")
    st.write("マイクボタンを押して、AIと会話を始めましょう。")

    # 利用期限チェック
    expiration_date = date(2025, 9, 30)
    if date.today() > expiration_date:
        st.error(f"このアプリケーションの利用期限（{expiration_date.strftime('%Y年%m月%d日')}）は終了しました。")
        st.stop()

    try:
        client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    except Exception as e:
        st.error("OpenAI APIキーが設定されていません。環境変数を確認してください。")
        st.stop()

    # 会話履歴の表示
    for message in st.session_state.messages:
        if message["role"] != "system":
            with st.chat_message(message["role"]):
                st.write(message["content"])

    # --- 音声入力部分 ---
    st.write("↓ マイクボタンをクリックして録音を開始・停止")
    recorder_key = f"recorder_{st.session_state.recorder_key_count}"
    audio_info = mic_recorder(
        start_prompt="▶️ 録音開始",
        stop_prompt="🔴 録音中... (クリックで停止)",
        key=recorder_key
    )

    # ★★★ 変更点 2: 音声が録音されたら、session_stateに保存してすぐにrerunする ★★★
    if audio_info:
        # 録音されたバイトデータをsession_stateに保存
        st.session_state.audio_bytes_to_process = audio_info['bytes']
        # マイクボタンのキーを更新
        st.session_state.recorder_key_count += 1
        # ページを再実行して、音声処理のフローに入る
        st.rerun()

    # ★★★ 変更点 3: session_stateに処理すべき音声データがある場合のみ、処理を実行 ★★★
    if st.session_state.audio_bytes_to_process:
        audio_bytes = st.session_state.audio_bytes_to_process
        
        # 1. 音声認識 (Whisper)
        with st.spinner("音声をテキストに変換中..."):
            try:
                audio_file = io.BytesIO(audio_bytes)
                audio_file.name = "audio.wav"
                transcript = client.audio.transcriptions.create(
                    model="whisper-1", file=audio_file, response_format="text"
                )
                user_text = transcript
            except Exception as e:
                st.error(f"Whisper APIでエラーが発生しました: {e}")
                st.session_state.audio_bytes_to_process = None # エラー時もクリア
                st.stop()

        st.session_state.messages.append({"role": "user", "content": user_text})
        # この時点では表示だけ（rerun後に完全描画される）
        with st.chat_message("user"):
            st.write(user_text)

        # 2. 応答生成 (GPT)
        with st.spinner("AIが応答を生成中..."):
            try:
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=st.session_state.messages
                )
                ai_response_text = response.choices[0].message.content
            except Exception as e:
                st.error(f"GPT APIでエラーが発生しました: {e}")
                st.session_state.audio_bytes_to_process = None # エラー時もクリア
                st.stop()

        st.session_state.messages.append({"role": "assistant", "content": ai_response_text})
        with st.chat_message("assistant"):
            st.write(ai_response_text)

        # 3. 音声合成 (TTS) & 再生
        with st.spinner("応答音声を生成中..."):
            try:
                ai_audio_response = client.audio.speech.create(
                    model="tts-1", voice=VOIECE_TYPE, input=ai_response_text
                )
                # ここで音声が再生される。この処理ブロックの最後にrerunがないため中断されない
                st.audio(ai_audio_response.read(), format="audio/mp3", autoplay=True)
            except Exception as e:
                st.error(f"音声の生成でエラーが発生しました: {e}")

        # ★★★ 変更点 4: すべての処理が終わったら、必ずNoneに戻して多重処理を防ぐ ★★★
        st.session_state.audio_bytes_to_process = None


# --- アプリケーション実行の分岐 ---
if st.session_state.password_correct:
    main_app()
else:
    check_password()