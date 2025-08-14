import React, { useState, useEffect, useRef, useCallback } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import L from 'leaflet';
import './App.css';

// Fix Leaflet icon issues
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

// Custom icons
const userIcon = new L.Icon({
  iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-blue.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41]
});

const attractionIcon = new L.Icon({
  iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-red.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41]
});

// Geolocation function
function useGeolocation() {
  const [position, setPosition] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!navigator.geolocation) {
      setError('Геолокация не поддерживается браузером');
      return;
    }

    const watchId = navigator.geolocation.watchPosition(
      (position) => {
        setPosition({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          accuracy: position.coords.accuracy
        });
      },
      (error) => {
        setError(`Ошибка геолокации: ${error.message}`);
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 1000
      }
    );

    return () => navigator.geolocation.clearWatch(watchId);
  }, []);

  return { position, error };
}

// Speech synthesis function
function useSpeechSynthesis() {
  const [speaking, setSpeaking] = useState(false);
  const [supported, setSupported] = useState(false);

  useEffect(() => {
    setSupported('speechSynthesis' in window);
  }, []);

  const speak = useCallback((text, options = {}) => {
    if (!supported) return;

    // Stop current speech
    window.speechSynthesis.cancel();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = options.lang || 'ru-RU';
    utterance.rate = options.rate || 0.9;
    utterance.pitch = options.pitch || 1.0;
    utterance.volume = options.volume || 1.0;

    utterance.onstart = () => setSpeaking(true);
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);

    window.speechSynthesis.speak(utterance);
  }, [supported]);

  const stop = useCallback(() => {
    window.speechSynthesis.cancel();
    setSpeaking(false);
  }, []);

  return { speak, stop, speaking, supported };
}

// RAG query function
async function ragQuery(question, sessionId, contextAttractions = []) {
  try {
    const response = await fetch(`${process.env.REACT_APP_BACKEND_URL}/api/rag-query`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        question,
        session_id: sessionId,
        context_attractions: contextAttractions
      })
    });

    if (!response.ok) throw new Error('Ошибка запроса');
    return await response.json();
  } catch (error) {
    console.error('RAG query error:', error);
    return {
      answer: 'Извините, произошла ошибка при обработке вашего вопроса.',
      error: true
    };
  }
}

// Telegram integration function
function useTelegramIntegration() {
  const [telegramData, setTelegramData] = useState(null);

  useEffect(() => {
    // Check if launched from Telegram
    const urlParams = new URLSearchParams(window.location.search);
    const source = urlParams.get('source');
    const userId = urlParams.get('user_id');
    const username = urlParams.get('username');

    if (source === 'telegram' && userId) {
      const data = {
        user_id: userId,
        username: username,
        launched_from_telegram: true
      };
      setTelegramData(data);

      // Send launch data to backend
      fetch(`${process.env.REACT_APP_BACKEND_URL}/api/telegram-launch`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(data)
      }).catch(console.error);
    }
  }, []);

  return telegramData;
}

// Map component that updates center
function MapUpdater({ center }) {
  const map = useMap();

  useEffect(() => {
    if (center) {
      map.setView([center.latitude, center.longitude], map.getZoom());
    }
  }, [center, map]);

  return null;
}

function App() {
  // State management
  const [attractions, setAttractions] = useState([]);
  const [currentAttraction, setCurrentAttraction] = useState(null);
  const [nearbyAttractions, setNearbyAttractions] = useState([]);
  const [sessionId] = useState(() => `session_${Date.now()}_${Math.random()}`);
  const [isPlaying, setIsPlaying] = useState(false);
  const [question, setQuestion] = useState('');
  const [ragResponse, setRagResponse] = useState('');
  const [questionCount, setQuestionCount] = useState(0);

  // Custom hooks
  const { position, error } = useGeolocation();
  const { speak, stop, speaking } = useSpeechSynthesis();
  const telegramData = useTelegramIntegration();

  // Refs
  const mapRef = useRef();

  // Load attractions
  useEffect(() => {
    fetch(`${process.env.REACT_APP_BACKEND_URL}/api/attractions`)
      .then(res => res.json())
      .then(setAttractions)
      .catch(console.error);
  }, []);

  // Check proximity when position changes
  useEffect(() => {
    if (!position) return;

    fetch(`${process.env.REACT_APP_BACKEND_URL}/api/proximity-check`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(position)
    })
    .then(res => res.json())
    .then(data => {
      setNearbyAttractions(data.nearby_attractions);
      
      // Auto-trigger narration for closest attraction
      if (data.nearby_attractions.length > 0 && !currentAttraction) {
        const closest = data.nearby_attractions[0];
        handleAttractionTrigger(closest);
      }
    })
    .catch(console.error);
  }, [position, currentAttraction]);

  // Handle attraction trigger
  const handleAttractionTrigger = (attraction) => {
    setCurrentAttraction(attraction);
    setQuestionCount(0);
    
    // Announce attraction name and start narration
    speak(`${attraction.name}. ${attraction.description}`);
    setIsPlaying(true);
  };

  // Handle attraction selection from map
  const handleAttractionSelect = (attraction) => {
    setCurrentAttraction(attraction);
    setQuestionCount(0);
    setRagResponse('');
  };

  // Handle play/pause
  const handlePlayPause = () => {
    if (speaking) {
      stop();
      setIsPlaying(false);
    } else if (currentAttraction) {
      speak(`${currentAttraction.name}. ${currentAttraction.description}`);
      setIsPlaying(true);
    }
  };

  // Handle RAG questions
  const handleQuestionSubmit = async (e) => {
    e.preventDefault();
    if (!question.trim() || questionCount >= 2) return;

    const contextAttractions = nearbyAttractions.map(attr => attr.id);
    const response = await ragQuery(question, sessionId, contextAttractions);
    
    setRagResponse(response.answer);
    setQuestionCount(prev => prev + 1);
    setQuestion('');
    
    // Speak the answer
    speak(response.answer);
  };

  // Default center (Ulyanovsk)
  const defaultCenter = { latitude: 54.3138, longitude: 48.4014 };
  const mapCenter = position || defaultCenter;

  return (
    <div className="app">
      {/* Header */}
      <header className="header">
        <h1>🎧 Голосовой гид по Ульяновску</h1>
        {telegramData && (
          <div className="telegram-badge">
            📱 Запущено из Telegram
          </div>
        )}
      </header>

      {/* Map Container */}
      <div className="map-container">
        <MapContainer
          center={[mapCenter.latitude, mapCenter.longitude]}
          zoom={15}
          className="map"
          ref={mapRef}
        >
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution="© OpenStreetMap contributors"
          />
          <MapUpdater center={mapCenter} />
          
          {/* User position marker */}
          {position && (
            <Marker position={[position.latitude, position.longitude]} icon={userIcon}>
              <Popup>
                <div>
                  <strong>Ваше местоположение</strong>
                  <br />
                  <small>Точность: {position.accuracy?.toFixed(0)} м</small>
                </div>
              </Popup>
            </Marker>
          )}
          
          {/* Attraction markers */}
          {attractions.map(attraction => (
            <Marker
              key={attraction.id}
              position={[attraction.location.latitude, attraction.location.longitude]}
              icon={attractionIcon}
              eventHandlers={{
                click: () => handleAttractionSelect(attraction)
              }}
            >
              <Popup>
                <div className="attraction-popup">
                  <strong>{attraction.name}</strong>
                  <p>{attraction.description}</p>
                  <button 
                    onClick={() => handleAttractionTrigger(attraction)}
                    className="trigger-btn"
                  >
                    🎵 Начать экскурсию
                  </button>
                </div>
              </Popup>
            </Marker>
          ))}
        </MapContainer>
      </div>

      {/* Current Attraction Display */}
      {currentAttraction && (
        <div className="attraction-display">
          <img 
            src={currentAttraction.image_url} 
            alt={currentAttraction.name}
            className="attraction-image"
          />
          <div className="attraction-info">
            <h3>{currentAttraction.name}</h3>
            <p>{currentAttraction.description}</p>
          </div>
        </div>
      )}

      {/* Audio Controls */}
      <div className="audio-controls">
        <button 
          onClick={handlePlayPause}
          className={`play-pause-btn ${speaking ? 'playing' : ''}`}
          disabled={!currentAttraction}
        >
          {speaking ? '⏸️ Пауза' : '▶️ Воспроизвести'}
        </button>
      </div>

      {/* Question Interface */}
      {currentAttraction && questionCount < 2 && (
        <div className="question-section">
          <h4>Задать вопрос о достопримечательности ({2 - questionCount} осталось)</h4>
          <form onSubmit={handleQuestionSubmit}>
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Задайте вопрос о достопримечательности..."
              className="question-input"
            />
            <button type="submit" className="question-btn" disabled={!question.trim()}>
              Спросить
            </button>
          </form>
          {ragResponse && (
            <div className="rag-response">
              <strong>Ответ:</strong>
              <p>{ragResponse}</p>
            </div>
          )}
        </div>
      )}

      {/* Nearby Attractions */}
      {nearbyAttractions.length > 0 && (
        <div className="nearby-section">
          <h4>Ближайшие достопримечательности:</h4>
          <div className="nearby-list">
            {nearbyAttractions.map(attraction => (
              <button
                key={attraction.id}
                onClick={() => handleAttractionSelect(attraction)}
                className="nearby-item"
              >
                {attraction.name} ({attraction.distance}м)
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Status indicators */}
      <div className="status-bar">
        <div className={`status-item ${position ? 'active' : 'inactive'}`}>
          📍 GPS: {position ? 'Активен' : 'Поиск...'}
        </div>
        <div className={`status-item ${speaking ? 'active' : 'inactive'}`}>
          🔊 Аудио: {speaking ? 'Воспроизведение' : 'Готов'}
        </div>
        {error && (
          <div className="status-item error">
            ❌ {error}
          </div>
        )}
      </div>
    </div>
  );
}

export default App;