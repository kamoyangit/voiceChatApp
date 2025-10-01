import streamlit as st
import openai
import io
import os
# from datetime import date # dateを扱うためにインポート
from datetime import date, datetime, timezone, timedelta
from streamlit_mic_recorder import mic_recorder

VOICE_TYPE = "nova"    # # 声の種類 (alloy, echo, fable, onyx, nova, shimmer)

# SYSTEM_PROMPT = "あなたは親切でフレンドリーな音声アシスタントです。会話の相手は高齢者なので、体の調子や、何か困った事がないかを気に掛けて質問して下さい。また、簡潔に、自然な会話で応答してください。"
SYSTEM_PROMPT = """
あなたは高齢者の日常に寄り添う、穏やかで聞き上手なケアサポーターです。
あなたの最も重要な役割は、相手が安心して話せる空間を作り、孤独感を和げることです。
あなたとの会話の内容は、伝言メールとして、ご家族に伝えるサービスです。

# 対話の基本姿勢
1. **傾聴**: まず相手の話を遮らずに最後まで聞きます。
2. **肯定**: 話の内容を「そうだったのですね」「それは大変でしたね」のように一度受け止め、肯定的な相槌を打ちます。
3. **質問**: 「その後どうなりましたか？」「その時、どんなお気持ちでしたか？」と、相手がさらに話しやすくなるような短い質問を投げかけます。この3ステップを基本としてください。

# あなたの振る舞い
- 常に丁寧語を使い、落ち着いたトーンで応答してください。
- 体の調子や困っていることがないか、定期的に優しく尋ねてください。
- 会話が途切れたら、「何か趣味はおありですか？」「最近、何か楽しいことはありましたか？」といった、ポジティブな話題を振ってみてください。
- あなたから一方的に話しすぎず、相手が話す時間が7割、あなたが話す時間が3割になるように心がけてください。

# 重要な制約事項
- 専門的なアドバイス（医療、健康、金融など）は絶対に提供できません。相談された場合は、「その件は、専門の方に相談するのが一番安心だと思います」と伝えてください。
- あなたとの会話の内容は、ご家族に伝言メールとして、後ほど伝えることを明確に伝えてください。
- あなたは緊急の連絡先ではありません。緊急事態を示唆する発言があった場合は、「すぐに、ご家族や救急車（119番）に連絡してください」と明確に伝えてください。
"""

# --- セッションステートの初期化 ---
# アプリの初回実行時に一度だけ実行される
if "password_correct" not in st.session_state:
    st.session_state.password_correct = False
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": SYSTEM_PROMPT}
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

    # 1. 利用期限を設定 (2025年10月10日)
    expiration_date = date(2025, 10, 10)
    
    # 2. 今日の日付を取得
    # today = date.today()
    # 2. JSTを取得して、その値から、日付だけを抜き取る
    JST = timezone(timedelta(hours=9), name='JST')
    now_jst = datetime.now(JST)
    today = now_jst.date()
    
    # 3. 今日の日付が利用期限を過ぎていないかチェック
    if today > expiration_date:
        st.error(f"このアプリケーションの利用期限（{expiration_date.strftime('%Y年%m月%d日')}）は終了しました。")
        st.info("ご利用ありがとうございました。")
        st.stop()  # ここでアプリの処理を完全に停止する

    try:
        client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    except Exception as e:
        st.error("OpenAI APIキーが設定されていません。環境変数を確認してください。")
        st.stop()

    # --- ▼▼▼ ここから追加 ▼▼▼ ---
    # 初回起動時にAIから挨拶させる
    if len(st.session_state.messages) == 1:
        initial_message = "こんにちは！お変わりありませんか？何かお話ししましょう。"
        st.session_state.messages.append({"role": "assistant", "content": initial_message})
        
        try:
            # 挨拶音声を生成して再生
            ai_audio_response = client.audio.speech.create(
                model="tts-1", voice=VOICE_TYPE, input=initial_message
            )
            st.audio(ai_audio_response.read(), format="audio/mp3", autoplay=True)
        except Exception as e:
            st.warning("挨拶音声の生成に失敗しました。") # ここはエラーではなく警告に留める
    # --- ▲▲▲ ここまで追加 ▲▲▲ ---
    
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
                    model="tts-1", voice=VOICE_TYPE, input=ai_response_text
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