8. ARCHITECTURE TECHNIQUE
Utiliser l'architecture suivante :
Frontend :
Next.js.
TypeScript.
Tailwind CSS.
Backend :
Python.
FastAPI.
Pydantic.
SQLAlchemy.
Base de données :
Neon PostgreSQL.
IA :
Groq.
Gemini.
Sources de données :
Twelve Data.
Finnhub.
FRED.
Collecte Web :
Scrapling MCP.
Communication :
Telegram Bot API.
Hébergement prévu :
Vercel pour le frontend.
Render pour le backend et les services compatibles.
Organisation indicative du projet
Finny/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   ├── market.py
│   │   │   ├── news.py
│   │   │   ├── analysis.py
│   │   │   ├── portfolio.py
│   │   │   └── chat.py
│   │   │
│   │   ├── services/
│   │   │   ├── market_data/
│   │   │   │   ├── twelvedata.py
│   │   │   │   ├── finnhub.py
│   │   │   │   └── fred.py
│   │   │   ├── ai/
│   │   │   │   ├── llm.py
│   │   │   │   └── prompts.py
│   │   │   ├── analysis/
│   │   │   ├── portfolio/
│   │   │   ├── speech/
│   │   │   └── reporting/
│   │   │
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   └── utils/
│   │
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── scrapling-mcp/
│   ├── server.py
│   └── README.md
│
├── database/
│   └── schema.sql
│
├── docs/
│
├── .gitignore
└── README.md
Cette structure est indicative. Tu peux l'améliorer si une autre organisation est techniquement plus cohérente.
