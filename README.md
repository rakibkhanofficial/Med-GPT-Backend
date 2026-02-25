# MedGPT - Medical AI Assistant SaaS Platform

A comprehensive medical AI assistant platform with chat, image analysis, report analysis, drug information, and doctor finder capabilities.

## Features

- 🤖 **AI-Powered Medical Assistant** - General medical chat with intelligent routing
- 🖼️ **Medical Image Analysis** - X-ray, MRI, CT scan, ultrasound analysis
- 📄 **Medical Report Analysis** - PDF report analysis and summarization
- 💊 **Drug Information** - RAG-based drug information with web search fallback
- 📝 **Prescription Management** - Extract and analyze prescription information
- 🏥 **Doctor & Hospital Finder** - Find healthcare providers
- 📚 **Case Studies** - Multi-file medical case study analysis
- 🔐 **Authentication** - Email/password, Google, Apple login
- 💳 **Subscription Plans** - Free, Pro, Enterprise tiers
- 📊 **Admin Dashboard** - Analytics and user management
- 🗄️ **File Storage** - RustFS/S3 compatible object storage
- 🚀 **Real-time Streaming** - Server-Sent Events for chat responses

## Tech Stack

- **Framework**: FastAPI
- **Database**: PostgreSQL
- **Cache**: Redis
- **Storage**: RustFS/MinIO/S3
- **AI Models**: Google Gemini 1.5 Pro/Flash
- **RAG**: LangChain + FAISS
- **Authentication**: JWT + OAuth2
- **Container**: Docker + Docker Compose

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 15+
- Redis 7+
- Docker (optional)

### Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/medgpt-backend.git
cd medgpt-backend