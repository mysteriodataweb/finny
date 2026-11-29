"""Configuration centralisée de Finny.

Les valeurs sont lues depuis les variables d'environnement, puis depuis le fichier
`.env` (racine du projet ou dossier backend). Aucune clé n'est codée en dur.
"""
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Finny API"
    app_env: str = "development"
    log_level: str = "INFO"

    # Origines autorisées à appeler l'API (frontend). Séparées par des virgules.
    # Ce ne sont pas des secrets : surchargeable via la variable FRONTEND_ORIGINS.
    frontend_origins: str = "http://localhost:3000,https://finny-alpha.vercel.app"

    # Fournisseurs de données (utilisés à partir de la Phase 2b)
    twelvedata_api_key: SecretStr | None = None
    # Accepte aussi l'ancien nom mal orthographié présent dans le .env.
    finnhub_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("FINNHUB_API_KEY", "FINHUB_API_KEY"),
    )
    fred_api_key: SecretStr | None = None
    database_url: SecretStr | None = None

    # IA (doc 6) : modèles configurables dans .env, jamais codés en dur dans les fonctions métier.
    # Valeurs par défaut vérifiées le 2026-11-23 : seuls modèles de production avec outils accessibles à la clé.
    groq_api_key: SecretStr | None = None
    # Nom documenté dans .env.example : GROQ_LLM_MODEL (GROQ_MODEL accepté aussi).
    groq_model: str = Field(default="openai/gpt-oss-120b",
                            validation_alias=AliasChoices("GROQ_LLM_MODEL", "GROQ_MODEL"))
    # « medium » : testé le 2026-11-23, respecte nettement mieux les règles de sourçage que « low »
    # (appelle les outils d'actualités, signale les données manquantes) ; coût ≈ 7 000 tokens/analyse.
    groq_reasoning_effort: str = "medium"       # low / medium / high (modèles gpt-oss)
    groq_max_output_tokens: int = 2500          # raisonnement + réponse ; trop bas = réponse coupée
    groq_stt_model: str = "whisper-large-v3-turbo"
    # Protection des coûts (doc 10) : limite par adresse IP sur /api/chat (plan gratuit Groq : 30 req/min, 1000/jour).
    chat_per_minute: int = 6
    chat_per_day: int = 60
    # Transcriptions (Groq Whisper gratuit : 20 req/min, 7 200 s d'audio par heure).
    speech_per_minute: int = 6
    speech_per_day: int = 100

    # Phase 8 — synthèse vocale Gemini. Modèle et voix À VÉRIFIER (scripts/check_tts.py) : pas de valeur par défaut.
    gemini_api_key: SecretStr | None = None
    gemini_tts_model: str | None = None
    gemini_tts_voice: str | None = None
    tts_per_minute: int = 4
    tts_per_day: int = 50

    # Phase 8 — Telegram. Seuls les chats listés peuvent utiliser le bot (protège les quotas et les données).
    telegram_bot_token: SecretStr | None = None
    telegram_webhook_secret: SecretStr | None = None
    telegram_allowed_chat_ids: str = ""

    @property
    def telegram_allowed_ids(self) -> set[int]:
        out = set()
        for part in self.telegram_allowed_chat_ids.split(","):
            part = part.strip()
            if part.lstrip("-").isdigit():
                out.add(int(part))
        return out

    # Phase 9 — authentification (mot de passe unique + jeton signé) et déclenchement planifié des rapports.
    finny_access_password: SecretStr | None = None
    finny_secret_key: SecretStr | None = None       # 32 caractères minimum, aléatoires
    auth_token_days: int = 7
    login_per_minute: int = 5
    login_per_day: int = 30
    reports_cron_secret: SecretStr | None = None    # en-tête X-Finny-Cron-Secret (GitHub Actions)
    report_hour_morocco: int = 20

    # Finny Guard — Solana DEVNET uniquement (réseau vérifié avant tout envoi). Clé de test, sans valeur réelle.
    solana_rpc_url: SecretStr = SecretStr("https://api.devnet.solana.com")  # peut contenir une clé de fournisseur
    solana_program_id: str = "4GgmfZyJiZEsjX3RJ1udKsLbZvEyP68nkLNKU7FJyT38"  # declare_id! de risk_guard
    solana_authority_keypair: SecretStr | None = None
    guard_per_minute: int = 4
    guard_per_day: int = 40

    # Serveur MCP Scrapling (processus séparé, dossier scrapling-mcp/). Interpréteur Python de SON venv ;
    # si absent, détection automatique de scrapling-mcp/.venv. Non configuré = fonctionnalité désactivée.
    scrapling_mcp_python: str | None = None
    scrapling_mcp_dir: str = str(ROOT_DIR / "scrapling-mcp")

    # Phase 5c — surveillance des mouvements (1 crédit Twelve Data par symbole et par heure, grâce au cache).
    # Liste courte volontairement : 8 crédits/min et 800/jour sur le plan gratuit.
    monitor_symbols: str = "SPY,QQQ,DIA,NVDA,AAPL"
    # Calendrier des résultats : sociétés suivies par défaut (filtre d'affichage, aucun coût).
    earnings_symbols: str = "AAPL,MSFT,NVDA,AMZN,GOOGL,META,TSLA,AVGO,JPM,NFLX"

    # Phase 6 — hypothèses de coûts du simulateur (fractions : 0.001 = 0,1 %). Validées le 2026-11-24.
    sim_fee_rate: Decimal = Decimal("0.001")
    sim_spread_rate: Decimal = Decimal("0.0005")
    sim_slippage_rate: Decimal = Decimal("0.0005")

    @staticmethod
    def _split(value: str) -> list[str]:
        return [s.strip().upper() for s in value.split(",") if s.strip()]

    @property
    def monitor_symbol_list(self) -> list[str]:
        return self._split(self.monitor_symbols)

    @property
    def earnings_symbol_list(self) -> list[str]:
        return self._split(self.earnings_symbols)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]

    def configured_providers(self) -> dict[str, bool]:
        """Indique quelles clés sont présentes, sans jamais exposer leur valeur."""
        return {
            "twelvedata": self.twelvedata_api_key is not None,
            "finnhub": self.finnhub_api_key is not None,
            "fred": self.fred_api_key is not None,
            "database": self.database_url is not None,
            "groq": self.groq_api_key is not None,
            "gemini_tts": bool(self.gemini_api_key and self.gemini_tts_model and self.gemini_tts_voice),
            "telegram": self.telegram_bot_token is not None,
            "solana": bool(self.solana_authority_keypair and self.solana_authority_keypair.get_secret_value().strip()),
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
