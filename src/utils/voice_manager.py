"""
Voice Manager - Gestion de la bibliothèque de voix Kokoro
"""
from typing import List, Dict


class VoiceManager:
    """Gère les voix Kokoro disponibles"""
    
    VOICE_CATALOG = {
        'af_heart': {
            'name': 'Heart (AF)',
            'gender': 'female',
            'language': 'en',
            'style': 'warm, narrative',
            'sample_rate': 24000,
            'description': 'Voix féminine chaleureuse, idéale pour la narration de livres'
        },
        'af_sky': {
            'name': 'Sky (AF)',
            'gender': 'female',
            'language': 'en',
            'style': 'clear, professional',
            'sample_rate': 24000,
            'description': 'Voix féminine claire et professionnelle'
        },
        'af_bella': {
            'name': 'Bella (AF)',
            'gender': 'female',
            'language': 'en',
            'style': 'soft, gentle',
            'sample_rate': 24000,
            'description': 'Voix féminine douce et agréable'
        },
        'af_sarah': {
            'name': 'Sarah (AF)',
            'gender': 'female',
            'language': 'en',
            'style': 'energetic, young',
            'sample_rate': 24000,
            'description': 'Voix féminine énergique et jeune'
        },
        'am_adam': {
            'name': 'Adam (AM)',
            'gender': 'male',
            'language': 'en',
            'style': 'deep, authoritative',
            'sample_rate': 24000,
            'description': 'Voix masculine profonde et autoritaire'
        },
        'am_michael': {
            'name': 'Michael (AM)',
            'gender': 'male',
            'language': 'en',
            'style': 'neutral, clear',
            'sample_rate': 24000,
            'description': 'Voix masculine neutre et claire'
        },
        'am_leo': {
            'name': 'Leo (AM)',
            'gender': 'male',
            'language': 'en',
            'style': 'friendly, warm',
            'sample_rate': 24000,
            'description': 'Voix masculine amicale et chaleureuse'
        },
        'bf_emma': {
            'name': 'Emma (BF)',
            'gender': 'female',
            'language': 'en',
            'style': 'british, refined',
            'sample_rate': 24000,
            'description': 'Voix féminine britannique raffinée'
        },
        'bf_isabella': {
            'name': 'Isabella (BF)',
            'gender': 'female',
            'language': 'en',
            'style': 'british, elegant',
            'sample_rate': 24000,
            'description': 'Voix féminine britannique élégante'
        },
        'bm_george': {
            'name': 'George (BM)',
            'gender': 'male',
            'language': 'en',
            'style': 'british, distinguished',
            'sample_rate': 24000,
            'description': 'Voix masculine britannique distinguée'
        },
        'bm_lewis': {
            'name': 'Lewis (BM)',
            'gender': 'male',
            'language': 'en',
            'style': 'british, clear',
            'sample_rate': 24000,
            'description': 'Voix masculine britannique claire'
        },
    }
    
    def __init__(self):
        """Initialize voice manager"""
        pass
    
    def list_voices(self) -> List[Dict]:
        """
        Liste toutes les voix disponibles
        
        Returns:
            List[Dict]: Liste des voix avec leurs métadonnées
        """
        voices = []
        for voice_id, info in self.VOICE_CATALOG.items():
            voices.append({
                'id': voice_id,
                **info
            })
        return voices
    
    def get_voice_info(self, voice_id: str) -> Dict:
        """
        Obtenir les informations d'une voix spécifique
        
        Args:
            voice_id: Identifiant de la voix
            
        Returns:
            Dict: Métadonnées de la voix
            
        Raises:
            KeyError: Si la voix n'existe pas
        """
        if voice_id not in self.VOICE_CATALOG:
            raise KeyError(f"Voice '{voice_id}' not found")
        
        return {
            'id': voice_id,
            **self.VOICE_CATALOG[voice_id]
        }
    
    def is_valid_voice(self, voice_id: str) -> bool:
        """
        Vérifier si une voix existe
        
        Args:
            voice_id: Identifiant de la voix
            
        Returns:
            bool: True si la voix existe
        """
        return voice_id in self.VOICE_CATALOG
    
    def get_voices_by_gender(self, gender: str) -> List[str]:
        """
        Obtenir les voix d'un genre spécifique
        
        Args:
            gender: 'male' ou 'female'
            
        Returns:
            List[str]: Liste des IDs de voix
        """
        return [
            voice_id for voice_id, info in self.VOICE_CATALOG.items()
            if info['gender'] == gender.lower()
        ]
    
    def get_voices_by_style(self, style: str) -> List[str]:
        """
        Rechercher des voix par style
        
        Args:
            style: Mot-clé de style (ex: 'warm', 'british', 'clear')
            
        Returns:
            List[str]: Liste des IDs de voix correspondantes
        """
        style = style.lower()
        return [
            voice_id for voice_id, info in self.VOICE_CATALOG.items()
            if style in info['style'].lower()
        ]
    
    def download_voice(self, voice_id: str):
        """
        Télécharger une voix depuis HuggingFace (si nécessaire)
        
        Note: Kokoro télécharge automatiquement les voix lors de la première utilisation
        Cette méthode est pour le téléchargement préalable optionnel
        
        Args:
            voice_id: Identifiant de la voix
        """
        if not self.is_valid_voice(voice_id):
            raise ValueError(f"Invalid voice ID: {voice_id}")
        
        # Les voix Kokoro sont téléchargées automatiquement
        # lors de la première utilisation de KPipeline
        print(f"Voice '{voice_id}' will be downloaded on first use by Kokoro")
