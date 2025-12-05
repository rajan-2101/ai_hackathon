import streamlit as st
import requests
import json
import os

# --- CONFIGURATION ---
# REPLACE THIS URL AFTER DEPLOYMENT
API_URL = "https://airnfstxh3.execute-api.us-east-1.amazonaws.com/" 

st.set_page_config(page_title="GenAI Career Copilot", layout="wide")
st.title("🚀 GenAI Career Copilot")

# --- HELPER FUNCTIONS ---
def upload_to_s3(file_obj, file_type="image/jpeg"):
    """Uploads a file to S3 via a presigned URL."""
    try:
        # 1. Get Presigned URL
        params = {"file_name": file_obj.name, "file_type": file_type}
        # Remove trailing slash from API_URL if present to avoid double slash
        base_url = API_URL.rstrip('/')
        full_url = f"{base_url}/presign"
        
        # st.write(f"Debug: Requesting URL: {full_url}") # Uncomment for debugging
        
        response = requests.get(full_url, params=params)
        if response.status_code != 200:
            st.error(f"Failed to get upload URL: {response.text}")
            st.write(f"Debug Info: Status Code: {response.status_code}")
            st.write(f"Debug Info: URL: {response.url}")
            return None
        
        data = response.json()
        upload_url = data['upload_url']
        object_key = data['object_key']

        # 2. Upload File
        # Reset file pointer to beginning
        file_obj.seek(0)
        upload_response = requests.put(upload_url, data=file_obj, headers={'Content-Type': file_type})
        
        if upload_response.status_code == 200:
            return object_key
        else:
            st.error(f"Failed to upload to S3: {upload_response.status_code}")
            return None
    except Exception as e:
        st.error(f"Error uploading file: {e}")
        return None

# --- TABS ---
tab1, tab2, tab3, tab4 = st.tabs(["🔑 Login", "📄 Resume Builder", "🎙️ Mock Interview", "🎤 Interview Prep"])

# --- TAB 1: LOGIN ---
with tab1:
    st.header("Face Login")
    st.write("Upload a selfie to log in.")
    
    # In a real app, you'd have a registered user ID or image to compare against.
    # For this demo, we'll simulate by asking for a 'Source' image (registered) and 'Target' image (login attempt).
    
    col1, col2 = st.columns(2)
    with col1:
        source_img = st.file_uploader("Upload Registered Image (Source)", type=['jpg', 'png', 'jpeg'], key="source")
    with col2:
        target_img = st.file_uploader("Upload Selfie (Target)", type=['jpg', 'png', 'jpeg'], key="target")

    if st.button("Login"):
        if source_img and target_img:
            with st.spinner("Uploading images..."):
                source_key = upload_to_s3(source_img, source_img.type)
                target_key = upload_to_s3(target_img, target_img.type)
            
            if source_key and target_key:
                with st.spinner("Verifying identity..."):
                    payload = {"source_key": source_key, "target_key": target_key}
                    response = requests.post(f"{API_URL}/login", json=payload)
                    
                    if response.status_code == 200:
                        result = response.json()
                        if result.get('match'):
                            st.success(f"Login Successful! Similarity: {result['similarity']:.2f}%")
                        else:
                            st.error("Login Failed. Faces do not match.")
                    else:
                        st.error(f"API Error: {response.text}")
        else:
            st.warning("Please upload both images.")

# --- TAB 2: RESUME ---
with tab2:
    st.header("AI Resume Generator")
    user_input = st.text_area("Enter your skills, experience, and education:", height=200, placeholder="I am a Python developer with 5 years of experience in AWS...")
    
    if st.button("Generate Resume"):
        if user_input:
            with st.spinner("Generating resume PDF..."):
                payload = {"user_input": user_input}
                response = requests.post(f"{API_URL}/resume", json=payload)
                
                if response.status_code == 200:
                    result = response.json()
                    download_url = result.get('download_url')
                    st.success("Resume Generated!")
                    st.link_button("Download PDF", download_url)
                else:
                    st.error(f"API Error: {response.text}")
        else:
            st.warning("Please enter some details.")

# --- TAB 3: VERIFY ---
with tab3:
    st.header("AI Mock Interview")
    st.write("Practice with an AI interviewer that speaks to you!")
    
    role_input = st.selectbox("Select Role for Mock Interview", ["Software Engineer", "Product Manager", "Data Scientist", "DevOps Engineer"])
    
    if st.button("Start Mock Interview"):
        with st.spinner("Generating question..."):
            # 1. Get Question
            # Use the existing /interview endpoint
            q_response = requests.post(f"{API_URL}/interview", json={"role": role_input})
            if q_response.status_code == 200:
                questions = q_response.json().get('questions', [])
                if questions:
                    # Pick the first question for the mock interview
                    first_q = questions[0]
                    if isinstance(first_q, dict):
                        question_text = first_q.get('Question', first_q.get('question', str(first_q)))
                    else:
                        question_text = str(first_q)
                    
                    st.markdown(f"### 🎙️ Interviewer asks:")
                    st.info(question_text)
                    
                    # 2. Convert to Speech
                    with st.spinner("Interviewer is speaking..."):
                        s_response = requests.post(f"{API_URL}/speak", json={"text": question_text})
                        if s_response.status_code == 200:
                            audio_url = s_response.json().get('audio_url')
                            st.audio(audio_url, format='audio/mp3')
                        else:
                            st.error(f"Speech Error: {s_response.text}")
            else:
                st.error(f"Question Error: {q_response.text}")

# --- TAB 4: INTERVIEW ---
with tab4:
    st.header("AI Interview Prep")
    role = st.selectbox("Select Role", ["Software Engineer", "Data Scientist", "Product Manager", "Cloud Architect"])
    
    if st.button("Get Interview Questions"):
        with st.spinner("Generating questions..."):
            payload = {"role": role}
            response = requests.post(f"{API_URL}/interview", json=payload)
            
            if response.status_code == 200:
                result = response.json()
                questions = result.get('questions', [])
                st.subheader(f"Questions for {role}")
                for i, q in enumerate(questions, 1):
                    if isinstance(q, dict):
                        st.markdown(f"**{i}. Question:** {q.get('Question', q.get('question', ''))}")
                        if 'Answer' in q or 'answer' in q:
                            st.markdown(f"   **Answer:** {q.get('Answer', q.get('answer', ''))}")
                    else:
                        st.write(f"**{i}.** {q}")
            else:
                st.error(f"API Error: {response.text}")
