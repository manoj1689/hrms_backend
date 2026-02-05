# MongoDB Atlas Vector Search Setup Guide

## Overview
This guide will help you set up MongoDB Atlas Vector Search for your HRMS application. The vector search enables efficient semantic matching between job descriptions and resumes.

## Prerequisites
- MongoDB Atlas account (free tier works)
- MongoDB cluster running (M10+ recommended for production)
- Database and collection created

## Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

This will install:
- `langchain-mongodb`: MongoDB Atlas integration
- `langchain-openai`: OpenAI embeddings
- `langchain-community`: Document loaders and utilities

## Step 2: Create Vector Search Index

### Option A: Using MongoDB Atlas UI

1. **Navigate to Atlas Search**
   - Log in to [MongoDB Atlas](https://cloud.mongodb.com)
   - Select your cluster
   - Click on "Atlas Search" tab
   - Click "Create Search Index"

2. **Select Index Type**
   - Choose "Atlas Vector Search"
   - Click "Next"

3. **Configure Index**
   - **Database**: Select your database (check `MONGO_DB_NAME` in `.env`)
   - **Collection**: `resumes`
   - **Index Name**: `vector_index`

4. **Define Index JSON**

   Paste this JSON configuration:

   ```json
   {
     "fields": [
       {
         "type": "vector",
         "path": "embedding",
         "numDimensions": 3072,
         "similarity": "cosine"
       },
       {
         "type": "filter",
         "path": "userId"
       },
       {
         "type": "filter",
         "path": "candidateId"
       },
       {
         "type": "filter",
         "path": "filename"
       }
     ]
   }
   ```

   **Important Notes:**
   - `numDimensions: 3072` is for `text-embedding-3-large` model
   - If using `text-embedding-3-small`, change to `1536`
   - `similarity: "cosine"` is the recommended metric

5. **Create Index**
   - Click "Next"
   - Review settings
   - Click "Create Search Index"
   - Wait for index to build (may take a few minutes)

### Option B: Using MongoDB CLI

```javascript
db.resumes.createSearchIndex(
  "vector_index",
  "vectorSearch",
  {
    fields: [
      {
        type: "vector",
        path: "embedding",
        numDimensions: 3072,
        similarity: "cosine"
      },
      {
        type: "filter",
        path: "userId"
      },
      {
        type: "filter",
        path: "candidateId"
      },
      {
        type: "filter",
        path: "filename"
      }
    ]
  }
)
```

## Step 3: Environment Variables

Ensure your `.env` file has these settings:

```env
# MongoDB Atlas
MONGO_URI=mongodb+srv://username:password@cluster.mongodb.net/?retryWrites=true&w=majority
MONGO_DB_NAME=your_database_name

# OpenAI API
OPENAI_API_KEY=sk-your-openai-api-key-here
```

## Step 4: Verify Setup

Run this test script to verify the setup:

```python
from app.api.mongoDb.resume_embeddings import get_vector_store, similarity_search_resumes
from app.db.mongodb import get_mongo_client

# Test connection
try:
    client = get_mongo_client()
    print("✅ MongoDB connection successful")
except Exception as e:
    print(f"❌ MongoDB connection failed: {e}")

# Test vector store
try:
    vector_store = get_vector_store()
    print("✅ Vector store initialized")
except Exception as e:
    print(f"❌ Vector store initialization failed: {e}")

# Test search (requires at least one resume in DB)
try:
    results = similarity_search_resumes("Python developer", k=5)
    print(f"✅ Vector search successful - found {len(results)} results")
except Exception as e:
    print(f"❌ Vector search failed: {e}")
```

## Step 5: Migration (If You Have Existing Data)

If you already have resumes stored in the old format, you'll need to migrate them:

### Option 1: Re-upload Resumes
The simplest approach - delete old data and re-upload resumes using the new endpoints.

### Option 2: Data Migration Script
Create a migration script to convert existing data:

```python
from app.db.mongodb import get_resumes_collection
from app.api.mongoDb.resume_embeddings import save_resume_with_embeddings_from_text

# Get old resumes
old_collection = get_resumes_collection()
old_resumes = list(old_collection.find({}))

# For each old resume
for old_resume in old_resumes:
    # Extract text from chunks
    chunks = old_resume.get("chunks", [])
    full_text = "\n".join(chunk.get("text", "") for chunk in chunks)

    # Delete old document
    old_collection.delete_one({"_id": old_resume["_id"]})

    # Re-save with new format
    save_resume_with_embeddings_from_text(
        filename=old_resume["filename"],
        resume_text=full_text,
        user_id=old_resume["userId"],
        candidate_id=old_resume["candidateId"]
    )
```

## Step 6: Update API Endpoints

Your existing API endpoints should work with minimal changes. The main differences:

### Old Way (Manual Similarity)
```python
# Loaded ALL resumes into memory
resumes = list(collection.find({"userId": user_id}))
# Manual loop through all chunks
for jd_chunk in jd_chunks:
    for resume_chunk in resume_chunks:
        similarity = cosine_similarity(...)
```

### New Way (Vector Search)
```python
# Efficient vector search
results = vector_store.similarity_search_with_score(
    query=jd_text,
    k=50,
    pre_filter={"userId": user_id}
)
```

## Performance Comparison

| Scenario | Old Method | MongoDB Vector Search |
|----------|-----------|----------------------|
| 100 resumes | ~1-2 seconds | ~50-100ms |
| 1,000 resumes | ~10-20 seconds | ~100-200ms |
| 10,000 resumes | ❌ Out of memory | ~200-500ms |

## Troubleshooting

### Index Not Found Error
```
Error: Atlas Search index 'vector_index' not found
```
**Solution**: Wait for index to finish building, or check index name matches exactly.

### Dimension Mismatch Error
```
Error: Vector dimensions don't match
```
**Solution**: Ensure `numDimensions` in index matches your embedding model:
- `text-embedding-3-large`: 3072
- `text-embedding-3-small`: 1536
- `text-embedding-ada-002`: 1536

### No Results Returned
**Possible causes**:
1. No resumes uploaded yet
2. `score_threshold` too high - try lowering it
3. Filter conditions too restrictive - check `userId` filter

### Slow Queries
**Solutions**:
1. Ensure vector index is built and active
2. Reduce `top_k` parameter
3. Upgrade cluster tier (M10+ recommended)

## Next Steps

1. ✅ Install dependencies
2. ✅ Create vector search index
3. ✅ Update environment variables
4. ✅ Test the setup
5. ✅ Migrate existing data (if any)
6. ✅ Update API endpoints to use new functions
7. ✅ Test end-to-end with real resumes and JDs

## Additional Resources

- [MongoDB Atlas Vector Search Docs](https://www.mongodb.com/docs/atlas/atlas-vector-search/vector-search-overview/)
- [LangChain MongoDB Integration](https://python.langchain.com/docs/integrations/vectorstores/mongodb_atlas)
- [OpenAI Embeddings Guide](https://platform.openai.com/docs/guides/embeddings)

## Support

If you encounter issues:
1. Check MongoDB Atlas cluster status
2. Verify index is built and active
3. Check OpenAI API key is valid
4. Review application logs for detailed errors
