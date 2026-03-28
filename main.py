from fastapi import FastAPI, Depends, Request, UploadFile, File, Form # type: ignore
from fastapi.staticfiles import StaticFiles # type: ignore
from fastapi.responses import HTMLResponse # type: ignore
from fastapi.middleware.cors import CORSMiddleware # type: ignore
from pydantic import BaseModel # type: ignore
from typing import Dict, Any, Optional, List
import json, uuid, datetime, os, hashlib, random, string
import warnings
warnings.filterwarnings("ignore")

import google.generativeai as genai # type: ignore
from database import SessionLocal, Complaint, AuditLog # type: ignore
from rag_engine import rag_engine # type: ignore

# Global AI Config to speed up response
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    gemini_model = genai.GenerativeModel("gemini-2.0-flash")
else:
    gemini_model = None

app = FastAPI(title="AI Police Portal")

# Allow cross-origin requests (needed when browser opens from different port)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files for generic assets
app.mount("/static", StaticFiles(directory="static"), name="static")

sessions: Dict[str, Any] = {}

# ------------------ MODELS ------------------

class ChatRequest(BaseModel):
    session_id: str
    message: str
    language: str = "en"
    lat: float | None = None
    lng: float | None = None

class FileRequest(BaseModel):
    session_id: str

# ------------------ DB ------------------

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ------------------ MOCK AI (SAFE FALLBACK) ------------------

def simulate_ai_processing(text, language, state):
    text_lower = text.lower().strip()
    
    # --- GLOBAL INTENT DETECTION ---
    
    # 1. Doubt / Suspect Intent
    if any(x in text_lower for x in ["doubt", "someone", "suspect", "అనుమానం", "ఎవరో"]) and not state.get("suspect_done"):
         state["waiting_for_suspect"] = True
         reply = "That is helpful. Do you have a name or description of that person?" if language == "en" else "అది చాలా ముఖ్యం. ఆ వ్యక్తి పేరు లేదా పోలికలు మీకు తెలుసా?"
         return {"reply": reply, "is_urgent": False, "ready": False}

    # 2. More Info / Wait Intent
    if any(x in text_lower for x in ["more", "info", "information", "wait", "take", "సమాచారం", "ఆగండి", "చెప్తాను"]):
         state["extra_info_mode"] = True
         reply = "Sure, please tell me the additional details. I am listening." if language == "en" else "తప్పకుండా, మరిన్ని వివరాలు చెప్పండి. నేను వింటున్నాను."
         return {"reply": reply, "is_urgent": False, "ready": False}

    # 3. Handle Suspect Response
    if state.get("waiting_for_suspect") and not state.get("suspect_done"):
        state["details"] = state.get("details", "") + " | Suspect info: " + text
        state["suspect_done"] = True
        state["waiting_for_suspect"] = False
        reply = "Thank you. I have added these details. Is there anything else, or shall we finalize the FIR now?" if language == "en" else "ధన్యవాదాలు. ఈ వివరాలను జోడించాను. ఇంకేమైనా ఉందా, లేక ఇప్పుడు FIR రూపొందిద్దామా?"
        return {"reply": reply, "is_urgent": False, "ready": False}

    # --- STATE-BASED PROCESSING ---

    # 4. Handle Greetings / Short Fillers
    greetings = ["hi", "hello", "hey", "హలో", "నమస్కారం", "नमस्ते", "namaste", "hlo", "hii", "helo", "yo", "హాయ్", "హాయో"]
    crime_keywords = ["bike", "car", "cycle", "vehicle", "బైక్", "కారు", "chain", "snatch", "gold", "lost", "missing", "wallet", "phone", "theft", "stolen", "stole", "robbery", "murder", "incident", "happened"]
    
    is_greeting = any(g in text_lower for g in greetings)
    has_crime_keywords = any(w in text_lower for w in crime_keywords)
    
    if (is_greeting or (len(text_lower) < 5 and not has_crime_keywords)) and not state.get("incident_type"):
        if language == "te":
            reply = "నమస్కారం! నేను మీ AI అసిస్టెంట్ పోలీసు అధికారిని. ఏమి జరిగిందో క్లుప్తంగా చెప్పండి."
        elif language == "hi":
            reply = "नमस्ते! मैं आपका AI पुलिस सहायक हूँ। कृपया बताएं कि क्या हुआ है।"
        else:
            reply = "Hello! I am your AI police assistant. Please describe the incident briefly (e.g., 'someone stole my bike')."
        return {"reply": reply, "is_urgent": False, "ready": False}

    # 5. Extract Incident Type
    if not state.get("incident_type"):
        is_vehicle = any(w in text_lower for w in ["bike", "car", "cycle", "vehicle", "బైక్", "కారు"])
        if is_vehicle:
            state["incident_type"] = "Vehicle Theft"
            reply = "I've noted the vehicle incident. Exactly WHERE did it happen, and can you provide the vehicle's COLOR and registration NUMBER?" if language == "en" else "నేను వాహన చోరీని గుర్తించాను. ఇది సరిగ్గా ఎక్కడ జరిగింది, మరియు వాహనం రంగు మరియు రిజిస్ట్రేషన్ నంబర్ చెప్పగలరా?"
        elif any(w in text_lower for w in ["chain", "snatch", "gold"]):
            state["incident_type"] = "Chain Snatching"
            reply = "I see. Exactly WHERE did this happen and can you describe the person involved?" if language == "en" else "నేను గమనించాను. ఇది ఎక్కడ జరిగింది మరియు ఆ వ్యక్తి పోలికలు చెప్పగలరా?"
        elif any(w in text_lower for w in ["lost", "missing", "wallet", "phone"]):
            state["incident_type"] = "Lost Property"
            reply = "Got it. WHERE exactly was the item lost?" if language == "en" else "సరే. అది ఎక్కడ పోయిందో చెప్పగలరా?"
        else:
            state["incident_type"] = "General Complaint"
            reply = "I've noted your complaint. Exactly WHERE did this incident occur?" if language == "en" else "నేను మీ ఫిర్యాదును గమనించాను. ఇది సరిగ్గా ఎక్కడ జరిగింది?"
        
        return {"reply": reply, "is_urgent": False, "ready": False}

    # 6. Extract Location (if missing)
    is_mostly_time = any(x in text_lower for x in [":", " am", " pm", "night", "morning", "afternoon", "o'clock"])
    
    if not state.get("location_desc"):
        if is_mostly_time:
             reply = "Thank you for the time. But first, please specify the LOCATION (Street/Area) where this happened." if language == "en" else "సమయానికి ధన్యవాదాలు. కానీ మొదట, ఇది జరిగిన ప్రదేశం (వీధి/ప్రాంతం) చెప్పండి."
             return {"reply": reply, "is_urgent": False, "ready": False}
        state["location_desc"] = text
        reply = "Got the location. Now, at what TIME did this happen and do you have any suspect details?" if language == "en" else "ప్రదేశం తెలిసింది. మరి ఇది ఏ సమయంలో జరిగింది మరియు మీకు ఏవైనా అనుమానిత వివరాలు ఉన్నాయా?"
        return {"reply": reply, "is_urgent": False, "ready": False}

    # 7. Extract Details (Time/Descr)
    if not state.get("details") or state.get("extra_info_mode"):
        state["details"] = (state.get("details", "") + " " + text).strip()
        state["extra_info_mode"] = False
        reply = "Final check: Was there anything else important to mention before we draft the FIR?" if language == "en" else "చివరిగా: మనం FIR రూపొందించే ముందు ఇంకా ఏమైనా ముఖ్యమైన విషయాలు ఉన్నాయా?"
        return {"reply": reply, "is_urgent": False, "ready": False}
    
    # 8. Finalize
    state["final_check"] = True
    ready = True
    if language == "te":
        reply = "అన్ని వివరాలు సేకరించబడ్డాయి. FIR రూపొందించడానికి 'File FIR' బటన్ నొక్కండి."
    else:
        reply = "I have drafted the FIR with your latest details. You can now review and click 'File FIR' below."
        
    return {"reply": reply, "is_urgent": False, "ready": ready}

# ------------------ AI PROCESS ------------------

def process_with_ai(text, language, state):
    if not gemini_model:
        return simulate_ai_processing(text, language, state)

    try:
        model = gemini_model

        # 0. RAG RETRIEVAL (NEW)
        # Use both user input AND incident context for better retrieval
        rag_query = f"{state.get('incident_type', '')} {text}".strip()
        context = rag_engine.retrieve(rag_query, k=3)
        context_str = "\n".join([f"- {c}" for c in context])

        # More descriptive prompt for structured extraction
        prompt = f"""
        You are an AI police officer assistant. Help the user report a crime DYNAMICALLY.
        
        LEGAL CONTEXT (from police manual):
        {context_str}

        User Language: {language}
        Current State: {json.dumps(state)}
        New Message: "{text}"

        1. Extract: incident_type, location_desc, details (time, vehicle info like color/number, suspect descriptions). Use the existing state to avoid re-asking.
        2. Detect if it's high urgency (urgent medical need or ongoing assault/theft).
        3. BE CONVERSATIONAL: If the user says something general or offers more info, ask for it.
        4. ONLY set "ready_to_file": true if you have (incident_type, location_desc, and some time/detail) AND the user is finished.
        5. USE THE LEGAL CONTEXT: This is CRITICAL. Your response MUST incorporate rules from context. If it's a vehicle theft, MUST ask for COLOR and REGISTRATION NUMBER if not provided.
        6. REPLY LANGUAGE: Must match the user's current request language: {language}.

        Output ONLY JSON:
        {{
          "updated_state": {{...}},
          "is_urgent": true/false,
          "ready_to_file": true/false,
          "reply": "your conversational response. (MANDATORY: Mention relevant police/legal guidance from the provided context if applicable to guide the user)."
        }}
        """

        response = model.generate_content(prompt)
        text_resp = getattr(response, "text", "").strip()

        if "```json" in text_resp:
            text_resp = text_resp.split("```json")[1].split("```")[0].strip()
        elif "```" in text_resp:
            text_resp = text_resp.split("```")[1].split("```")[0].strip()

        data = json.loads(text_resp)
        updated = data.get("updated_state", {})
        if isinstance(updated, dict):
            state.update(updated)

        return {
            "reply": data.get("reply", "Understood. Please continue."),
            "is_urgent": data.get("is_urgent", False),
            "ready": data.get("ready_to_file", False)
        }

    except Exception as e:
        print("AI ERROR:", e)
        return simulate_ai_processing(text, language, state)

# ------------------ CHAT API ------------------

@app.post("/api/chat")
async def chat(req: ChatRequest):
    if req.session_id not in sessions:
        sessions[req.session_id] = {
            "lang": req.language,
            "lat": req.lat,
            "lng": req.lng,
            "urgency": "Normal",
            "state": {},
            "evidence": [], # List of AI descriptions from uploaded media
            "created_at": datetime.datetime.utcnow().isoformat()
        }

    session = sessions[req.session_id]
    session["lang"] = req.language # Update if they change dropdown mid-chat
    
    # Process
    ai = process_with_ai(req.message, req.language, session["state"])

    if ai["is_urgent"]:
        session["urgency"] = "High / Panic"

    return {
        "reply": ai["reply"],
        "is_urgent": session["urgency"] == "High / Panic",
        "ready_to_file": ai["ready"]
    }

# ------------------ FILE COMPLAINT ------------------

@app.post("/api/file_complaint")
async def file_complaint(req: FileRequest, db=Depends(get_db)):
    if req.session_id not in sessions:
        return {"error": "Session expired"}

    session = sessions[req.session_id]

    # FIR GENERATION - always generate fallback first, then enhance with AI
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state_dict: Dict[str, Any] = session.get('state') or {}
    evidence_str = "\n".join(session.get("evidence", [])) or "None"
    
    # Guaranteed instant fallback FIR
    fir_text = (
        f"FIRST INFORMATION REPORT\n"
        f"{'='*50}\n"
        f"Date & Time     : {now_str}\n"
        f"Incident Type   : {state_dict.get('incident_type', 'General Complaint')}\n"
        f"Location        : {state_dict.get('location_desc', 'Not specified')}\n"
        f"Details         : {state_dict.get('details', 'Not specified')}\n"
        f"Priority Level  : {session.get('urgency', 'Normal')}\n"
        f"AI Evidence     : {evidence_str}\n"
        f"{'='*50}\n"
        f"This FIR has been digitally recorded by the AI Police Portal."
    )

    # Try to enhance with AI (non-critical)
    if gemini_model:
        try:
            # RAG ENHANCEMENT FOR FIR (NEW)
            context = rag_engine.retrieve(str(state_dict.get('incident_type')), k=2)
            context_str = "\n".join(context)

            prompt = f"""
            Write a concise formal police FIR report using these details: {json.dumps(state_dict)}.
            
            Use this legal guidance for the report if relevant:
            {context_str}

            Keep it under 300 words. Be professional and formal. Include relevant Section references if mentioned in context.
            """
            response = gemini_model.generate_content(prompt)
            ai_text = getattr(response, "text", "").strip()
            if ai_text:
                fir_text = ai_text
        except Exception as e:
            print(f"FIR AI enhancement failed (using fallback): {e}")


    # SIGNATURE
    sig = hashlib.sha256(f"{req.session_id}{fir_text}".encode()).hexdigest()

    # SAVE TO DB
    complaint = Complaint(
        user_id=req.session_id,
        original_language=session["lang"],
        complaint_type=str((session.get('state') if isinstance(session.get('state'), dict) else {}).get('incident_type', 'General')),
        urgency_level=str(session.get("urgency", "Normal")),
        location=str((session.get('state') if isinstance(session.get('state'), dict) else {}).get('location_desc', 'Unknown')),
        latitude=session.get("lat"),
        longitude=session.get("lng"),
        structured_data=json.dumps(session["state"]),
        fir_text=fir_text,
        evidence_description="\n".join(session.get("evidence", [])),
        tracking_id=f"AP-{datetime.datetime.now().year}-{''.join(random.choices(string.ascii_uppercase + string.digits, k=6))}",
        status="Filed",
        cryptographic_signature=sig
    )

    db.add(complaint)
    db.commit()
    db.refresh(complaint)

    # AUDIT LOG
    audit = AuditLog(complaint_id=complaint.id, action="FIR_GENERATED", actor="SYSTEM_AI")
    db.add(audit)
    db.commit()

    # MOCK CCTV
    encoded_id = req.session_id.encode()
    md5_hash: str = hashlib.md5(encoded_id).hexdigest()
    # Using # type: ignore to bypass Pyre2's indexing error
    hash_slice: str = md5_hash[0:6] # type: ignore
    cctv = [f"CAM-{hash_slice.upper()}"]

    # Clear session after filing
    sessions.pop(req.session_id, None)

    return {
        "status": "success",
        "fir": fir_text,
        "complaint_id": complaint.id,
        "tracking_id": complaint.tracking_id,
        "cctvs": cctv
    }

# ------------------ NEW ADD-ONS ------------------

@app.post("/api/analyze_evidence")
async def analyze_evidence(session_id: str = Form(...), file: UploadFile = File(...)):
    if session_id not in sessions:
        sessions[session_id] = {"evidence": [], "state": {}, "lang": "en"}
    
    session = sessions[session_id]
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        desc = "AI Evidence Simulation: Spotted suspicious activity in the uploaded media."
        session.setdefault("evidence", []).append(desc)
        return {"status": "success", "description": desc}

    try:
        contents = await file.read()
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
        
        # Determine mime type
        mime = file.content_type
        
        prompt = "You are a forensic AI expert. Describe the scene in this image/video to be included in a police report. Focus on details like people, vehicles, and weapons if any. Keep it objective."
        
        response = model.generate_content([
            prompt,
            {"mime_type": mime, "data": contents}
        ])
        
        desc = getattr(response, "text", "No details extracted.")
        session.setdefault("evidence", []).append(desc)
        return {"status": "success", "description": desc}

    except Exception as e:
        print("EVIDENCE ANALYSIS ERROR:", e)
        return {"error": str(e)}

@app.get("/api/track/{tracking_id}")
async def track_complaint(tracking_id: str, db=Depends(get_db)):
    complaint = db.query(Complaint).filter(Complaint.tracking_id == tracking_id).first()
    if not complaint:
        return {"error": "Tracking ID not found"}
    
    return {
        "id": complaint.id,
        "tracking_id": complaint.tracking_id,
        "status": complaint.status,
        "created_at": complaint.created_at,
        "type": complaint.complaint_type,
        "fir": complaint.fir_text[:200] + "..." # Snippet
    }

# ------------------ DASHBOARD / DATA ------------------

@app.get("/api/dashboard")
async def get_dashboard_data(db=Depends(get_db)):
    return db.query(Complaint).order_by(Complaint.created_at.desc()).all()

# ------------------ UI ROUTES ------------------

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard():
    with open("static/dashboard.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/evidence/{complaint_id}", response_class=HTMLResponse)
async def serve_evidence(complaint_id: int):
    with open("static/evidence_drop.html", "r", encoding="utf-8") as f:
        return f.read()

# ------------------ RUN ------------------

if __name__ == "__main__":
    import uvicorn # type: ignore
    uvicorn.run(app, host="0.0.0.0", port=8000)





