# app.py
import random
import streamlit as st
import sqlite3
from pathlib import Path
from utils.auth_utils import login_user, register_user, get_user_by_username
from utils.vocab_utils import search_vocab_for_user, get_vocab_by_id, mark_word_confirmation, schedule_next_repetition, get_due_for_user, add_user_vocab
from utils.llm_utils import generate_passage_with_blanks, correct_sentence_with_llm, generate_passage_with_chunks, save_chunks_for_user
from utils.tts_utils import tts_button
# from utils.state_utils import get_state

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "vocab.db"

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def main():
    st.set_page_config(page_title="Personal English Vocab App")
    st.title("Personalized English Vocab App")

    # Simple session
    if "username" not in st.session_state:
        st.session_state["username"] = None

    # --- Auth ---
    if not st.session_state["username"]:
        st.sidebar.header("Login / Register")
        action = st.sidebar.selectbox("Action", ["Login", "Register"])
        with st.sidebar.form("auth_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Submit")
            if submitted:
                conn = get_conn()
                if action == "Login":
                    ok = login_user(conn, username, password)
                    if ok:
                        st.session_state["username"] = username
                        st.success("Logged in as " + username)
                        st.rerun() # force to enter the menu board
                    else:
                        st.error("Invalid credentials")
                else:
                    created = register_user(conn, username, password)
                    if created:
                        st.success("User created. Please login.")
                    else:
                        st.error("Could not create user (maybe exists)")
                conn.close()
        st.stop()

    username = st.session_state["username"]
    # cur = conn.cursor()
    # cur.execute("SELECT id FROM users WHERE username=?", (username,))
    # user_id = cur.fetchone()[0]
    st.sidebar.success(f"Signed in: {username}")
    conn = get_conn()
    user = get_user_by_username(conn, username)
    user_id = user['id']

    menu = st.sidebar.radio("Menu", [ "Search / Browse", "Study", "Spaced Review", "My Words", "LLM Passage", "LLM Chunks"])
    # if menu == "Search / Browse":
    #     st.header("Browse Vocabulary")
    #     q = st.text_input("Search word or syllable (leave blank to show top by rank)")
    #     if q.strip() == "":
    #         # show top 50 by rank
    #         rows = search_vocab_for_user(conn, user_id, limit=50)
    #     else:
    #         rows = search_vocab_for_user(conn, user_id, query=q, limit=100)
    #     for r in rows:
    #         wid, word, phon, ex, rank, syll = r
    #         cols = st.columns([1, .5, 1, 3, 1,.5])
    #         cols[0].write(f"**{word}**")
    #         cols[1].write(f"**{rank}**")
    #         cols[2].write(f"`{phon}`" if phon else "")
    #         cols[3].write(ex or "")
    #         if cols[4].button("Add to my list", key=f"add-{wid}"):
    #             add_user_vocab(conn, user_id, wid)
    #             st.success(f"Added {word} to your learning list")
            
    #          # 👇 Call the TTS helper, using with statement for including functions in
    #         with cols[5]:
    #             tts_button(word, key=f"tts-{wid}")
    if menu == "Search / Browse":
        st.header("Browse Vocabulary")
        
        # 🔎 Search input
        q = st.text_input("Search word or syllable (leave blank to show top by rank)")
        
        # ⚙️ Filter options
        with st.expander("Filter options"):
            min_rank, max_rank = st.slider("Rank range", 1, 5000, (1, 100))   # adjust max as needed
            syll_filter = st.number_input("Syllables (leave 0 for any)", min_value=0, step=1, value=0)
            limit = st.slider("Max results", 10, 200, 50)
        
        # 📥 Get rows based on filters
        rows = search_vocab_for_user(conn, user_id,
                             query=q if q.strip() else None,
                             limit=limit,
                             min_rank=min_rank,
                             max_rank=max_rank,
                             syll_filter=syll_filter if syll_filter > 0 else None)
        
        # 🔍 Apply extra filtering in Python (simpler than rewriting SQL for now)
        filtered_rows = []
        for r in rows:
            wid, word, phon, ex, rank, syll = r
            if min_rank <= rank <= max_rank:
                if syll_filter == 0 or (syll and int(syll) == syll_filter):
                    filtered_rows.append(r)
        
        # Track which words are already added
        if "added_words" not in st.session_state:
            st.session_state.added_words = set()

        # 📊 Display results
        for r in filtered_rows:
            wid, word, phon, ex, rank, syll = r
            cols = st.columns([1.2, .5, 1.5, 2.5, 1, .5])
            cols[0].write(f"**{word}**")
            cols[1].write(f"**{rank}**")
            cols[2].write(f"`{phon}`" if phon else "")
            cols[3].write(ex or "")

            # ✅ define disabled for this specific word
            disabled = wid in st.session_state.added_words

            if cols[4].button("Add to my list", key=f"add-{wid}", disabled=disabled):
                add_user_vocab(conn, user_id, wid)
                st.session_state.added_words.add(wid)  # mark as added
                st.toast(f"✅ {word} added to your list")
                # st.success(f"Added {word} to your learning list")
            # with cols[5]:
            #     tts_button(word, key=f"tts-{wid}")
            if cols[5].button("🔊", key=f"tts-{wid}"):
                st.session_state.tts_word = word
        
        # 🎤 run TTS once for the clicked word
        if "tts_word" in st.session_state:
            tts_button(st.session_state.tts_word)
            del st.session_state.tts_word


    elif menu == "LLM Passage":
        st.header("Generate Passage & Fill-in-the-blanks")
        st.write("Use LLM to create a short passage that includes some target words, and generate a fill-in-blank exercise.")
        target_words = st.text_input("Target words (comma separated) — optional")
        length = st.slider("Length (sentences)", 1, 6, 3)
        num_blanks = st.slider("Number of blanks", 1, 10, 3)   # 👈 new slider
        if st.button("Generate passage"):
            targets = [t.strip() for t in target_words.split(",") if t.strip()]
            words_length = length * 20
            passage, answers = generate_passage_with_blanks(
                conn, user_id, targets, length=words_length, blanks=num_blanks
            )

            # Save to session_state
            st.session_state["passage"] = passage
            st.session_state["answers"] = answers
            opts = answers.copy()
            random.shuffle(opts)
            st.session_state["options"] = opts

        # If passage exists, show it
        if "passage" in st.session_state:
            st.write("### Passage")
            st.write(st.session_state["passage"])

            st.write("### Options (shuffled)")
            st.write(", ".join(st.session_state["options"]))

            st.write("### Fill in the blanks")
            for i, correct_word in enumerate(st.session_state["answers"]):
                ans = st.selectbox(
                    f"Blank {i+1}",
                    [""] + st.session_state["options"],
                    key=f"blank-{i}"
                )

                # Show result immediately after selection
                if ans:  # only check if user picked something
                    if ans.strip().lower() == correct_word.lower():
                        st.success("Correct")
                    else:
                        st.error(f"Not correct. Expected: {correct_word}")

    elif menu == "Study":
        st.header("Study - practice words")
        due = get_due_for_user(conn, user_id, limit=10)
        st.write("Words due for practice:")
        if not due:
            st.info("No words due now. Add words in Browse or My Words.")
        for row in due:
            uid, v_id, word, phon, example, rep_count, appearances = row
            st.subheader(word)
            tts_button(word, key=f"tts-study-{v_id}")
            st.write(f"Phonetic: `{phon}`")
            st.write("Example:", example)
            st.write(f"Repetition count: {rep_count}, appearances: {appearances}")
            sentence = st.text_area(f"Write a sentence using '{word}'", key=f"sent-{v_id}")
            if st.button("Ask LLM to correct", key=f"corr-{v_id}"):
                if sentence.strip() == "":
                    st.warning("Write a sentence first")
                else:
                    corrected = correct_sentence_with_llm(sentence)
                    st.write("**Corrected sentence:**")
                    st.write(corrected)
            if st.button("Mark as seen (increase repetition)", key=f"seen-{v_id}"):
                schedule_next_repetition(conn, user_id, v_id, success=True)
                st.success("Marked. Will appear again according to schedule.")
            if st.button("Mark as known", key=f"known-{v_id}"):
                mark_word_confirmation(conn, user_id, v_id)
                st.success("Great — saved as learned.")

    elif menu == "Spaced Review":
        st.header("Spaced Repetition Settings / Status")
        st.write("This shows your learning list and schedule.")
        cur = conn.cursor()
        res = cur.execute("""
            SELECT uv.id, v.word, uv.repetition_count, uv.next_due, uv.learned, uv.appearances
            FROM user_vocab uv JOIN words v ON uv.word_id = v.id
            WHERE uv.user_id = ?
            ORDER BY uv.next_due IS NOT NULL, uv.next_due
        """, (user_id,)).fetchall()
        for r in res:
            uid, w, rep, next_due, confirmed, app = r
            st.write(f"- **{w}** — reps: {rep}, next: {next_due}, appearances: {app}, learned: {bool(confirmed)}")
    
    
    elif menu == "My Words":
        st.header("My Words (your personal list)")
        cur = conn.cursor()
        res = cur.execute("""
            SELECT v.id, v.word, v.phonetic, v.example, uv.repetition_count, uv.learned
            FROM user_vocab uv JOIN words v ON uv.word_id = v.id
            WHERE uv.user_id = ?
            ORDER BY uv.appearances DESC
        """, (user_id,)).fetchall()
        for i, r in enumerate(res):
            vid, w, p, ex, rep, learned = r
            cols = st.columns([2,1,1,1])
            cols[0].write(f"**{w}** — `{p}`")
            cols[0].write(ex or "")
            
            if cols[1].button("Practice now", key=f"p-{vid}-{i}"):
                add_user_vocab(conn, user_id, vid)  # ensure exists
                schedule_next_repetition(conn, user_id, vid, success=False)
                st.info("Scheduled for practice soon.")
                
            if cols[2].button("Mark learned", key=f"ml-{vid}-{i}"):
                mark_word_confirmation(conn, user_id, vid)
                st.success("Marked as learned.")
                
            if learned:
                cols[3].write("✅ Learned")
            else:
                cols[3].write("")


    elif menu == "LLM Chunks":
        st.header("Generate Passage with English Chunks")
        st.write("Use LLM to create a natural passage with highlighted English chunks.")

        # if "user_id" not in st.session_state:
        #     st.error("You must be logged in to use this feature.")
        # else:
        #     user_id = st.session_state["user_id"]
        cursor = conn.cursor()

        topic = st.text_input("Enter a topic (e.g., Travel, Work, Daily Life):", "Daily life")
        length = st.slider("Length (words)", 50, 200, 80)

        # Generate passage
        if st.button("Generate passage with chunks"):
            passage, chunks = generate_passage_with_chunks(topic, length)
            st.session_state["chunk_passage"] = passage
            st.session_state["chunk_topic"] = topic
            st.session_state["chunks"] = chunks

            st.write("### Passage")
            st.markdown(passage)

            st.write("### Extracted Chunks")
            for c in chunks:
                st.write(f"- **{c}**")

        # Save to DB using the helper function
        if "chunk_passage" in st.session_state and st.button("Save Chunks"):
            save_chunks_for_user(
                conn,
                user_id,
                st.session_state["chunk_topic"],
                st.session_state["chunks"]
            )
            st.success("Chunks saved to database!")

        # Show saved chunks
        if st.checkbox("Show saved chunks"):
            cursor.execute(
                "SELECT chunk, topic FROM chunks WHERE user_id=? ORDER BY created_at DESC",
                (user_id,)
            )
            rows = cursor.fetchall()
            for row in rows:
                st.write(f"**{row[0]}** - ({row[2]}) → {row[1]}")

    conn.close()

if __name__ == "__main__":
    main()

