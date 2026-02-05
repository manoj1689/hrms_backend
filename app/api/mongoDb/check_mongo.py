"""
MongoDB connection test utility
"""
from app.db.mongodb import get_mongo_client


def test_mongodb_connection():
    """Test MongoDB connection"""
    try:
        client = get_mongo_client()
        client.admin.command("ping")
        print("✅ Successfully connected to MongoDB!")
        return True
    except Exception as e:
        print(f"❌ MongoDB connection failed: {e}")
        return False


if __name__ == "__main__":
    test_mongodb_connection()