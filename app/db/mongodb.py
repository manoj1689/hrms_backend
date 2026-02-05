from pymongo import MongoClient
from pymongo.server_api import ServerApi

from app.core.config import settings

# MongoDB client singleton
_mongo_client = None
_mongo_db = None


def get_mongo_client():
    """Get MongoDB client instance (singleton)"""
    global _mongo_client
    if _mongo_client is None:
        if not settings.mongo_uri:
            raise ValueError("MONGO_URI is not set in environment variables")
        _mongo_client = MongoClient(settings.mongo_uri, server_api=ServerApi("1"))
        # Test connection
        try:
            _mongo_client.admin.command("ping")
            print("✅ Connected to MongoDB Atlas!")
        except Exception as e:
            print(f"❌ Failed to connect to MongoDB Atlas: {e}")
            raise e
    return _mongo_client


def get_mongo_db():
    """Get MongoDB database instance"""
    global _mongo_db
    if _mongo_db is None:
        client = get_mongo_client()
        _mongo_db = client[settings.mongo_db_name]
    return _mongo_db


def get_resumes_collection():
    """Get resumes collection from MongoDB"""
    db = get_mongo_db()
    return db["resumes"]
