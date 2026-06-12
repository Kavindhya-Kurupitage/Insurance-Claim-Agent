# 🚀 Insurance Claim Agent

### AI-Powered Automated Insurance Claim Processing & Decision Engine

<p align="center">

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge\&logo=python\&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-412991?style=for-the-badge\&logo=openai\&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge\&logo=fastapi\&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector%20Database-orange?style=for-the-badge)
![Gmail](https://img.shields.io/badge/Gmail-Integration-EA4335?style=for-the-badge\&logo=gmail\&logoColor=white)
![RAG](https://img.shields.io/badge/RAG-Knowledge%20Retrieval-blue?style=for-the-badge)

</p>

---

## 📌 Overview

Insurance Claim Agent is an end-to-end AI-powered claim processing platform that automatically receives insurance claims via email, extracts information from PDFs and images, validates claims against insurance policies using Retrieval-Augmented Generation (RAG), and provides intelligent claim decisions.

The solution significantly reduces manual processing effort while ensuring consistency, transparency, and scalability in claim evaluation workflows.

---

## ✨ Key Features

### 📥 Automated Claim Intake

* Monitors Gmail inbox for new claim submissions
* Downloads claim attachments automatically
* Supports both PDF and image-based claims

### 🧠 AI-Powered Document Understanding

* Extracts structured claim data using OpenAI
* Reads:

  * PDF documents
  * Scanned PDFs
  * JPG / PNG images
  * Handwritten forms

### 🔍 Retrieval-Augmented Validation (RAG)

* ChromaDB vector database
* Policy knowledge retrieval
* Context-aware claim validation
* Explainable decisions with evidence

### ⚖️ Automated Decision Engine

Validates:

✅ Policy status

✅ Coverage limits

✅ Vehicle matching

✅ Submission deadlines

✅ Exclusion clauses

✅ Missing information

### 📧 Automated Customer Communication

* Sends approval notifications
* Sends review requests
* Generates professional claim responses

### 📊 Audit & Tracking

* Claim history tracking
* Decision evidence storage
* Human-review escalation support

---

## 🏗️ System Architecture

```mermaid
flowchart LR

A[📧 Gmail Inbox]
--> B[📎 Attachment Processing]

B --> C1[📄 PDF Extraction]
B --> C2[🖼️ Image OCR]

C1 --> D[🧠 OpenAI Extraction]
C2 --> D

D --> E[📋 Structured Claim JSON]

E --> F[🔍 ChromaDB RAG]

F --> G[⚖️ Validation Engine]

G --> H1[✅ Approved]
G --> H2[🟡 Human Review]

H1 --> I[📧 Approval Email]
H2 --> J[📧 Review Notification]

I --> K[📊 Claim Log]
J --> K
```

---

## 🎯 Business Workflow

```mermaid
flowchart LR

A[Customer Email]
--> B[Claim Document]

B --> C[AI Extraction]

C --> D[RAG Validation]

D --> E[Decision Engine]

E --> F[Approve]
E --> G[Review]

F --> H[Reply Email]
G --> I[Human Reviewer]
```

---

## 🛠️ Technology Stack

| Layer                | Technology          |
| -------------------- | ------------------- |
| AI Models            | OpenAI GPT-4o       |
| OCR                  | OpenAI Vision       |
| Backend API          | FastAPI             |
| Vector Database      | ChromaDB            |
| Retrieval            | RAG                 |
| Email Integration    | Gmail API           |
| Programming Language | Python              |
| Document Processing  | PyPDF2 / OCR        |
| Embeddings           | OpenAI Embeddings   |
| Automation           | Gmail Polling Agent |

---

## 🧠 AI Decision Criteria

The agent evaluates:

### Policy Validation

* Policy existence
* Policy status
* Policy ownership

### Claim Validation

* Claim type
* Claim amount
* Submission period
* Coverage eligibility

### Fraud & Risk Signals

* Missing information
* Suspicious claims
* Exclusion terms
* Confidence score

---

## 📂 Project Structure

```bash
Insurance_Claim_Agent/

├── backend/
│   └── app.py

├── src/
│   ├── agent.py
│   ├── claim_parser.py
│   ├── decision_engine.py
│   ├── rag_store.py
│   ├── email_client.py
│   └── attachment_processor.py

├── knowledge_base/
│   ├── motor_claim_policy.md
│   ├── known_policies.md
│   └── review_rules.md

├── data/
│   └── policies/

├── scripts/
│   ├── ingest_policies.py
│   └── setup_gmail.py

├── requirements.txt
├── config.py
└── main.py
```

---

## ⚡ Quick Start

### 1️⃣ Clone Repository

```bash
git clone https://github.com/your-username/Insurance-Claim-Agent.git

cd Insurance-Claim-Agent
```

### 2️⃣ Create Virtual Environment

```bash
python -m venv .venv

.venv\Scripts\activate
```

### 3️⃣ Install Dependencies

```bash
pip install -r requirements.txt
```

### 4️⃣ Configure OpenAI

Create:

```bash
.env
```

```env
OPENAI_API_KEY=YOUR_OPENAI_API_KEY
```

### 5️⃣ Configure Gmail

```bash
python scripts/setup_gmail.py
```

### 6️⃣ Build Knowledge Base

```bash
python main.py ingest
```

### 7️⃣ Start Agent

```bash
python main.py run
```

---

## 🔗 FastAPI Validation API

Start API:

```bash
uvicorn backend.app:app --reload
```

Open Swagger:

```text
http://127.0.0.1:8000/docs
```

Available endpoints:

```http
POST /validate-claim

GET /health

GET /
```

---

## 📈 Example Output

```json
{
  "decision": "APPROVED",
  "confidence": 0.95,
  "reasons": [
    "Policy number found and active",
    "Vehicle number matches policy",
    "Amount within coverage limit"
  ]
}
```

---

## 🔒 Production Considerations

* Human-in-the-loop approval
* Fraud detection models
* Multi-policy support
* Secure credential storage
* Database persistence
* Audit logging
* Role-based access control

---

## 🌟 Future Enhancements

* Multi-agent architecture
* Real-time dashboard
* Fraud scoring engine
* WhatsApp claim submissions
* Customer self-service portal
* Fine-tuned insurance models

---

## 👨‍💻 Author

**Kavindhya Kurupitage**

AI Engineer | Agentic AI Developer | RAG Systems Engineer

---

### ⭐ If you found this project useful, consider giving it a star.
