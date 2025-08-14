from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import uuid
import asyncio
from dotenv import load_dotenv
from emergentintegrations.llm.chat import LlmChat, UserMessage
import json
import math

# Load environment variables
load_dotenv()

app = FastAPI(title="Voice Tour Guide API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database connection
MONGO_URL = os.getenv("MONGO_URL")
EMERGENT_LLM_KEY = os.getenv("EMERGENT_LLM_KEY")

client = AsyncIOMotorClient(MONGO_URL)
db = client.tour_guide_db

# Pydantic models
class Location(BaseModel):
    latitude: float
    longitude: float

class Attraction(BaseModel):
    id: str
    name: str
    description: str
    location: Location
    image_url: str
    audio_url: str
    category: str
    proximity_radius: int = 50  # meters

class UserPosition(BaseModel):
    latitude: float
    longitude: float

class RAGQuery(BaseModel):
    question: str
    session_id: str
    context_attractions: List[str] = []

class TelegramLaunchData(BaseModel):
    user_id: str
    username: Optional[str] = None
    start_location: Optional[Location] = None

# Initialize LLM Chat for RAG
def init_llm_chat(session_id: str):
    """Initialize LLM chat for RAG responses"""
    return LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=session_id,
        system_message="""Вы - умный голосовой гид по достопримечательностям Ульяновска. 
        Отвечайте кратко и информативно на русском языке. 
        Используйте контекст о достопримечательностях для точных ответов.
        Ваши ответы должны быть интересными и познавательными."""
    ).with_model("openai", "gpt-4o-mini")

def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two points using Haversine formula"""
    R = 6371000  # Earth's radius in meters
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat / 2) ** 2 + 
         math.cos(lat1_rad) * math.cos(lat2_rad) * 
         math.sin(delta_lon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c

def get_geolocation_function():
    """Function for geolocation handling"""
    return {
        "description": "Geolocation module for tracking user position and proximity to attractions",
        "calculate_distance": calculate_distance,
        "check_proximity": lambda user_pos, attraction, radius=50: calculate_distance(
            user_pos.latitude, user_pos.longitude,
            attraction["location"]["latitude"], attraction["location"]["longitude"]
        ) <= radius
    }

def get_map_function():
    """Function for map integration with OpenStreetMap + Leaflet"""
    return {
        "description": "Map integration using OpenStreetMap and Leaflet",
        "provider": "OpenStreetMap",
        "library": "Leaflet",
        "tile_server": "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        "attribution": "© OpenStreetMap contributors"
    }

async def get_rag_function(question: str, session_id: str, context: str = ""):
    """Function for RAG-based question answering using Emergent LLM"""
    try:
        chat = init_llm_chat(session_id)
        
        # Prepare context-aware message
        context_message = f"Контекст о достопримечательностях: {context}\n\nВопрос пользователя: {question}"
        
        user_message = UserMessage(text=context_message)
        response = await chat.send_message(user_message)
        
        return {
            "answer": response,
            "session_id": session_id,
            "used_context": bool(context)
        }
    except Exception as e:
        return {
            "answer": f"Извините, произошла ошибка при обработке вашего вопроса: {str(e)}",
            "session_id": session_id,
            "error": True
        }

def get_speech_function():
    """Function for Web Speech API integration"""
    return {
        "description": "Speech synthesis using Web Speech API",
        "api": "Web Speech API",
        "method": "speechSynthesis.speak()",
        "voice_settings": {
            "lang": "ru-RU",
            "rate": 0.9,
            "pitch": 1.0,
            "volume": 1.0
        }
    }

def get_telegram_integration_function():
    """Function for Telegram integration"""
    return {
        "description": "Telegram Web App integration",
        "launch_url": "https://your-app-domain.com/?source=telegram",
        "deep_link": "https://t.me/your_bot_username/app",
        "params": {
            "user_id": "from Telegram",
            "username": "from Telegram",
            "start_param": "optional"
        }
    }

# Initialize test data for Ulyanovsk attractions
async def init_test_data():
    """Initialize test data with Ulyanovsk attractions"""
    test_attractions = [
        {
            "id": str(uuid.uuid4()),
            "name": "Памятник В.И. Ленину",
            "description": "Монументальный памятник основателю Советского государства Владимиру Ильичу Ленину в центре Ульяновска.",
            "location": {"latitude": 54.3138, "longitude": 48.4014},
            "image_url": "https://images.unsplash.com/photo-1578662996985-17dc5bd90b41?w=400",
            "audio_url": "/audio/lenin_monument.mp3",
            "category": "monument",
            "proximity_radius": 50
        },
        {
            "id": str(uuid.uuid4()),
            "name": "Дом-музей В.И. Ленина",
            "description": "Музей в доме, где родился и провел детские годы Владимир Ильич Ленин.",
            "location": {"latitude": 54.3186, "longitude": 48.4058},
            "image_url": "https://images.unsplash.com/photo-1570213489059-0aac6626cade?w=400",
            "audio_url": "/audio/lenin_house.mp3",
            "category": "museum",
            "proximity_radius": 30
        },
        {
            "id": str(uuid.uuid4()),
            "name": "Ульяновский краеведческий музей",
            "description": "Один из старейших музеев Поволжья с богатой коллекцией по истории края.",
            "location": {"latitude": 54.3147, "longitude": 48.4011},
            "image_url": "https://images.unsplash.com/photo-1574375927938-d5a98e8ffe85?w=400",
            "audio_url": "/audio/regional_museum.mp3",
            "category": "museum",
            "proximity_radius": 40
        },
        {
            "id": str(uuid.uuid4()),
            "name": "Симбирская классическая гимназия",
            "description": "Историческое здание гимназии, где учился В.И. Ленин и другие известные деятели.",
            "location": {"latitude": 54.3161, "longitude": 48.4043},
            "image_url": "https://images.unsplash.com/photo-1571175351734-79a24bf64fa9?w=400",
            "audio_url": "/audio/gymnasium.mp3",
            "category": "education",
            "proximity_radius": 35
        },
        {
            "id": str(uuid.uuid4()),
            "name": "Площадь Ленина",
            "description": "Центральная площадь города с фонтаном и зелеными насаждениями.",
            "location": {"latitude": 54.3140, "longitude": 48.4020},
            "image_url": "https://images.unsplash.com/photo-1581833971358-2c8b550f87b3?w=400",
            "audio_url": "/audio/lenin_square.mp3",
            "category": "square",
            "proximity_radius": 80
        }
    ]
    
    # Clear existing data and insert test data
    await db.attractions.delete_many({})
    await db.attractions.insert_many(test_attractions)
    
    return test_attractions

@app.on_event("startup")
async def startup_event():
    """Initialize the application"""
    await init_test_data()
    print("✅ Voice Tour Guide API started successfully")
    print("✅ Test attractions data loaded for Ulyanovsk")

# API Routes

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "voice-tour-guide"}

@app.get("/api/attractions", response_model=List[Attraction])
async def get_attractions():
    """Get all attractions"""
    attractions = await db.attractions.find({}, {"_id": 0}).to_list(length=None)
    return attractions

@app.get("/api/attractions/{attraction_id}", response_model=Attraction)
async def get_attraction(attraction_id: str):
    """Get specific attraction by ID"""
    attraction = await db.attractions.find_one({"id": attraction_id}, {"_id": 0})
    if not attraction:
        raise HTTPException(status_code=404, detail="Attraction not found")
    return attraction

@app.post("/api/proximity-check")
async def check_proximity(user_position: UserPosition):
    """Check which attractions are nearby"""
    geo_func = get_geolocation_function()
    attractions = await db.attractions.find({}).to_list(length=None)
    
    nearby_attractions = []
    for attraction in attractions:
        distance = geo_func["calculate_distance"](
            user_position.latitude, user_position.longitude,
            attraction["location"]["latitude"], attraction["location"]["longitude"]
        )
        
        if distance <= attraction["proximity_radius"]:
            # Remove MongoDB _id field to avoid serialization issues
            attraction_data = {k: v for k, v in attraction.items() if k != "_id"}
            nearby_attractions.append({
                **attraction_data,
                "distance": round(distance, 2)
            })
    
    # Sort by distance
    nearby_attractions.sort(key=lambda x: x["distance"])
    
    return {
        "user_position": user_position.dict(),
        "nearby_attractions": nearby_attractions,
        "count": len(nearby_attractions)
    }

@app.post("/api/rag-query")
async def rag_query(query: RAGQuery):
    """Handle RAG-based questions about attractions"""
    # Get context from nearby attractions if provided
    context = ""
    if query.context_attractions:
        attractions = await db.attractions.find({"id": {"$in": query.context_attractions}}).to_list(length=None)
        context = " ".join([f"{attr['name']}: {attr['description']}" for attr in attractions])
    
    response = await get_rag_function(query.question, query.session_id, context)
    return response

@app.get("/api/map-config")
async def get_map_config():
    """Get map configuration for frontend"""
    map_func = get_map_function()
    return {
        "map_config": map_func,
        "default_center": {"latitude": 54.3138, "longitude": 48.4014},  # Ulyanovsk center
        "default_zoom": 15
    }

@app.get("/api/speech-config")
async def get_speech_config():
    """Get speech synthesis configuration"""
    speech_func = get_speech_function()
    return speech_func

@app.post("/api/telegram-launch")
async def telegram_launch(launch_data: TelegramLaunchData):
    """Handle Telegram Web App launch"""
    telegram_func = get_telegram_integration_function()
    
    # Store user session if needed
    session_data = {
        "user_id": launch_data.user_id,
        "username": launch_data.username,
        "launch_time": asyncio.get_event_loop().time(),
        "start_location": launch_data.start_location.dict() if launch_data.start_location else None
    }
    
    await db.user_sessions.replace_one(
        {"user_id": launch_data.user_id},
        {**session_data, "session_id": str(uuid.uuid4())},
        upsert=True
    )
    
    return {
        "success": True,
        "telegram_config": telegram_func,
        "session_created": True
    }

@app.get("/api/functions-info")
async def get_functions_info():
    """Get information about all integrated functions"""
    return {
        "geolocation": get_geolocation_function(),
        "map": get_map_function(),
        "speech": get_speech_function(),
        "telegram": get_telegram_integration_function(),
        "rag": {
            "description": "RAG system for answering questions about attractions using Emergent LLM",
            "model": "gpt-4o-mini",
            "provider": "openai",
            "language": "Russian"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)