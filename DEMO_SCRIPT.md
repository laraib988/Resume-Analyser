# 🎬 ResumeLens — 60-Second Demo Walkthrough Script

**Target:** Clean 1080p screen recording for LinkedIn / X / portfolio demo.  
**Prep:** Start `streamlit run app.py`, keep the browser at 100% zoom, and ensure `.env` has a valid `OPENAI_API_KEY`.

---

### 0:00 – 0:10 | Hook & Landing Page
- **Visual:** Show the ResumeLens hero headline ("See your resume the way a recruiter does") and the privacy trust strip (`Not stored · Processed in memory · Free to try`).
- **Voiceover:**  
  > "Most job seekers guess why their resume gets filtered out. I built **ResumeLens** — an AI resume analyzer that scores your resume against any job description in 30 seconds, without storing your data."

### 0:10 – 0:20 | Zero-Friction Demo Input
- **Visual:** Click **"Try with sample data"**. Show the sample backend engineer resume and NovaScale AI job description populate instantly. Briefly expand **Analysis settings** and toggle **Include Recruiter View**.
- **Voiceover:**  
  > "You can drag and drop a PDF, DOCX, or TXT, or click *Try with sample data*. Let's also turn on Recruiter View to see the hiring manager's perspective."

### 0:20 – 0:30 | Step-Progress Loading
- **Visual:** Click **"Analyze my resume →"**. Let the step progress indicator (`Reading resume → Understanding job description → Matching skills → Writing grounded suggestions`) animate cleanly.
- **Voiceover:**  
  > "Under the hood, it uses OpenAI Structured Outputs validated by Pydantic v2, with strict grounding rules so the AI never hallucinates experience."

### 0:30 – 0:50 | Results Dashboard Tour
- **Visual:**
  1. Pause briefly on the **circular score gauge** + 5 rubric progress bars + 4 quick-stat tiles.
  2. Click **❌ Missing Skills** (highlight Must-Have vs Nice-to-Have).
  3. Click **✍️ Improvements** (show the red Before / green After card and click **📋 Copy improved bullet**).
  4. Scroll to **🎯 Top Prioritized Action Plan** and **🧑‍💼 Recruiter View**.
- **Voiceover:**  
  > "We get an instant score breakdown, exact resume evidence for matched skills, prioritized missing skills, and before-and-after bullet rewrites with one-click copy — using placeholders like `[X%]` instead of making up metrics."

### 0:50 – 1:00 | Export & Call to Action
- **Visual:** Hover over **Download Markdown** and **Download JSON**, then click **Analyze another job** or end on the score dashboard.
- **Voiceover:**  
  > "You can export the full report as Markdown or JSON, or test another role in one click. Check out the repo link below to try it yourself!"
