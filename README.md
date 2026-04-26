# 🏢 DDR Report Generator

> AI-powered **Detailed Diagnostic Report** generator — upload Inspection + Thermal PDFs, get a structured client-ready DDR PDF.

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://your-app.streamlit.app)

## 🌐 Live Demo
**→ [your-app.streamlit.app](https://your-app.streamlit.app)**

## 🎯 What It Does

Upload two PDFs → 4 AI agents collaborate → Download a structured DDR PDF

```
Inspection PDF + Thermal PDF
         ↓
🔍 Inspection Analyst   — extracts all site observations
🌡️ Thermal Specialist   — interprets temperature anomalies  
🧠 Diagnostic Lead      — merges findings, detects conflicts
✍️ Report Writer        — produces final client-ready DDR
         ↓
     DDR_Report.pdf
```

## 🚀 Deploy Free on Streamlit Cloud

1. Fork this repo to your GitHub
2. Go to share.streamlit.io → New app → select your repo
3. Main file path: `app.py`
4. Add in App Settings → Secrets:
   ```toml
   GEMINI_API_KEY = "your_key_here"
   ```
5. Click Deploy → get your live https link

## 🛠️ Tech Stack
Streamlit · CrewAI · Gemini 2.0 Flash · PyMuPDF · ReportLab

## 🔑 Free Gemini API Key
aistudio.google.com → Sign in → Get API Key
