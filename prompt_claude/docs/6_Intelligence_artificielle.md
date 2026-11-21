6. INTELLIGENCE ARTIFICIELLE
Utiliser un agent central unique pour orchestrer les fonctionnalités.
Ne pas développer une architecture multi-agent pour cette première version.
Modèle LLM
Utiliser Groq comme fournisseur principal du modèle conversationnel.
Le modèle doit être configurable dans le fichier .env.
Ne pas coder en dur un identifiant de modèle dans les fonctions métier.
Speech-to-Text
Utiliser Groq Whisper pour convertir les messages vocaux en texte.
Modèle configurable, valeur initiale :
whisper-large-v3-turbo
Text-to-Speech
Utiliser Gemini pour transformer les réponses écrites en voix.
Prévoir :
Une voix masculine professionnelle.
Une prononciation claire.
Un ton calme et posé.
Une conservation de la langue française ou anglaise.
Vérifier les modèles TTS réellement disponibles dans la documentation Google avant leur intégration.
Gestion des langues
Détecter automatiquement la langue du message.
Finny doit répondre dans la langue utilisée par l'utilisateur, sans imposer une langue par défaut.
